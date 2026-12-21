#!/usr/bin/env python3
"""26 March 2015 deep dive, check 1: Stokes at the compact source, per channel (median of the 28 frames
of 10 s), against 8 December 2015. Input: the TSVs written by scripts/calculon/deepdive/srcpol.py
from the pipeline's full-Stokes HPC maps. Output: figures/quiet2015/mar26_deepdive/mar26_source_pol.svg

Panels: (a) V/I and U/I at the brightest point; (b) the rotation angle atan2(U, V), which is the
cross-hand phase error if the source is circularly polarised only (radio emission from the corona
has no linear polarisation left after Faraday rotation); (c) frame-to-frame variation of the
brightest point (std / mean); (d) position of the brightest point.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from solarburst.config import REPO_ROOT

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "data" / "quiet2015" / "deepdive"
OUT = REPO_ROOT / "figures" / "quiet2015" / "mar26_deepdive"
OUT.mkdir(parents=True, exist_ok=True)


def agg(name):
    d = pd.read_csv(SRC / f"{name}_srcpol.tsv", sep="\t")
    return d.groupby("mhz").agg(V=("V/I", "median"), U=("U/I", "median"), Q=("Q/I", "median"),
                                x=("x_peak", "median"), y=("y_peak", "median"),
                                cv=("I_peak", lambda s: s.std() / s.mean()), Vd=("V/I_disk_median", "median"))


m, d = agg("mar26"), agg("dec8")
fig, ax = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
a = ax[0, 0]
a.plot(m.index, m.V, "o-", color="C3", label="26 Mar, V/I at the source")
a.plot(m.index, m.U, "s--", color="C0", label="26 Mar, U/I at the source")
a.plot(m.index, m.Vd, ".:", color="0.4", label="26 Mar, V/I on the rest of the disk")
a.plot(d.index, d.V, "o-", color="C2", alpha=0.6, label="8 Dec, V/I at the brightest point")
a.axhline(0, color="k", lw=0.5)
a.set_xlabel("frequency (MHz)"); a.set_ylabel("fraction of Stokes I"); a.legend(fontsize=8)
a.set_title("(a) polarisation at the brightest point")
a = ax[0, 1]
strong = m[m.index > 95]
ang = np.degrees(np.arctan2(strong.U, strong.V))
a.plot(strong.index, ang, "o", color="C4")
for f, v in ang.items():
    a.annotate(f"{v:.0f}°", (f, v), textcoords="offset points", xytext=(3, 3), fontsize=7)
a.axhline(0, color="k", lw=0.5)
a.set_xlabel("frequency (MHz)"); a.set_ylabel("atan2(U, V) (degrees)")
a.set_title("(b) V turned into U: cross-hand phase error\nif the source has circular polarisation only (26 Mar, > 95 MHz)")
a = ax[1, 0]
a.plot(m.index, m.cv * 100, "o-", color="C3", label="26 Mar")
a.plot(d.index, d.cv * 100, "o-", color="C2", label="8 Dec")
a.set_xlabel("frequency (MHz)"); a.set_ylabel("std / mean over 28 frames (%)")
a.set_title("(c) frame-to-frame variation of the brightest point"); a.legend(fontsize=8)
a = ax[1, 1]
sc = a.scatter(m.x, m.y, c=m.index, cmap="viridis", s=30, label="26 Mar source")
a.plot([-344], [-10], "k*", ms=12, label="NOAA 2305 (S07E21)")
a.add_patch(plt.Circle((0, 0), 960, fill=False, color="brown"))
a.set_xlim(-1200, 1200); a.set_ylim(-1200, 1200); a.set_aspect("equal")
a.set_xlabel("Solar X (arcsec)"); a.set_ylabel("Solar Y (arcsec)"); a.legend(fontsize=8)
plt.colorbar(sc, ax=a, label="MHz")
a.set_title("(d) position of the brightest point (median over frames)")
fig.suptitle("26 March 2015: the compact source east of disk centre, from the pipeline's P-AIRCARS full-Stokes maps\n"
             "(3C444 calibration), median over 28 frames of 10 s. 8 December 2015 for comparison.", fontsize=11)
out = OUT / "mar26_source_pol.svg"
fig.savefig(out, dpi=120)
fig.savefig(out.with_suffix(".png"), dpi=90)
print("wrote", out)
print(ang.round(0).to_string())
