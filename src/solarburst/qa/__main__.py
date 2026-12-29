"""Command line: python -m solarburst.qa {run,list,catalogue}.

    run TAG [TAG ...] [--base DIR] [--only ID,ID] [--out DIR]
        Test P-AIRCARS runs. Writes <out>/<TAG>/qa.json and qa.md
        (default out: <base>/qa) and prints the summary.
    list
        Print the tests: id, kind, walkthrough step, title.
    catalogue [--to docs/qa-tests.md]
        Write the catalogue of tests from their docstrings.
"""
from __future__ import annotations

import argparse
import inspect
import json
import sys
from collections import Counter
from pathlib import Path

from solarburst.qa.core import REGISTRY, worst
from solarburst.qa.run import REPO, Run, load_limits

MARK = {"pass": "✓", "warn": "!", "fail": "✗", "error": "E", "skip": "–", "info": "i"}


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:.4g}"
    return "" if v is None else str(v)


def report_md(run: Run, rows: list[dict]) -> str:
    d = run.describe()
    by = Counter(r["status"] for r in rows)
    out = [f"# Tests of P-AIRCARS run {run.tag}", "",
           f"Sun {d['sun']}, calibrator {d['calibrator'] or 'none'}"
           f" ({d['calibrator_name'] or '-'}; entry {d['calibrator_entry'] or 'none'}),"
           f" channels {', '.join(map(str, d['channels']))}, time range {d['timerange'] or 'whole scan'},"
           f" Stokes {d['pol']}.", "",
           "Result: " + ", ".join(f"{by[s]} {s}" for s in ("fail", "error", "warn", "pass", "info", "skip") if by[s]),
           "", "| | Test | Where | Value | Expected | Note |", "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {MARK[r['status']]} | {r['id']} {r['title']} | {r['where']} | "
                   f"{_fmt(r['value'])} {r['unit']} | {r['expected']} | {r['message']}"
                   + (f" (fix {r['fix']})" if r["fix"] and r["status"] in ("fail", "warn") else "") + " |")
    return "\n".join(out) + "\n"


def cmd_run(a):
    import warnings
    warnings.filterwarnings("ignore")          # astropy FITS/time notes, all-NaN slices
    from astropy.utils.exceptions import AstropyWarning
    import logging
    logging.getLogger("astropy").setLevel(logging.ERROR)
    warnings.simplefilter("ignore", AstropyWarning)
    from solarburst.qa.core import run_tests
    lim = load_limits()
    only = a.only.split(",") if a.only else None
    overall = []
    for tag in a.tags:
        run = Run(tag, Path(a.base)) if a.base else Run(tag)
        rows = run_tests(run, lim, only)
        out = Path(a.out) if a.out else run.base / "qa"
        (out / tag).mkdir(parents=True, exist_ok=True)
        (out / tag / "qa.json").write_text(json.dumps({"run": run.describe(), "results": rows}, indent=1, default=str))
        md = report_md(run, rows)
        (out / tag / "qa.md").write_text(md)
        print(md)
        overall.append(worst(r["status"] for r in rows))
    return 1 if any(s in ("fail", "error") for s in overall) else 0


def cmd_list(a):
    from solarburst.qa import tests  # noqa: F401
    from solarburst.qa.core import _sort_key
    for tid in sorted(REGISTRY, key=_sort_key):
        t = REGISTRY[tid]
        print(f"{t.id}  {t.kind:11s}  {t.step:6s}  {t.title}" + (f"  [{t.fix}]" if t.fix else ""))


GROUPS = {"D": "B2. The input data", "C": "B3. The calibrator", "S": "B5–B7. Self-calibration on the Sun",
          "I": "B8. The final images"}


def cmd_catalogue(a):
    from solarburst.qa import tests  # noqa: F401
    from solarburst.qa.core import _sort_key
    lim_file = "configs/qa/limits.yaml"
    out = ["# Tests of a P-AIRCARS calibration", "",
           "Written by `python -m solarburst.qa catalogue` from the test code; do not edit by hand.", "",
           "Each test measures one thing in a finished P-AIRCARS run and compares it with a limit in "
           f"[{lim_file}](../{lim_file}). A **calibration** test finds a problem in the data or in its "
           "calibration; a **software** test finds a bug in the pipeline. The step is the section of the "
           "[P-AIRCARS walkthrough](paircars-walkthrough-dec4.md) that explains what is tested; the fix is the "
           "entry of the fix library that applies when the test fails.", "",
           "The tests look for instrumental and software effects, never for solar ones. Bursts, noise storms "
           "and other real solar sources are kept in every product. A test either measures something they do "
           "not change (I01 takes the quiet-Sun level, not the brightest pixel) or gives a warning, never a "
           "failure, in a frame with a burst (I07); the pair tests clip compact sources to the disk level (I05, I06). No test or fix removes or flags data of the Sun.", "",
           "No test names a source, a day or a frequency. The calibrator, its position and size come from the "
           "calibrator metafits and [configs/qa/calibrators.yaml](../configs/qa/calibrators.yaml); the Sun's "
           "position and radius from the ephemeris at the image time; the channels, frequencies and time range "
           "from the run.", "",
           "Run on calculon (through `srun -M calc-cpu -n 1`, never on the login node):", "", "```bash",
           "python -m solarburst.qa run <TAG>", "```", "",
           "| Id | Kind | Step | Test | Fix |", "|---|---|---|---|---|"]
    ids = sorted(REGISTRY, key=_sort_key)
    for tid in ids:
        t = REGISTRY[tid]
        out.append(f"| [{t.id}](#{t.id.lower()}) | {t.kind} | {t.step} | {t.title} | {t.fix} |")
    group = None
    for tid in ids:
        t = REGISTRY[tid]
        if t.id[0] != group:
            group = t.id[0]
            out += ["", f"## {GROUPS.get(group, group)}"]
        rel = Path(inspect.getsourcefile(t.func)).relative_to(REPO)
        out += ["", f"### {t.id}", "", f"**{t.title}**  ",
                f"{t.kind} test · walkthrough {t.step}" + (f" · fix {t.fix}" if t.fix else ""), ""]
        for line in t.doc.splitlines():
            for head in ("What:", "Why:", "Passes when:", "Needs:", "Walkthrough:"):
                if line.startswith(head):
                    line = f"**{head[:-1]}.**" + line[len(head):]
            out.append(line)
        out += ["", f"Code: [{rel}:{t.line}](../{rel}#L{t.line})"]
    Path(a.to).write_text("\n".join(out) + "\n")
    print(f"wrote {a.to} ({len(ids)} tests)")


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m solarburst.qa")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("tags", nargs="+")
    r.add_argument("--base")
    r.add_argument("--only")
    r.add_argument("--out")
    sub.add_parser("list")
    c = sub.add_parser("catalogue")
    c.add_argument("--to", default=str(REPO / "docs" / "qa-tests.md"))
    a = p.parse_args(argv)
    return {"run": cmd_run, "list": cmd_list, "catalogue": cmd_catalogue}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
