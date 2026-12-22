#!/usr/bin/env python3
"""Our remake of Sharma et al. 2022 (§4.1-4.3) next to the paper's panels for one band.

Rows: Fig. 7A burst count, Fig. 7B 1σ temporal rms, Fig. 11A total time-averaged
map (6σ samples removed), Fig. 12A time-average of the bursts. Left: our cube
(scripts/sharma_remake_cubes.py) through solarburst.bursts.detect (psf rule, as
for Sharma's own file). Right: the paper panel, cut from the PDF (Zotero), which
is not stored in git.

    python scripts/sharma_remake_vs_paper.py 084-085 PAPER_DIR OUT.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, TwoSlopeNorm
from matplotlib.patches import Circle

from solarburst.bursts import detect
from solarburst.maps import load_sub_cube

ROOT = Path(__file__).resolve().parents[1]
MHZ = {"084-085": 108, "093-094": 120, "103-104": 133, "113-114": 145, "139-140": 179,
       "153-154": 197, "169-170": 217, "187-188": 240}
ORDER = list(MHZ)
# panel boxes (x0, y0, x1, y1) in the extracted images, 108 MHz panel; others by column/row step
BOX = {
    "fig7A": ((185, 5, 579, 400), (452, 413)),
    "fig7B": ((185, 1025, 565, 1403), (436, 400)),
    "fig11": ((122, 12, 442, 332), (418, 336)),
    "fig12": ((166, 5, 523, 362), (375, 378)),
}
CLIM11 = {108: 200, 120: 100, 133: 100, 145: 100}


def panel(img, key, mhz):
    (x0, y0, x1, y1), (dx, dy) = BOX[key]
    i = ORDER.index([k for k, v in MHZ.items() if v == mhz][0])
    c, r = i % 4, i // 4
    return img[y0 + r * dy : y1 + r * dy, x0 + c * dx : x1 + c * dx]


def main() -> int:
    ch, paper, out = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    mhz = MHZ[ch]
    s = load_sub_cube(ROOT / f"data/sharma_remake/Tb_20151203_{ch}_ours.npz")
    b = detect(s["cube"], bmaj_deg=s["bmaj_deg"], bmin_deg=s["bmin_deg"], cell_arcsec=50.0, min_pix="psf",
               jump_mad=5.0)
    e = [-5000, 5000, -5000, 5000]
    rows = [
        ("fig7", "fig7A", f"Burst count (Fig. 7A)\n{len(b.events)} bursts", b.counts, dict(cmap="YlOrBr", norm=LogNorm(1, 100)), "number"),
        ("fig7", "fig7B", "rms of the 6σ samples (Fig. 7B)", np.ma.masked_less_equal(b.burst_rms, 0),
         dict(cmap="YlOrRd", norm=LogNorm(100, 800)), "T_B (K)"),
        ("fig11", "fig11", "Mean without 6σ samples (Fig. 11A)", b.quiet_mean,
         dict(cmap="RdBu_r", norm=TwoSlopeNorm(0, -CLIM11.get(mhz, 50), CLIM11.get(mhz, 50))), "T_B (K)"),
        ("fig12", "fig12", "Mean of the bursts (Fig. 12A)", np.ma.masked_less_equal(b.burst_mean / 1e3, 0),
         dict(cmap="YlOrRd", norm=LogNorm(2, 9)), "T_B (kK)"),
    ]
    fig, ax = plt.subplots(4, 2, figsize=(8.6, 16))
    for r, (fname, key, title, img, kw, unit) in enumerate(rows):
        a = ax[r, 0]
        im = a.imshow(img, origin="lower", extent=e, interpolation="nearest", **kw)
        a.add_patch(Circle((0, 0), s["rsun_arcsec"], fill=False, color="k", lw=0.8))
        a.set_xlim(-2500, 2500)
        a.set_ylim(-2500, 2500)
        a.set_title(f"Our remake: {title}", fontsize=9)
        a.set_xlabel("Solar X (arcsec)", fontsize=8)
        a.set_ylabel("Solar Y (arcsec)", fontsize=8)
        a.tick_params(labelsize=7)
        fig.colorbar(im, ax=a, shrink=0.8).set_label(unit, fontsize=8)
        p = plt.imread(paper / f"{fname}.jpeg")
        ax[r, 1].imshow(panel(p, key, mhz))
        ax[r, 1].set_axis_off()
        ax[r, 1].set_title(f"Sharma et al. 2022, Fig. {key[3:]}, {mhz} MHz", fontsize=9)
    fig.suptitle(f"{mhz} MHz: our remake ({b.n_frames} of {len(s['cube'])} frames kept, "
                 f"beam {s['bmaj_deg']*60:.1f}'x{s['bmin_deg']*60:.1f}') vs the paper", fontsize=10)
    fig.tight_layout()
    fig.savefig(out, dpi=100)
    print("wrote", out, len(b.events), b.n_frames, round(b.sigma_map, 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
