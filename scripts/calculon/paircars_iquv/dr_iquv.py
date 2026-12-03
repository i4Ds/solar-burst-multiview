#!/usr/bin/env python3
"""Stokes I dynamic range (P-AIRCARS calc_solar_image_stat) and peak |Q|,|U|,|V| / peak I
of the 10 s full-Stokes P-AIRCARS frames of 4 December 2015.

    source ~/paircars/env.sh; python dr_iquv.py <imagedir>/pbcor_images
"""
import glob
import os
import sys
import tempfile

import numpy as np
from astropy.io import fits

from paircars.utils.image_utils import calc_solar_image_stat

rows = {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*_pol_IQUV_pbcor.fits"))):
    d = np.squeeze(fits.getdata(f))  # (4, y, x): I Q U V
    h = fits.getheader(f)
    with tempfile.NamedTemporaryFile(suffix=".fits", delete=False) as t:
        fits.writeto(t.name, d[0].astype(np.float32), h, overwrite=True)
        s = calc_solar_image_stat(t.name)
    os.unlink(t.name)
    pk = np.nanmax(d[0])
    frac = [np.nanmax(np.abs(d[k])) / pk for k in (1, 2, 3)]
    freq = f.split("_freq_")[1].split("_")[0]
    rows.setdefault(freq, []).append((s[6], *frac))
    print(os.path.basename(f), f"DR {s[6]:.0f}  |Q|/I {frac[0]:.3f} |U|/I {frac[1]:.3f} |V|/I {frac[2]:.3f}", flush=True)
for freq, r in rows.items():
    a = np.array(r)
    print(f"SUMMARY {freq} MHz  {len(a)} frames  DR median {np.median(a[:,0]):.0f} (min {a[:,0].min():.0f}, max {a[:,0].max():.0f})"
          f"  median |Q|/I {np.median(a[:,1]):.3f} |U|/I {np.median(a[:,2]):.3f} |V|/I {np.median(a[:,3]):.3f}")
