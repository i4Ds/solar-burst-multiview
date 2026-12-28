"""P-AIRCARS column, the only column (André, 10 December 2026).

Per coarse-channel pair:
  pc_self   P-AIRCARS with the 4 December 2015 recipe: calibrator bandpass with
            polarisation calibration, intensity and polarisation
            self-calibration on the Sun, 10 s full-Stokes images over the
            interior scan (recipe paircars.options). Without a calibrator:
            self-calibration only.
  pc_xfit   (per day, once every pc_self is final) the calibrator's cross-hand
            phase fitted over all coarse channels with P-AIRCARS's own
            fitted_crossphase, when P-AIRCARS did not smooth it itself (calibrator
            channels wider than 40 kHz; fix library F23). Otherwise nothing.
  pc_xp     the pair run again with the fitted phase, only when pc_xfit fitted it;
            the first run is kept under out/pass1/. pc_check and pc_qa then use
            this run.
  pc_xsun   (per day, once every pair's run above is final) the cross-hand phase
            checked on the Sun: where Stokes V is strong (a noise storm), U should be
            about zero; the angle between them is the phase error (fix library F25).
  pc_xs     the pair run again with the phase corrected by that angle, only when
            it is above recipe paircars.xsun.max_deg; the run before is kept under
            out/pass2/. pc_check and pc_qa then use this run.
  pc_check  the calibrator imaged with its own P-AIRCARS bandpass (test C07).
  pc_qa     the tests of solarburst.qa on the finished run; a failed test marks
            the band poor (recipe quality.not_poor lists the exceptions).
"""
from __future__ import annotations

COLUMN = "P-AIRCARS"


def _base(ctx, pair):
    if not ctx.r["paircars"]["enabled"]:
        return "P-AIRCARS column disabled in the recipe"
    deps = [(ctx.day.obsid, "derive")]
    if ctx.day.cal:
        if ctx.cal_derive is None:
            return [(ctx.day.cal, "derive")]
        if pair not in ctx.cal_derive["pairs"]:
            return f"calibrator {ctx.day.cal} has no channel pair {pair}"
        deps.append((ctx.day.cal, "derive"))
    return deps


def _state(ctx, key):
    from qs.common import State
    return State(ctx.root, ctx.day.obsid).get(key)


def _xfit(ctx):
    from qs.common import read_json
    return read_json(ctx.root / ctx.day.obsid / "xfit.json") or None


def _xfit_needs(ctx, _key):
    """Once every pair's first run is final; the fit uses the pairs that finished."""
    if not ctx.r["paircars"]["enabled"]:
        return "P-AIRCARS column disabled in the recipe"
    if not ctx.day.cal:
        return "no calibrator"
    if ctx.derive is None:
        return [(ctx.day.obsid, "derive")]
    pairs = list(ctx.derive["pairs"])
    states = {p: _state(ctx, f"pc_self@{p}") for p in pairs}
    pending = [p for p, s in states.items() if s not in ("ok", "poor", "fail", "skip")]
    if pending:
        return [(ctx.day.obsid, f"pc_self@{p}") for p in pending]
    done = [p for p, s in states.items() if s in ("ok", "poor")]
    if not done:
        return "no pair finished its first run"
    return [(ctx.day.obsid, f"pc_self@{p}") for p in done]


def _xp_needs(ctx, pair):
    b = _base(ctx, pair)
    if isinstance(b, str):
        return b
    if not ctx.day.cal:
        return "no calibrator"
    if _state(ctx, "pc_xfit") == "skip":
        return "no cross-hand phase fit for this day"
    x = _xfit(ctx)
    if x is None:
        if _state(ctx, "pc_xfit") in ("ok", "poor"):
            return "pc_xfit wrote no xfit.json"
        return [(ctx.day.obsid, "pc_xfit")]
    if not x.get("applied"):
        return "not needed: " + x.get("reason", "")
    return b + [(ctx.day.obsid, f"pc_self@{pair}"), (ctx.day.obsid, "pc_xfit")]


