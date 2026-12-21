#!/usr/bin/env python3
"""Average one MWA measurement set to 2 s and 160 kHz (CASA mstransform, DATA
column, flags kept) and report what changed: integration time, number of times, flagged
fraction (overall and per fine channel), weights, subtables.

An MS that is already at 2 s / 160 kHz or coarser is copied unchanged.

    python avg2s.py IN.ms OUT.ms REPORT.json

Run with the P-AIRCARS env (source ~/paircars/env.sh), which has casatasks.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
from casatasks import mstransform
from casatools import table

TARGET_S = 2.0
TARGET_KHZ = 160.0
CHUNK = 100_000


def stats(ms: str) -> dict:
    tb = table()
    tb.open(ms)
    n = tb.nrows()
    times = tb.getcol("TIME")
    interval = tb.getcol("INTERVAL")
    flag_sum = None
    total = 0
    row_all_flagged = 0
    w_unflagged = []
    for s in range(0, n, CHUNK):
        k = min(CHUNK, n - s)
        f = tb.getcol("FLAG", s, k)  # (npol, nchan, nrow)
        w = tb.getcol("WEIGHT", s, k)  # (npol, nrow)
        per_chan = f.sum(axis=(0, 2))
        flag_sum = per_chan if flag_sum is None else flag_sum + per_chan
        total += f.shape[0] * f.shape[2]
        allf = f.all(axis=(0, 1))
        row_all_flagged += int(allf.sum())
        if (~allf).any():
            w_unflagged.append(w[:, ~allf].ravel())
    subtables = sorted(p.name for p in Path(ms).iterdir() if p.is_dir())
    tb.close()
    tb.open(ms + "/SPECTRAL_WINDOW")
    chan_width = tb.getcol("CHAN_WIDTH")[:, 0]
    tb.close()
    w = np.concatenate(w_unflagged) if w_unflagged else np.array([np.nan])
    per_chan_frac = flag_sum / total
    return {
        "rows": int(n),
        "n_times": int(np.unique(times).size),
        "t_first_mjds": float(times.min()),
        "t_last_mjds": float(times.max()),
        "interval_s": float(np.median(interval)),
        "n_chan": int(chan_width.size),
        "chan_width_khz": float(np.median(chan_width) / 1e3),
        "flag_frac": float(per_chan_frac.mean()),
        "flag_frac_per_chan": [round(float(x), 4) for x in per_chan_frac],
        "rows_all_flagged": row_all_flagged,
        "weight_unflagged_median": float(np.median(w)),
        "weight_unflagged_min": float(np.min(w)),
        "weight_unflagged_max": float(np.max(w)),
        "subtables": subtables,
    }


def main() -> None:
    src, dst, report = sys.argv[1:4]
    before = stats(src)
    if Path(dst).exists():
        sys.exit(f"{dst} exists; remove it first")
    tavg = before["interval_s"] < TARGET_S - 1e-3
    chanbin = int(round(TARGET_KHZ / before["chan_width_khz"]))
    if not tavg and chanbin <= 1:
        shutil.copytree(src, dst, symlinks=True)
        action = f"copied ({before['interval_s']} s, {before['chan_width_khz']} kHz already)"
    else:
        kw = {}
        if tavg:
            kw.update(timeaverage=True, timebin=f"{TARGET_S:g}s")
        if chanbin > 1:
            kw.update(chanaverage=True, chanbin=chanbin)
        ok = mstransform(vis=src, outputvis=dst, datacolumn="data", keepflags=True, **kw)
        if ok is False or not Path(dst).exists():
            sys.exit("mstransform failed")
        action = f"averaged {before['interval_s']} s / {before['chan_width_khz']} kHz -> {kw}"
    after = stats(dst)
    fb = np.array(before["flag_frac_per_chan"])
    if chanbin > 1:
        fb = fb[: fb.size // chanbin * chanbin].reshape(-1, chanbin).mean(axis=1)
    dchan = np.abs(np.array(after["flag_frac_per_chan"]) - fb)
    out = {
        "src": src, "dst": dst, "action": action,
        "before": before, "after": after,
        "flag_frac_change": after["flag_frac"] - before["flag_frac"],
        "flag_frac_per_chan_max_change": float(dchan.max()),
        "subtables_dropped": sorted(set(before["subtables"]) - set(after["subtables"])),
    }
    Path(report).write_text(json.dumps(out, indent=1))
    print(f"{Path(src).name}: {action}; times {before['n_times']} -> {after['n_times']}; "
          f"flagged {before['flag_frac']:.4f} -> {after['flag_frac']:.4f} "
          f"(max per-channel change {out['flag_frac_per_chan_max_change']:.4f}); "
          f"weight median {before['weight_unflagged_median']:.3g} -> {after['weight_unflagged_median']:.3g}; "
          f"subtables dropped {out['subtables_dropped']}")


if __name__ == "__main__":
    main()
