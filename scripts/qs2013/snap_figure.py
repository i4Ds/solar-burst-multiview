"""Snapshot images of the 1 December 2015 Sun with each bandpass (docs/qs-2013-calibrators.md).

    python scripts/qs2013/snap_figure.py SNAPDIR

SNAPDIR holds the sun_<case>_ch<pair>-image.fits and metrics.csv of
scripts/calculon/qs2013/snap-test.sbatch. Writes figures/quiet2013/snapshot_bandpass.svg.
One colour scale per row (Jy/beam), so a row shows the flux each bandpass recovers.
"""
import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from astropy.coordinates import SkyCoord, get_sun
from astropy.io import fits
from astropy.time import Time
from astropy.wcs import WCS

plt.rcParams["svg.fonttype"] = "none"
ROOT = Path(__file__).resolve().parents[2]
snap = Path(sys.argv[1])
met = pd.read_csv(snap / "metrics.csv").set_index("image")
CASES = [("near", "Cen A, same day\n(−2.8 h)"), ("d7", "Cen A\n+7 days"),
         ("d440", "Hyd A\n−440 days"), ("d461", "Cen A\n−461 days"), ("none", "no bandpass")]
PAIRS = [("84-85", "108 MHz (ch 84-85)"), ("169-170", "217 MHz (ch 169-170)")]
HALF = 1.5  # deg around the Sun

fig, axes = plt.subplots(2, len(CASES), figsize=(12, 5.6), constrained_layout=True)
for r, (pair, plabel) in enumerate(PAIRS):
    cuts = []
    for case, _ in CASES:
        f = snap / f"sun_{case}_ch{pair}-image.fits"
        h = fits.getheader(f); im = fits.getdata(f)[0, 0]
        w = WCS(h).celestial
        s = get_sun(Time(h["DATE-OBS"])); s = SkyCoord(s.ra, s.dec)
        x, y = w.world_to_pixel(s)
        n = int(HALF / abs(h["CDELT2"]))
        cuts.append(im[int(y) - n:int(y) + n, int(x) - n:int(x) + n])
    vmax = max(np.nanmax(c) for c in cuts)
    for c, ((case, clabel), cut) in enumerate(zip(CASES, cuts)):
        ax = axes[r, c]
        m = met.loc[f"sun_{case}_ch{pair}-image.fits"]
        ims = ax.imshow(cut, origin="lower", cmap="inferno", vmin=-0.05 * vmax, vmax=vmax,
                        extent=[HALF, -HALF, -HALF, HALF], rasterized=True)
        ax.add_patch(plt.Circle((0, 0), 16 / 60, fill=False, color="w", lw=0.6, ls="--"))
        ax.set_title(f"{clabel}\npeak {m.peak:.1f} Jy/beam, DR {m.dr:.0f}" if r == 0
                     else f"peak {m.peak:.1f} Jy/beam, DR {m.dr:.0f}", fontsize=9)
        ax.tick_params(labelsize=7)
        if c == 0:
            ax.set_ylabel(f"{plabel}\nDec offset (deg)", fontsize=9)
        if r == 1:
            ax.set_xlabel("RA offset (deg)", fontsize=8)
    fig.colorbar(ims, ax=axes[r, :], shrink=0.85, label="Jy/beam")
fig.suptitle("1 Dec 2015 Sun, 10 s, before self-calibration: one bandpass per column "
             "(dashed: optical disc)", fontsize=10)
out = ROOT / "figures/quiet2013/snapshot_bandpass.svg"
fig.savefig(out)
if os.environ.get("PREVIEW"):
    fig.savefig(out.with_suffix(".png"), dpi=80)
print(out)
