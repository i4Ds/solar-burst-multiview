#!/usr/bin/env python3
"""Test: is the ~400" southward shift of the 12 July 2014 Sun a w-term effect of imaging
at the tile pointing (3.4 deg from the Sun) instead of at the MS phase centre (the Sun)?

One 10 s frame (index 12) of the Vir A-calibrated MS per band, imaged twice with the
same tclean settings as quiet_noon_casa_snap.py: phase centre at the metafits pointing
(RA/DEC, as in the gallery maps) and at the Sun (RAPHASE/DECPHASE). Prints the centroid
of the emission above 50 % of the peak relative to the ephemeris Sun, in arcsec equatorial
offsets: west = increasing column (CDELT1 < 0), north = increasing row.

    python jul12_phasecentre_test.py 125-126
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits

sys.path.insert(0, str(Path.home() / "mwa/sharma2020"))
import quiet_noon_casa_snap as snap  # noqa: E402
from solarburst.maps import load_casa_2d, solar_pixel  # noqa: E402
from casatasks import exportfits  # noqa: E402

SUN = "1089174016"
Q = Path(f"/scratch/{os.environ['USER']}/mwa/quiet_noon/{SUN}")
pair = sys.argv[1]
ms = str(Q / "cal_VirA" / f"{SUN}_ch{pair}.ms")
meta = Q / f"{SUN}.metafits"
out = Q / "phasecentre_test"
out.mkdir(exist_ok=True)
h = fits.getheader(meta)
start = snap.scan_start_from_metafits(meta)
tr = snap.casa_timerange(start, 12, 10.0)


def fmt(ra: float, dec: float) -> str:
    rh = ra / 15.0
    a, b = int(rh), int((rh - int(rh)) * 60)
    c = ((rh - a) * 60 - b) * 60
    s = "-" if dec < 0 else "+"
    d = abs(dec)
    e, f = int(d), int((d - int(d)) * 60)
    g = ((d - e) * 60 - f) * 60
    return f"J2000 {a:02d}h{b:02d}m{c:05.2f}s {s}{e:02d}d{f:02d}m{g:05.2f}s"


for tag, pc in (("pointing", snap.pointing_phasecenter(meta)),
                ("sun", fmt(float(h["RAPHASE"]), float(h["DECPHASE"])))):
    prefix = str(out / f"{pair}_{tag}")
    snap.rmtables(prefix)
    snap.image_tclean(ms, prefix, tr, 8000, pc, "corrected")
    exportfits(imagename=prefix + ".image", fitsimage=prefix + ".fits", overwrite=True)
    data, hdr = load_casa_2d(prefix + ".fits")
    sx, sy = solar_pixel(hdr)
    cell = abs(hdr["CDELT2"]) * 3600
    w = 60
    x0, y0 = int(round(sx)) - w, int(round(sy)) - w
    sub = data[y0:y0 + 2 * w, x0:x0 + 2 * w]
    m = sub > 0.5 * np.nanmax(sub)
    yy, xx = np.nonzero(m)
    wt = sub[m]
    cx = (np.sum(xx * wt) / wt.sum() + x0 - sx) * cell
    cy = (np.sum(yy * wt) / wt.sum() + y0 - sy) * cell
    print(f"RESULT {pair} {tag:8s} phasecentre {pc}  centroid(>50%) - Sun: "
          f"west {cx * -1 * np.sign(hdr['CDELT1']):+.0f}\"  north {cy:+.0f}\"", flush=True)
