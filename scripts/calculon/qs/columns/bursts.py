"""Bursts column (bursts pipeline, 30 Dec 2026; docs/active-sun-pipeline.md).

  bursts   (per day, once every pair's tests are final) bursts at the native time step
           with stable IDs, per-day bursts/bursts.csv and the catalogue <root>/bursts.csv
           (qs/bursts.py). Pairs that failed are left out.
"""
from __future__ import annotations

COLUMN = "Bursts"


def _needs(ctx, _key):
    from qs.common import State
    if ctx.derive is None:
        return [(ctx.day.obsid, "derive")]
    st = State(ctx.root, ctx.day.obsid)
    deps, pending = [], []
    for p in ctx.derive["pairs"]:
        s = st.get(f"pc_qa@{p}")
        if s in ("ok", "poor"):
            deps.append((ctx.day.obsid, f"pc_qa@{p}"))
        elif s not in ("fail", "skip"):
            pending.append((ctx.day.obsid, f"pc_qa@{p}"))
    if pending:
        return pending
    return deps or "no pair finished"


def stages(Stage):
    return [Stage("bursts", COLUMN, "day", _needs, "bursts",
                  lambda ctx, _k: ["python", "-m", "qs.bursts", str(ctx.root), ctx.day.obsid])]
