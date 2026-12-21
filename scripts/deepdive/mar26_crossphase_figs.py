#!/usr/bin/env python3
"""26 March 2015 deep dive, figures for the cross-hand phase check.

1. mar26_crossphase.svg: the cross-hand phase P-AIRCARS solved on the calibrator, per 160 kHz
   sub-channel, for 26 Mar 2015 (3C444), 8 Dec 2015 (Cen A) and 12 Jul 2014 (Vir A); and the
   smooth fit used in the test run.
2. mar26_iquv_maps.svg: Stokes I, V, U, Q maps (mean of the 28 frames of 10 s) at 108.80, 144.63,
   195.84 and 197.12 MHz, with AIA 193 Å for orientation.
   Optional: python mar26_crossphase_figs.py --test  adds the test runs (xpsmooth, xpcena).
"""
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from solarburst.config import REPO_ROOT

D = REPO_ROOT / "data" / "quiet2015" / "deepdive"
OUT = REPO_ROOT / "figures" / "quiet2015" / "mar26_deepdive"
OUT.mkdir(parents=True, exist_ok=True)

# 1. cross-hand phase
fig, ax = plt.subplots(figsize=(12, 5), constrained_layout=True)
for o, lab, c in (("1111376776", "26 Mar 2015, 3C444", "C3"), ("1133581016", "8 Dec 2015, Cen A", "C2"),
                  ("1089174016", "12 Jul 2014, Vir A", "C0")):
    d = pd.read_csv(D / f"{o}_xphase.tsv", sep="\t").sort_values("mhz")
    ax.plot(d.mhz, d.phase_deg, "o", ms=3.5, color=c, label=lab)
fit = pd.read_csv(D / "1111376776_xphase_fit.tsv", sep="\t").sort_values("mhz")
ax.plot(fit.mhz, fit.fit, "-", color="k", lw=1, label="26 Mar, smooth fit used in the test run")
for f0, f1, t in ((195.2, 197.7, "test pair\n195–197 MHz"),):
    ax.axvspan(f0, f1, color="0.85", zorder=0); ax.text((f0 + f1) / 2, 165, t, ha="center", va="top", fontsize=8)
ax.set_ylim(-185, 185); ax.set_yticks(range(-180, 181, 45))
ax.set_xlabel("frequency (MHz)"); ax.set_ylabel("cross-hand phase (degrees)")
ax.set_title("Cross-hand phase solved by P-AIRCARS on the calibrator, one point per 160 kHz sub-channel "
             "(6 per coarse channel)", fontsize=10)
ax.legend(fontsize=8, loc="lower left"); ax.grid(alpha=0.3)
fig.savefig(OUT / "mar26_crossphase.svg"); fig.savefig(OUT / "mar26_crossphase.png", dpi=90)

# 2. maps
tags = [("mar26", "pipeline run")]
if "--test" in sys.argv:
    tags += [("xpsmooth", "test: 3C444 phase smoothed"), ("xpcena", "test: Cen A phase of 8 Dec")]
freqs = ["108.8", "144.63", "195.84", "197.12"] if len(tags) == 1 else ["195.84", "197.12"]
rows = [(t, lab, f) for f in freqs for t, lab in tags]
rows = [r for r in rows if (D / "maps" / f"{r[0]}_{r[2]}_iquv.npz").exists()]
fig, axs = plt.subplots(len(rows), 4, figsize=(13, 3.2 * len(rows)), constrained_layout=True, squeeze=False)
for i, (t, lab, f) in enumerate(rows):
    z = np.load(D / "maps" / f"{t}_{f}_iquv.npz")
    x, y = z["x"], z["y"]; ext = [x[0], x[-1], y[0], y[-1]]
    I = z["I"]; pk = np.nanmax(I)
    k = np.unravel_index(np.nanargmax(I), I.shape)
    for j, s in enumerate("IVUQ"):
        a = axs[i, j]; m = z[s]
        if s == "I":
            im = a.imshow(m / pk, origin="lower", extent=ext, cmap="inferno", vmin=0, vmax=1)
        else:
            im = a.imshow(m / pk, origin="lower", extent=ext, cmap="RdBu_r", vmin=-0.6, vmax=0.6)
        a.contour(x, y, I / pk, levels=[0.3, 0.7], colors="0.5", linewidths=0.6)
        a.add_patch(plt.Circle((0, 0), 960, fill=False, color="g", lw=0.6))
        a.set_xlim(-1500, 1500); a.set_ylim(-1500, 1500); a.set_aspect("equal")
        a.tick_params(labelsize=6)
        val = m[k] / I[k]
        a.set_title(f"{f} MHz, {lab}\nStokes {s}" + ("" if s == "I" else f"  ({s}/I at the peak {val:+.2f})"), fontsize=8)
        plt.colorbar(im, ax=a, shrink=0.8).ax.tick_params(labelsize=6)
fig.suptitle("26 March 2015, mean of 28 frames of 10 s. Colours: fraction of the Stokes I peak "
             "(I from 0 to 1; V, U, Q from −0.6 to +0.6). Grey contours: I at 30 and 70 %. Green: optical limb.", fontsize=10)
name = "mar26_iquv_maps" + ("_test" if len(tags) > 1 else "")
fig.savefig(OUT / f"{name}.svg"); fig.savefig(OUT / f"{name}.png", dpi=80)
print("wrote", OUT)
