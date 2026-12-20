#!/usr/bin/env python3
"""Figure: our CASA remake (our CASA residual images) against Sharma's residual cube.

Reads data/weakbursts/routeB_vs_paper.npz (scripts/weakbursts_routeB.py).
Writes figures/weakbursts/routeB_vs_paper.{png,svg}.

    python scripts/weakbursts_routeB_fig.py [--scale 0.55 --angle 18]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import gaussian_filter, rotate, zoom

ROOT = Path(__file__).resolve().parents[1]
NPZ = ROOT / "data/weakbursts/routeB_vs_paper.npz"
RSUN = 973.0


def b_on_a(img, scale, ang):
    """B frame (50″) on the paper cube's 200² pixel grid: zoom 2·scale, rotate ``ang`` (deg)."""
    up = rotate(zoom(np.nan_to_num(img), 2 * scale, order=1), ang, reshape=False, order=1)
    if up.shape[0] < 200:
        p = (200 - up.shape[0]) // 2 + 1
        up = np.pad(up, p)
    c = up.shape[0] // 2
    return up[c - 100 : c + 100, c - 100 : c + 100]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", type=float, default=0.55)
    ap.add_argument("--angle", type=float, default=18.0)
    a = ap.parse_args()
    z = np.load(NPZ, allow_pickle=True)
    A, B = z["A"], z["B"]
    sB = z["sB"]
    t0 = np.datetime64("2015-12-03T03:24:33.250")
    sA = np.array([(np.datetime64(str(t)) - t0).astype("timedelta64[ms]").astype(float) / 1000 for t in z["tA"]])
    evA, evB = json.loads(str(z["evA"])), json.loads(str(z["evB"]))

    fig, ax = plt.subplots(2, 3, figsize=(15.5, 10))
    ext = lambda n, c: [-(n - 1) / 2 * c, (n - 1) / 2 * c, -(n - 1) / 2 * c, (n - 1) / 2 * c]  # noqa: E731

    def disk(axis, r=RSUN):
        axis.add_patch(plt.Circle((0, 0), r, fill=False, color="c", lw=1))
        axis.set_xlim(-2500, 2500)
        axis.set_ylim(-2500, 2500)
        axis.set_xlabel("x from Sun centre (arcsec)")
        axis.set_ylabel("y (arcsec)")

    # (a) paper rms, (b) route B rms
    im = ax[0, 0].imshow(np.nanstd(A, 0), origin="lower", extent=ext(200, 25), cmap="inferno", rasterized=True)
    plt.colorbar(im, ax=ax[0, 0], label="K", shrink=0.8)
    disk(ax[0, 0])
    ax[0, 0].set_title("a  Sharma's residual maps: rms over 296 × 1 s\n(pixel 25″ as assumed so far; cyan = optical limb)", fontsize=10)
    im = ax[0, 1].imshow(np.nanstd(B, 0), origin="lower", extent=ext(B.shape[1], 50), cmap="inferno", rasterized=True, vmax=0.15)
    plt.colorbar(im, ax=ax[0, 1], label="Jy/beam", shrink=0.8)
    disk(ax[0, 1])
    ax[0, 1].set_title("b  Our CASA remake (15 s running median): rms over 592 × 0.5 s\n(sky orientation, celestial north up)", fontsize=10)

    # (c) brightest route B burst on the paper frame of the same second
    kB = 413
    kA = int(np.argmin(np.abs(sA - sB[kB])))
    hp = np.nan_to_num(A[kA]) - gaussian_filter(np.nan_to_num(A[kA]), 6)
    im = ax[0, 2].imshow(hp, origin="lower", cmap="gray", rasterized=True)
    plt.colorbar(im, ax=ax[0, 2], label="K (large scales removed)", shrink=0.8)
    bb = b_on_a(B[kB], a.scale, a.angle)
    lv = np.nanmax(bb) * np.array([0.3, 0.5, 0.7, 0.9])
    ax[0, 2].contour(bb, levels=lv, colors="r", linewidths=0.9)
    ax[0, 2].set_xlim(40, 160)
    ax[0, 2].set_ylim(40, 160)
    ax[0, 2].set_xlabel("pixel of Sharma's residual map")
    ax[0, 2].set_title(
        f"c  Sharma's map at {sA[kA]:.0f} s (grey) and our 63σ burst at {sB[kB]:.1f} s (red)\n"
        f"red mapped with pixel ratio {1/a.scale:.2f} and rotation {a.angle:.0f}° (best fit)",
        fontsize=10,
    )

    # (d) off-Sun noise per frame
    ax[1, 0].plot(sA, z["sigA"] / np.nanmedian(z["sigA"]), lw=0.9, label="Sharma's residual maps")
    ax[1, 0].plot(sB, z["sigB"] / np.nanmedian(z["sigB"]), lw=0.7, label="our CASA remake")
    ax[1, 0].set_ylim(0, 3)
    ax[1, 0].set_xlabel("time from 03:24:33.25 UT (s)")
    ax[1, 0].set_ylabel("off-Sun rms / its median")
    ax[1, 0].legend(fontsize=8)
    ax[1, 0].set_title("d  Off-Sun noise per frame: grows ×12 in Sharma's maps, flat in our CASA remake", fontsize=10)

    # (e) detected bursts in time and distance (route B distance at 50″, paper at 25″)
    ax[1, 1].scatter([sA[e["frame"]] for e in evA], [np.hypot(e["x_arcsec"], e["y_arcsec"]) for e in evA],
                     s=[3 * e["peak_snr_map"] for e in evA], c="tab:blue", alpha=0.7, label=f"Sharma's residual maps ({len(evA)})")
    ax[1, 1].scatter([sB[e["frame"]] for e in evB], [np.hypot(e["x_arcsec"], e["y_arcsec"]) for e in evB],
                     s=[3 * e["peak_snr_map"] for e in evB], c="tab:red", alpha=0.7, label=f"our CASA remake ({len(evB)})")
    ax[1, 1].axhline(RSUN, color="c", lw=0.8)
    ax[1, 1].set_xlabel("time from 03:24:33.25 UT (s)")
    ax[1, 1].set_ylabel("distance from Sun centre (arcsec)")
    ax[1, 1].legend(fontsize=8)
    ax[1, 1].set_title("e  Detected bursts (6σ, 5σ_map, PSF size rule)\nmarker size ∝ peak / σ_map", fontsize=10)

    # (f) route B burst positions on the route B rms map
    im = ax[1, 2].imshow(np.nanstd(B, 0), origin="lower", extent=ext(B.shape[1], 50), cmap="gray_r", rasterized=True, vmax=0.12)
    for e in evB:
        ax[1, 2].plot(e["x_arcsec"], e["y_arcsec"], "o", mfc="none", mec="r", ms=3 + e["peak_snr_map"] / 5)
    disk(ax[1, 2])
    ax[1, 2].set_title("f  Our CASA remake: bursts (red) on its rms map", fontsize=10)

    fig.suptitle("240 MHz, scan 1133148288, 3 December 2015, 03:24:33–03:29:29 UT: residual images, "
                 "Sharma's residual maps against our CASA remake", fontsize=12)
    fig.tight_layout()
    for ext_ in ("png", "svg"):
        fig.savefig(ROOT / f"figures/weakbursts/routeB_vs_paper.{ext_}", dpi=110)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