def _pre_xsun_run(ctx, pair):
    """The run before the check on the Sun: the second run (pc_xp) when there is one."""
    if not ctx.day.cal or _state(ctx, "pc_xfit") == "skip":
        return [(ctx.day.obsid, f"pc_self@{pair}")]
    x = _xfit(ctx)
    if x is None:
        return [(ctx.day.obsid, f"pc_self@{pair}"), (ctx.day.obsid, "pc_xfit")]
    if x.get("applied") and pair in x.get("pairs", {}):
        return [(ctx.day.obsid, f"pc_xp@{pair}")]
    return [(ctx.day.obsid, f"pc_self@{pair}")]


def _xsun(ctx):
    from qs.common import read_json
    return read_json(ctx.root / ctx.day.obsid / "xsun.json") or None


def _xsun_needs(ctx, _key):
    """Once the run of every pair before this check is final (pairs that failed are left out)."""
    if not ctx.r["paircars"]["enabled"]:
        return "P-AIRCARS column disabled in the recipe"
    if not ctx.day.cal:
        return "no calibrator"
    if ctx.derive is None:
        return [(ctx.day.obsid, "derive")]
    if _state(ctx, "cleanup") in ("ok", "poor"):
        return "day cleaned up before this check existed (28 Dec 2026); run by hand on André's go"
    deps, pending = [], []
    for p in ctx.derive["pairs"]:
        for o, k in _pre_xsun_run(ctx, p):
            s = _state(ctx, k)
            if s in ("ok", "poor"):
                deps.append((o, k))
            elif s not in ("fail", "skip"):
                pending.append((o, k))
    if pending:
        return pending
    return deps or "no pair finished"


def _xs_needs(ctx, pair):
    b = _base(ctx, pair)
    if isinstance(b, str):
        return b
    if _state(ctx, "pc_xsun") == "skip":
        return "no check on the Sun for this day"
    x = _xsun(ctx)
    if x is None:
        if _state(ctx, "pc_xsun") in ("ok", "poor"):
            return "pc_xsun wrote no xsun.json"
        return [(ctx.day.obsid, "pc_xsun")]
    if pair not in x.get("rerun", []):
        v = (x.get("pairs", {}).get(pair) or {}).get("verdict", "no maps")
        return f"not needed: {v}"
    return b + [(ctx.day.obsid, "pc_xsun")]


def _final_run(ctx, pair):
    """The run the checks look at: the run with the phase corrected on the Sun (pc_xs)
    when there is one, else the run before it."""
    pre = _pre_xsun_run(ctx, pair)
    if not ctx.day.cal or _state(ctx, "pc_xsun") == "skip":
        return pre
    x = _xsun(ctx)
    if x is None:
        return pre + [(ctx.day.obsid, "pc_xsun")]
    if pair in x.get("rerun", []):
        return [(ctx.day.obsid, f"pc_xs@{pair}")]
    return pre


def _check_needs(ctx, pair):
    if not ctx.day.cal:
        return "no calibrator"
    b = _base(ctx, pair)
    return b if isinstance(b, str) else _final_run(ctx, pair)


def _qa_needs(ctx, pair):
    b = _base(ctx, pair)
    if isinstance(b, str):
        return b
    deps = _final_run(ctx, pair)
    if ctx.day.cal:
        deps.append((ctx.day.obsid, f"pc_check@{pair}"))
    return deps


def stages(Stage):
    def step(name, *extra):
        return lambda ctx, pair: ["python", "-m", "qs.steps", name, str(ctx.root), ctx.day.obsid, pair, *extra]

    return [
        Stage("pc_self", COLUMN, "pair", _base, "pc_run", step("pc_run", "self")),
        Stage("pc_xfit", COLUMN, "day", _xfit_needs, "pc_xfit",
              lambda ctx, _k: ["python", "-m", "qs.steps", "pc_xfit", str(ctx.root), ctx.day.obsid]),
        Stage("pc_xp", COLUMN, "pair", _xp_needs, "pc_run", step("pc_xp")),
        Stage("pc_xsun", COLUMN, "day", _xsun_needs, "pc_xfit",
              lambda ctx, _k: ["python", "-m", "qs.steps", "pc_xsun", str(ctx.root), ctx.day.obsid]),
        Stage("pc_xs", COLUMN, "pair", _xs_needs, "pc_run", step("pc_xs")),
        Stage("pc_check", COLUMN, "pair", _check_needs, "pc_check", step("pc_check")),
        Stage("pc_qa", COLUMN, "pair", _qa_needs, "pc_qa", step("pc_qa")),
    ]
