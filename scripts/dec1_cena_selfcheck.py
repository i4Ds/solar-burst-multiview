#!/usr/bin/env python3
"""1 December 2015: Cen A 1132966928 imaged with each pipeline's own bandpass.

Rows: CASA phase-only bandpass solved against the GGSM sky model of Cen A
(hyperdrive vis-simulate, as P-AIRCARS does), as applied to the Sun for the CASA maps;
P-AIRCARS bandpass (as applied to the Sun before self-calibration).
Columns 108 / 162 / 217 / 240 MHz. Briggs 0, phase centre NGC 5128 (white cross).

    python scripts/dec1_cena_selfcheck.py [FITS_DIR]

FITS_DIR defaults to data/quiet2015/dec1_cena_selfcheck, from
/scratch/$USER/mwa/quiet_noon/1132966928/selfcheck/{108,162,217,240}MHz_{casa_model,paircars}.fits.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.io import fits

REPO = Path(__file__).resolve().parents[1]
BANDS = ("108", "162", "217", "240")
ROWS = (("casa_model", "CASA phase-only bandpass,\nGGSM sky model"), ("paircars", "P-AIRCARS bandpass"))
FOV = 5000.0


def load(path: Path):
    data = np.squeeze(fits.getdata(path)).astype(np.float64)
    hdr = fits.getheader(path)
    cell = abs(float(hdr["CDELT1"])) * 3600.0
    n = data.shape[-1]
    half = n / 2.0 * cell
    return data, cell, [half, -half, -half, half], hdr


def rms_off(img: np.ndarray) -> float:
    ny, nx = img.shape
    y, x = np.ogrid[:ny, :nx]
    r = np.hypot(x - (nx - 1) / 2.0, y - (ny - 1) / 2.0)
    v = img[(r > 0.35 * min(nx, ny)) & np.isfinite(img)]
    return float(np.median(np.abs(v - np.median(v))) * 1.4826)


def stats(img: np.ndarray, cell: float) -> dict:
    ny, nx = img.shape
    iy, ix = np.unravel_index(np.nanargmax(img), img.shape)
    dx = -(ix - nx / 2.0) * cell  # RA to the left
    dy = (iy - ny / 2.0) * cell
    rms = rms_off(img)
    pk = float(img[iy, ix])
    y, x = np.ogrid[:ny, :nx]
    near = np.hypot(x - nx / 2.0, y - ny / 2.0) * cell < 1800.0
    return {"peak": pk, "off": float(np.hypot(dx, dy)), "rms": rms, "dr": pk / rms,
            "near": float(np.nanmax(img[near])), "min": float(np.nanmin(img))}


def main() -> int:
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "data" / "quiet2015" / "dec1_cena_selfcheck"
    fig, axes = plt.subplots(2, 4, figsize=(17.5, 9.4), constrained_layout=True)
    for r, (key, name) in enumerate(ROWS):
        for c, lab in enumerate(BANDS):
            ax = axes[r, c]
            img, cell, ext, _ = load(d / f"{lab}MHz_{key}.fits")
            s = stats(img, cell)
            im = ax.imshow(img, origin="lower", extent=ext, cmap="inferno",
                           vmin=-0.05 * s["peak"], vmax=s["peak"], interpolation="nearest")
            ax.plot(0, 0, "+", color="cyan", ms=14, mew=1.4)
            ax.set_xlim(FOV, -FOV)
            ax.set_ylim(-FOV, FOV)
            ax.set_aspect("equal")
            ax.set_title(f"{lab} MHz  peak {s['peak']:.3g}  rms {s['rms']:.2g}\n"
                         f"peak/rms {s['dr']:.0f}  peak {s['off']:.0f}″ from NGC 5128", fontsize=9.5)
            fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02,
                         label="Jy/beam" if key == "paircars" else "uncalibrated amplitude")
            if c == 0:
                ax.set_ylabel(f"{name}\nΔDec (arcsec)")
            if r == 1:
                ax.set_xlabel("ΔRA (arcsec)")
            print(f"{key:9s} {lab} MHz  peak {s['peak']:.4g}  rms {s['rms']:.3g}  peak/rms {s['dr']:.0f}  "
                  f"offset {s['off']:.0f}\"  max within 30' {s['near']:.4g}  min {s['min']:.3g}")
    fig.suptitle("Cen A 1132966928, 1 December 2015 01:02 UT, each pipeline's own bandpass applied to the "
                 "calibrator. Briggs 0, 40″ cells, phase centre NGC 5128 (cyan cross).", fontsize=11)
    out = REPO / "figures" / "quiet2015" / "dec1_cena_selfcheck.png"
    fig.savefig(out, dpi=110)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
