"""The test framework: how a test is declared, what it returns, how tests are run.

A test is a plain Python function decorated with `@check(...)`. It receives the
run being tested (`solarburst.qa.run.Run`) and the limits
(`configs/qa/limits.yaml`), measures one thing, and returns one `Result` per
place it looked at (a coarse channel, a pair, a table), or a list of them.

    @check("I01", "Peak brightness temperature in the quiet-Sun range",
           step="B8.4", kind="calibration", fix="")
    def peak_tb(run, lim):
        '''What, why, how it passes (see the existing tests for the layout).'''
        ...
        return [Result.compare(value, warn=..., fail=..., where="ch 76", unit="K")]

Every test has
- an id (letter for the pipeline step, number),
- a title,
- `step`: the section of the P-AIRCARS walkthrough (docs/paircars-walkthrough-dec4.md)
  that explains the step it tests,
- `kind`: "calibration" (detects a problem in the data or its calibration) or
  "software" (detects a bug in the pipeline),
- `fix`: the id of the fix-library entry that applies when it fails (if any),
- a docstring with four parts: What, Why, Passes when, Walkthrough.

The docstrings are the documentation: `python -m solarburst.qa catalogue`
writes them into docs/qa-tests.md.
"""
from __future__ import annotations

import inspect
import traceback
from dataclasses import asdict, dataclass, field
from typing import Callable

PASS, WARN, FAIL, SKIP, INFO, ERROR = "pass", "warn", "fail", "skip", "info", "error"
ORDER = [FAIL, ERROR, WARN, PASS, INFO, SKIP]   # worst first


@dataclass
class Result:
    """The outcome of one test at one place."""
    status: str                 # pass, warn, fail, skip, info, error
    where: str = ""             # e.g. "ch 77", "pair 76-77", "calibrator ch 76"
    value: object = None        # what was measured
    expected: str = ""          # the limit it was compared with, as text
    unit: str = ""
    message: str = ""           # one plain sentence
    detail: dict = field(default_factory=dict)   # extra numbers for the report

    @staticmethod
    def compare_range(value: float, warn: tuple, fail: tuple, where: str = "", unit: str = "",
                      fmt: str = "{:.3g}", message: str = "", detail: dict | None = None) -> "Result":
        """Pass inside `warn` = (low, high); warn inside `fail`; fail outside."""
        lo_w, hi_w = warn
        lo_f, hi_f = fail
        if value is None or value != value:
            return Result(ERROR, where, value, "", unit, "no value could be measured")
        s = PASS if lo_w <= value <= hi_w else WARN if lo_f <= value <= hi_f else FAIL
        exp = f"{fmt.format(lo_w)}–{fmt.format(hi_w)} (fail outside {fmt.format(lo_f)}–{fmt.format(hi_f)})"
        return Result(s, where, value, exp, unit, message, detail or {})

    @staticmethod
    def compare_max(value: float, warn: float, fail: float, where: str = "", unit: str = "",
                    fmt: str = "{:.3g}", message: str = "", detail: dict | None = None) -> "Result":
        """Pass at or below `warn`, warn up to `fail`, fail above."""
        if value is None or value != value:
            return Result(ERROR, where, value, "", unit, "no value could be measured")
        s = PASS if value <= warn else WARN if value <= fail else FAIL
        return Result(s, where, value, f"≤ {fmt.format(warn)} (fail above {fmt.format(fail)})", unit, message,
                      detail or {})

    @staticmethod
    def compare_min(value: float, warn: float, fail: float, where: str = "", unit: str = "",
                    fmt: str = "{:.3g}", message: str = "", detail: dict | None = None) -> "Result":
        """Pass at or above `warn`, warn down to `fail`, fail below."""
        if value is None or value != value:
            return Result(ERROR, where, value, "", unit, "no value could be measured")
        s = PASS if value >= warn else WARN if value >= fail else FAIL
        return Result(s, where, value, f"≥ {fmt.format(warn)} (fail below {fmt.format(fail)})", unit, message,
                      detail or {})


@dataclass
class Test:
    id: str
    title: str
    step: str
    kind: str
    fix: str
    func: Callable
    module: str
    line: int

    @property
    def doc(self) -> str:
        return inspect.cleandoc(self.func.__doc__ or "")


REGISTRY: dict[str, Test] = {}


def check(id: str, title: str, step: str, kind: str, fix: str = ""):
    """Register a test function. See the module docstring."""
    if kind not in ("calibration", "software"):
        raise ValueError(f"{id}: kind must be 'calibration' or 'software'")

    def wrap(func):
        if id in REGISTRY:
            raise ValueError(f"test id {id} used twice")
        if not func.__doc__:
            raise ValueError(f"{id}: a test needs a docstring (What, Why, Passes when, Walkthrough)")
        src, line = inspect.getsourcelines(func)
        REGISTRY[id] = Test(id, title, step, kind, fix, func, func.__module__, line)
        return func
    return wrap


def run_tests(run, lim, only: list[str] | None = None) -> list[dict]:
    """Run every registered test (or those in `only`) on one run. A test that
    raises is reported as `error` with the exception, never stops the others."""
    from solarburst.qa import tests  # noqa: F401  (registers the tests)
    out = []
    for tid in sorted(REGISTRY, key=_sort_key):
        if only and tid not in only:
            continue
        t = REGISTRY[tid]
        try:
            res = t.func(run, lim)
            res = res if isinstance(res, list) else [res]
            if not res:
                res = [Result(SKIP, message="nothing to test in this run")]
        except Skip as e:
            res = [Result(SKIP, message=str(e))]
        except Exception as e:  # noqa: BLE001
            res = [Result(ERROR, message=f"{type(e).__name__}: {e}",
                          detail={"traceback": traceback.format_exc(limit=4)})]
        for r in res:
            out.append({"id": t.id, "title": t.title, "step": t.step, "kind": t.kind, "fix": t.fix,
                        **asdict(r)})
    return out


class Skip(Exception):
    """Raise inside a test when the run lacks what the test needs."""


def worst(statuses) -> str:
    s = list(statuses)
    return next((o for o in ORDER if o in s), SKIP)


STAGES = "DCSI"   # pipeline order: data, calibrator, self-calibration, images


def _sort_key(tid: str):
    return (STAGES.find(tid[0]) % 99, int("".join(c for c in tid[1:] if c.isdigit()) or 0))
