#!/usr/bin/env python3
"""12 July 2014 P-AIRCARS (Vir A, Stokes I, 10 s, 24 coarse channels): per-frame check.

Left: summed Stokes I within 2 R_sun per frame, divided by that channel's median
(frames far from 1 are dropouts or interference). Right: centroid of the emission above
50 % of the frame peak, solar X and Y (arcsec), median over frames within 20 % of the
channel median flux. Input: the quick-look cubes from series_v2.sh (make_cube.py).

    python scripts/jul12_paircars_qc.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

D = Path("data/quiet2015/jul12/paircars")
OUT = Path("figures/quiet2015/jul12_paircars_qc.png")
RSUN = 945.0  # arcsec, 12 July 2014


def main() -> None:
    rows, freqs, cents, times = [], [], [], None
    for f in sorted(D.glob("1089174016_ch*_full10s_stokesI.npz")):
        z = np.load(f)
        times = [f"{t[8:10]}:{t[10:12]}:{t[12:]}" for t in z["times"]]
        x0, x1, y0, y1 = z["extent"]
        ny, nx = z["data"].shape[-2:]
        xs = x0 + (np.arange(nx) + 0.5) * (x1 - x0) / nx
        ys = y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny
        X, Y = np.meshgrid(xs, ys)
        disk = np.hypot(X, Y) < 2 * RSUN
        for c, fr in enumerate(z["freqs"]):
            cube = np.nan_to_num(z["data"][:, c])
            tot = np.array([im[disk].sum() for im in cube])
            norm = tot / np.median(tot)
            good = np.abs(norm - 1) < 0.2
            cx, cy = [], []
            for im in cube[good]:
                w = np.where(im > 0.5 * im.max(), im, 0.0)
                cx.append((w * X).sum() / w.sum())
                cy.append((w * Y).sum() / w.sum())
            rows.append(norm)
            freqs.append(float(fr))
            cents.append((np.median(cx), np.median(cy), int(good.sum())))
    order = np.argsort(freqs)
    rows = np.array(rows)[order]
    freqs = np.array(freqs)[order]
    cents = [cents[i] for i in order]

    fig, ax = plt.subplots(1, 2, figsize=(15, 7.5), constrained_layout=True,
                           gridspec_kw={"width_ratios": [1.6, 1]})
    im = ax[0].imshow(rows, aspect="auto", cmap="RdBu_r", vmin=0, vmax=2, origin="lower")
    ax[0].set_yticks(range(len(freqs)), [f"{f:.2f}" for f in freqs], fontsize=7)
    ax[0].set_xticks(range(len(times)), [t[3:] if t else "" for t in times], rotation=90, fontsize=7)
    ax[0].set_xlabel("frame centre (04:MM:SS UT)")
    ax[0].set_ylabel("frequency (MHz)")
    ax[0].set_title("summed Stokes I within 2 R☉ / channel median")
    fig.colorbar(im, ax=ax[0], fraction=0.04)
    cx = [c[0] for c in cents]
    cy = [c[1] for c in cents]
    ax[1].plot(freqs, cx, "o-", label="solar X (west +)")
    ax[1].plot(freqs, cy, "s-", label="solar Y (north +)")
    ax[1].axhline(0, color="grey", lw=0.8)
    ax[1].set_xlabel("frequency (MHz)")
    ax[1].set_ylabel("centroid of emission > 50 % of peak (arcsec)")
    ax[1].set_title("centroid, median over good frames")
    ax[1].legend()
    fig.suptitle("12 July 2014, 04:20–04:24 UT. P-AIRCARS, Vir A calibrator, Stokes I, 10 s, "
                 "24 coarse channels (quick-look cubes).", fontsize=11)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=120)
    print(f"wrote {OUT}")
    for f, r, (x, y, n) in zip(freqs, rows, cents):
        bad = [times[i][3:] for i in np.nonzero(np.abs(r - 1) >= 0.2)[0]]
        print(f"{f:7.2f} MHz  good {n:2d}/{len(r)}  centroid {x:+5.0f} {y:+5.0f}  off: {' '.join(bad)}")


if __name__ == "__main__":
    main()
