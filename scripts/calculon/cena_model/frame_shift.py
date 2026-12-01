#!/usr/bin/env python3
"""Where is the Sun's emission in CASA frames made with the point-source vs the model bandpass?

For each day and band: mean of the test frames (default 286-291) from casa_su_raw and
casa_su_model, cropped around the apparent Sun, rotated by the P-angle to solar north;
centroid of the emission above 50 % of the peak, in solar X / Y arcsec.

    PYTHONPATH=~/mwa/sharma2020 python frame_shift.py [first last]
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
from astropy.time import Time
from scipy.ndimage import rotate
from sunpy.coordinates import sun

from solarburst.maps import crop_around_sun, header_cell_arcsec, load_casa_2d

Q = Path(f"/scratch/{os.environ['USER']}/mwa/quiet_noon")
DAYS = (("1 Dec", "1132976944"), ("4 Dec", "1133236216"))
BANDS = ("108", "162", "217", "240")
NPIX = 100


def centroid(paths: list[Path]) -> tuple[float, float, float] | None:
    acc = None
    for p in paths:
        data, hdr = load_casa_2d(p)
        crop, _, _ = crop_around_sun(data, hdr, NPIX)
        acc = crop.astype(float) if acc is None else acc + crop
    if acc is None:
        return None
    pang = float(sun.P(Time(hdr["DATE-OBS"])).to_value("deg"))
    img = rotate(np.nan_to_num(acc / len(paths)), pang, reshape=False, order=1)
    cell = header_cell_arcsec(hdr)
    yy, xx = np.mgrid[:NPIX, :NPIX]
    x = (xx - (NPIX - 1) / 2.0) * cell  # +column = west = +solar X
    y = (yy - (NPIX - 1) / 2.0) * cell
    w = np.where(img > 0.5 * img.max(), img, 0.0)
    return float((w * x).sum() / w.sum()), float((w * y).sum() / w.sum()), float(img.max())


def main() -> int:
    first, last = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (286, 291)
    for tag, obs in DAYS:
        for lab in BANDS:
            row = [f"{tag} {lab} MHz"]
            for var in ("raw", "model"):
                d = Q / obs / f"casa_su_{var}"
                paths = [d / f"{lab}MHz_{i:04d}.fits" for i in range(first, last + 1)]
                paths = [p for p in paths if p.exists()]
                c = centroid(paths)
                row.append(f"{var}: n={len(paths)} " + ("-" if c is None else f"({c[0]:+5.0f}, {c[1]:+5.0f}) peak {c[2]:.2f}"))
            print("   ".join(row), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
