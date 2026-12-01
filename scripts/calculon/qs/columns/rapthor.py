"""Rapthor column: phase-only self-calibration in one direction on the Sun, one
run per coarse channel, starting from the P-AIRCARS calibrated MS (without
self-calibration when a calibrator exists, with it otherwise)."""
from __future__ import annotations

COLUMN = "Rapthor"


def _needs(ctx, chan):
    if not ctx.r["rapthor"]["enabled"]:
        return "Rapthor column disabled in the recipe"
    pair = ctx.pair_of_chan(chan)
    src = "pc_noself" if ctx.day.cal else "pc_self"
    return [(ctx.day.obsid, f"{src}@{pair}")]


def stages(Stage):
    return [
        Stage("rapthor", COLUMN, "chan", _needs, "rapthor",
              lambda ctx, chan: ["python", "-m", "qs.steps", "rapthor", str(ctx.root), ctx.day.obsid, str(chan)]),
    ]
