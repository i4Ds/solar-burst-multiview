"""Map of the MWA tiles each run's self-calibration kept or threw out (selfcal_tiles.py CSV).

    python scripts/qs2013/tiles_figure.py tiles.csv out.png "108 MHz" run1=Title1 run2=Title2 ...
"""
import sys

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

csv, out, band = sys.argv[1:4]
runs = [s.split("=", 1) for s in sys.argv[4:]]
d = pd.read_csv(csv)
fig, ax = plt.subplots(1, len(runs), figsize=(5 * len(runs), 5), constrained_layout=True, squeeze=False)
for x, (run, title) in zip(ax[0], runs):
    g = d[d.run == run]
    ok, bad = g[g.flagged == 0], g[g.flagged == 1]
    far = np.hypot(g.east_m, g.north_m) > 1000
    x.scatter(ok.east_m, ok.north_m, s=22, color="#185FA5", label=f"used ({len(ok)})")
    x.scatter(bad.east_m, bad.north_m, s=40, marker="x", color="#A32D2D",
              label=f"thrown out by self-cal ({len(bad)}; {int((far & (g.flagged == 1)).sum())} of {int(far.sum())} beyond 1 km)")
    x.add_patch(plt.Circle((0, 0), 1000, fill=False, ls="--", color="#878787"))
    x.text(0, 1040, "1 km", ha="center", color="#5E5E5E", fontsize=9)
    x.set_xlim(-1800, 1800)
    x.set_ylim(-1500, 1700)
    x.set_aspect("equal")
    x.set_title(title)
    x.set_xlabel("east (m)")
    x.legend(loc="lower left", fontsize=8)
ax[0, 0].set_ylabel("north (m)")
fig.suptitle(f"MWA tiles used by the P-AIRCARS self-calibration, 1 Dec 2015, {band}", fontsize=12)
fig.savefig(out, dpi=80)
