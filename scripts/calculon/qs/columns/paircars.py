"""P-AIRCARS column: calibrator bandpass and gains, intensity self-calibration,
one Stokes I map over the interior scan per pair; plus a run without
self-calibration (calibrator solutions only) for comparison."""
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


def _noself_needs(ctx, pair):
    if not ctx.day.cal:
        return "no calibrator: the self-calibrated run is the only P-AIRCARS run"
    return _base(ctx, pair)


def _check_needs(ctx, pair):
    if not ctx.day.cal:
        return "no calibrator"
    b = _base(ctx, pair)
    return b if isinstance(b, str) else [(ctx.day.obsid, f"pc_self@{pair}")]


def stages(Stage):
    def run(label):
        return lambda ctx, pair: ["python", "-m", "qs.steps", "pc_run", str(ctx.root), ctx.day.obsid, pair, label]

    return [
        Stage("pc_self", COLUMN, "pair", _base, "pc_run", run("self")),
        Stage("pc_noself", COLUMN, "pair", _noself_needs, "pc_run", run("noself")),
        Stage("pc_check", COLUMN, "pair", _check_needs, "pc_check",
              lambda ctx, pair: ["python", "-m", "qs.steps", "pc_check", str(ctx.root), ctx.day.obsid, pair]),
    ]
