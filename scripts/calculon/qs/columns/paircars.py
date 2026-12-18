"""P-AIRCARS column, the only column (André, 10 December 2026).

Per coarse-channel pair:
  pc_self   P-AIRCARS with the 4 December 2015 recipe: calibrator bandpass with
            polarisation calibration, intensity and polarisation
            self-calibration on the Sun, 10 s full-Stokes images over the
            interior scan (recipe paircars.options). Without a calibrator:
            self-calibration only.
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


def _check_needs(ctx, pair):
    if not ctx.day.cal:
        return "no calibrator"
    b = _base(ctx, pair)
    return b if isinstance(b, str) else [(ctx.day.obsid, f"pc_self@{pair}")]


def _qa_needs(ctx, pair):
    b = _base(ctx, pair)
    if isinstance(b, str):
        return b
    deps = [(ctx.day.obsid, f"pc_self@{pair}")]
    if ctx.day.cal:
        deps.append((ctx.day.obsid, f"pc_check@{pair}"))
    return deps


def stages(Stage):
    def step(name, *extra):
        return lambda ctx, pair: ["python", "-m", "qs.steps", name, str(ctx.root), ctx.day.obsid, pair, *extra]

    return [
        Stage("pc_self", COLUMN, "pair", _base, "pc_run", step("pc_run", "self")),
        Stage("pc_check", COLUMN, "pair", _check_needs, "pc_check", step("pc_check")),
        Stage("pc_qa", COLUMN, "pair", _qa_needs, "pc_qa", step("pc_qa")),
    ]
