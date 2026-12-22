#!/usr/bin/env python3
"""Crop residual frames around the Sun (ephemeris) into one npz per band and scan.

    python crop_sun.py FRAMEDIR MS OUT.npz [--half 120]

Frame k (B_####.fits) is the k-th distinct TIME of MS (casa_frames.py). The Sun
pixel is computed once per scan, at mid-scan, as solarburst.maps.solar_pixel
(apparent RA/Dec of the Sun on the image WCS); the Sun moves < 15″ in 5 min.
Stores the crop (nt, 2·half, 2·half) in Jy/beam, the Sun position inside the
crop (fractional, 0-indexed), times (MJD s), beams, cell, frequency.
"""

from __future__ import annotations

import argparse
import glob
import os
import re

import numpy as np
from astropy.io import fits
from astropy.time import Time
from casacore.tables import table


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("framedir")
    p.add_argument("ms")
    p.add_argument("out")
    p.add_argument("--half", type=int, default=120)
    a = p.parse_args()
    times = np.unique(np.round(table(a.ms, ack=False).getcol("TIME"), 3))
    files = sorted(glob.glob(f"{a.framedir}/B_*.fits"))
    if not files:
        raise SystemExit("no frames")
    idx = np.array([int(re.findall(r"\d+", os.path.basename(f))[-1]) for f in files])
    h0 = fits.getheader(files[0])
    tmid = Time(times[len(times) // 2] / 86400.0, format="mjd", scale="utc")
    h0["DATE-OBS"] = tmid.isot
    from solarburst.maps import solar_pixel

    sx, sy = solar_pixel(h0)
    x0, y0 = int(round(sx)) - a.half, int(round(sy)) - a.half
    n = 2 * a.half
    cube = np.full((len(files), n, n), np.nan, np.float32)
    bmaj, bmin, bpa = (np.full(len(files), np.nan) for _ in range(3))
    for i, f in enumerate(files):
        h = fits.getheader(f)
        d = fits.getdata(f).squeeze()
        cube[i] = d[y0 : y0 + n, x0 : x0 + n]
        bmaj[i], bmin[i], bpa[i] = h.get("BMAJ", np.nan), h.get("BMIN", np.nan), h.get("BPA", np.nan)
    np.savez_compressed(
        a.out, cube=cube, idx=idx, time=times[idx], sun_xy=(sx - x0, sy - y0), bmaj=bmaj, bmin=bmin, bpa=bpa,
        cell=abs(h0["CDELT1"]) * 3600, freq=h0.get("CRVAL3"), crval=(h0["CRVAL1"], h0["CRVAL2"]),
        sun_pix_full=(sx, sy), ms=a.ms,
    )
    print("CROP_OK", len(files), cube.shape, (sx, sy), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
