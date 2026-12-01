#!/usr/bin/env python3
"""Cen A imaged with each bandpass applied to the calibrator itself, 1 or 4 December 2015.

Rows: CASA phase-only bandpass against a 1 Jy point source at the phase centre (the
recipe behind the first CASA maps); CASA phase-only bandpass against the P-AIRCARS
sky model (GGSM through the tile beam, hyperdrive); P-AIRCARS bandpass.
Columns 108 / 162 / 217 / 240 MHz. Briggs 0, phase centre NGC 5128 (cyan cross).

    python scripts/cena_selfcheck_plot.py dec4

FITS from /scratch/$USER/mwa/quiet_noon/<CAL>/selfcheck/ copied to
data/quiet2015/<day>_cena_selfcheck/.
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
DAYS = {
    "dec1": {"cal": "1132966928", "when": "1 December 2015 01:02 UT", "point": "casa"},
    "dec4": {"cal": "1133236576", "when": "4 December 2015 03:56 UT", "point": "casa_raw"},
}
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
    day = sys.argv[1] if len(sys.argv) > 1 else "dec4"
    cfg = DAYS[day]
    rows = ((cfg["point"], "CASA bandpass,\npoint-source model"),
            ("casa_model", "CASA bandpass,\nP-AIRCARS sky model"),
            ("paircars", "P-AIRCARS bandpass"))
    d = REPO / "data" / "quiet2015" / f"{day}_cena_selfcheck"
    fig, axes = plt.subplots(3, 4, figsize=(17.5, 13.6), constrained_layout=True)
    for r, (key, name) in enumerate(rows):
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
            if r == len(rows) - 1:
                ax.set_xlabel("ΔRA (arcsec)")
            print(f"{key:9s} {lab} MHz  peak {s['peak']:.4g}  rms {s['rms']:.3g}  peak/rms {s['dr']:.0f}  "
                  f"offset {s['off']:.0f}\"  max within 30' {s['near']:.4g}  min {s['min']:.3g}")
    fig.suptitle(f"Cen A {cfg['cal']}, {cfg['when']}, each bandpass applied to the "
                 "calibrator. Briggs 0, 40″ cells, phase centre NGC 5128 (cyan cross).", fontsize=11)
    out = REPO / "figures" / "quiet2015" / f"{day}_cena_selfcheck.png"
    fig.savefig(out, dpi=110)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
