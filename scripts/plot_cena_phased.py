#!/usr/bin/env python3
"""Four-band Briggs 0 Cen A snapshot, phase centre NGC 5128.

    python scripts/plot_cena_phased.py FITS_DIR OUT.png --title "..."
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.io import fits

BANDS = ("108", "162", "217", "240")
FOV = 5000.0  # matches the 3 and 4 December Cen A crops


def load(path: Path) -> tuple[np.ndarray, float, list[float]]:
    data = np.squeeze(fits.getdata(path)).astype(np.float64)
    hdr = fits.getheader(path)
    cell = abs(float(hdr["CDELT1"])) * 3600.0
    n = data.shape[-1]
    half = n / 2.0 * cell
    # RA increases to the left (CASA / radio convention).
    extent = [half, -half, -half, half]
    return data, cell, extent


def rms_off(img: np.ndarray) -> float:
    ny, nx = img.shape
    y, x = np.ogrid[:ny, :nx]
    r = np.hypot(x - (nx - 1) / 2.0, y - (ny - 1) / 2.0)
    mask = r > 0.35 * min(nx, ny)
    v = img[mask]
    v = v[np.isfinite(v)]
    if v.size < 100:
        v = img[np.isfinite(img)]
    return float(np.median(np.abs(v - np.median(v))) * 1.4826)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("fits_dir", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--title", required=True)
    args = p.parse_args()

    fig, axes = plt.subplots(2, 2, figsize=(10.6, 9.6))
    for ax, lab in zip(axes.ravel(), BANDS):
        path = args.fits_dir / f"{lab}MHz_cena.fits"
        img, _cell, extent = load(path)
        peak = float(np.nanmax(img))
        rms = rms_off(img)
        im = ax.imshow(
            img,
            origin="lower",
            extent=extent,
            cmap="inferno",
            vmin=0.0,
            vmax=max(peak, 1e-6),
            interpolation="nearest",
        )
        ax.plot(0.0, 0.0, "+", color="white", ms=10, mew=1.4)
        ax.set_xlim(FOV, -FOV)
        ax.set_ylim(-FOV, FOV)
        ax.set_aspect("equal")
        ax.set_title(f"{lab} MHz  peak {peak:.1f} Jy/beam  rms {rms:.3g}", fontsize=10)
        ax.set_xlabel("ΔRA (arcsec)")
        ax.set_ylabel("ΔDec (arcsec)")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02, label="Jy/beam")
    fig.suptitle(args.title, fontsize=11)
    fig.tight_layout()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=130)
    plt.close(fig)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
