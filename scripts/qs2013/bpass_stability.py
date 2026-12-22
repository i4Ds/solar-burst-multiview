"""Bandpass stability between calibrator scans days to months apart (2013 calibrator test).

Input: the npz from scripts/calculon/qs2013/bpass_collect.py (P-AIRCARS calibrator tables
on calculon). For every pair of calibrator scans and every shared coarse channel and
polarisation, the per-tile gain ratio r = g_A / g_B (gain = mean over fine channels):
  amp_scale   median |r| over tiles (overall flux-scale change)
  amp_rms_pct tile-to-tile scatter of |r| / amp_scale (robust, %)
  ph_rms_deg  tile-to-tile scatter of arg r after removing the common phase (robust, deg)
  ph_gt30     fraction of tiles with |arg r - common| > 30 deg
  dslope_deg  median |phase slope A - B| across the coarse channel (deg over 1 MHz)
Writes a CSV, one row per pair/channel/pol.
    python scripts/qs2013/bpass_stability.py qs2013_bpass.npz out.csv
"""
import itertools
import sys

import numpy as np
import pandas as pd

NAMES = {1089193288: "VirA", 1093159024: "CenA", 1094949488: "HydA", 1097391680: "HerA",
         1111367952: "3C444", 1132966928: "CenA", 1132988648: "3C444", 1133139776: "CenA",
         1133161488: "3C444", 1133236576: "CenA", 1133571896: "CenA"}


def robust_std(x):
    x = x[np.isfinite(x)]
    return 1.4826 * np.median(np.abs(x - np.median(x))) if len(x) else np.nan


def main(npz, out):
    d = np.load(npz, allow_pickle=True)
    tabs = {}
    for k in d.files:
        o, c = map(int, k.split("_"))
        if o in NAMES:
            tabs[(o, c)] = d[k].item()
    obs = sorted({o for o, _ in tabs})
    rows = []
    for a, b in itertools.combinations(obs, 2):
        for c in sorted({c for o, c in tabs if o == a} & {c for o, c in tabs if o == b}):
            A, B = tabs[(a, c)], tabs[(b, c)]
            for p in range(2):
                ga, gb = A["mean"][:128, p], B["mean"][:128, p]
                ok = np.isfinite(ga) & np.isfinite(gb) & (np.abs(gb) > 0)
                r = ga[ok] / gb[ok]
                amp = np.abs(r)
                sc = np.median(amp)
                common = np.angle(np.sum(r / amp))
                dph = np.degrees(np.angle(r * np.exp(-1j * common)))
                ds = np.abs(A["slope"][:128, p] - B["slope"][:128, p])[ok]
                rows.append(dict(cal_a=a, name_a=NAMES[a], cal_b=b, name_b=NAMES[b],
                                 dt_days=(b - a) / 86400, ch=c, pol="XY"[p], ntiles=ok.sum(),
                                 amp_scale=sc, amp_rms_pct=100 * robust_std(amp / sc),
                                 ph_rms_deg=robust_std(dph), ph_gt30=np.mean(np.abs(dph) > 30),
                                 dslope_deg=np.nanmedian(ds)))
    df = pd.DataFrame(rows)
    df.to_csv(out, index=False)
    g = df.groupby(["name_a", "cal_a", "name_b", "cal_b"]).agg(
        dt_days=("dt_days", "first"), amp_scale=("amp_scale", "median"),
        amp_rms_pct=("amp_rms_pct", "median"), ph_rms_deg=("ph_rms_deg", "median"),
        ph_gt30=("ph_gt30", "median"), dslope_deg=("dslope_deg", "median"), n=("ch", "size"))
    print(g.sort_values("dt_days").round(3).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:3])
