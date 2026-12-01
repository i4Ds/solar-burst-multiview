"""CASA column: phase-only calibrator bandpass, Sharma & Oberoi 2020 SuperUniform
0.5 s frames, Haslam flux at the pointing, Mohan 5-sigma mean."""
from __future__ import annotations

COLUMN = "CASA"


def _cal_needs(ctx, pair):
    if not ctx.r["casa"]["enabled"]:
        return "CASA column disabled in the recipe"
    if not ctx.day.cal:
        return "no calibrator within the recipe's time limit"
    if ctx.cal_derive is None:
        return [(ctx.day.cal, "derive")]
    if pair not in ctx.cal_derive["pairs"]:
        return f"calibrator {ctx.day.cal} has no channel pair {pair}"
    return [(ctx.day.obsid, "derive"), (ctx.day.cal, "derive")]


def stages(Stage):
    py = lambda ctx, *a: ["python", str(ctx.bin / "qs" / a[0]), *map(str, a[1:])]  # noqa: E731

    def after(prev):
        def needs(ctx, pair):
            base = _cal_needs(ctx, pair)
            return base if isinstance(base, str) else [(ctx.day.obsid, f"{prev}@{pair}")]
        return needs

    return [
        Stage("casa_cal", COLUMN, "pair", _cal_needs, "casa_cal",
              lambda ctx, pair: py(ctx, "casa_cal.py", ctx.root, ctx.day.obsid, ctx.day.cal, pair)),
        Stage("casa_check", COLUMN, "pair", after("casa_cal"), "casa_check",
              lambda ctx, pair: py(ctx, "cal_selfcheck.py", ctx.root, ctx.day.obsid, ctx.day.cal,
                                   ctx.day.cal_name, pair, "casa")),
        Stage("casa_frames", COLUMN, "pair", after("casa_cal"), "casa_frames",
              lambda ctx, pair: ["python", "-m", "qs.steps", "casa_frames", str(ctx.root), ctx.day.obsid, pair]),
        Stage("casa_mean", COLUMN, "pair", after("casa_frames"), "casa_mean",
              lambda ctx, pair: ["python", "-m", "qs.steps", "casa_mean", str(ctx.root), ctx.day.obsid, pair]),
    ]
