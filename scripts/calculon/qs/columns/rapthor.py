"""Rapthor column: phase-only self-calibration in one direction on the Sun, one
run per coarse channel, starting from the raw visibilities (the extracted Birli
MS, DATA column). It uses no P-AIRCARS or CASA product, so it runs with or
without a calibrator and independently of the other two columns."""
from __future__ import annotations

COLUMN = "Rapthor"


def _needs(ctx, chan):
    if not ctx.r["rapthor"]["enabled"]:
        return "Rapthor column disabled in the recipe"
    return [(ctx.day.obsid, "derive")]


def stages(Stage):
    return [
        Stage("rapthor", COLUMN, "chan", _needs, "rapthor",
              lambda ctx, chan: ["python", "-m", "qs.steps", "rapthor", str(ctx.root), ctx.day.obsid, str(chan)]),
    ]
