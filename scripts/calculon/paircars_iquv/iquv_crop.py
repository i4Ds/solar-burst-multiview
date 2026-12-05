#!/usr/bin/env python3
"""Cut the P-AIRCARS full-Stokes HPC frames to +-2500" and pack one npz per frequency.

    python iquv_crop.py <imagedir>/final_hpcs <outdir> <tag>
-> <outdir>/<tag>_<freq>.npz: data (t, npol, y, x) Jy/beam (I Q U V, or I only), times, beam (bmaj, bmin, bpa
   in arcsec / deg), extent (arcsec), freq_mhz.
"""
import glob, os, sys
import numpy as np
from astropy.io import fits

src, out, tag = sys.argv[1:4]
HALF = 2500.0
files = sorted(glob.glob(os.path.join(src, "*_pbcor_HPC.fits")))
by = {}
for f in files:
    by.setdefault(f.split("_freq_")[1].split("_")[0], []).append(f)
for freq, fs in by.items():
    data, times, beams = [], [], []
    for f in fs:
        h = fits.getheader(f)
        d = np.squeeze(fits.getdata(f)).astype(np.float32)  # (4, y, x), or (y, x) for Stokes I only
        d = d[None] if d.ndim == 2 else d
        c = abs(h["CDELT1"])
        n = int(round(HALF / c))
        x0, y0 = int(round(h["CRPIX1"] - 1 - h["CRVAL1"] / c)), int(round(h["CRPIX2"] - 1 - h["CRVAL2"] / c))
        data.append(d[:, y0 - n:y0 + n + 1, x0 - n:x0 + n + 1])
        times.append(h["DATE-OBS"])
        beams.append((h["BMAJ"] * 3600, h["BMIN"] * 3600, h["BPA"]))
    ext = [-(n + 0.5) * c, (n + 0.5) * c, -(n + 0.5) * c, (n + 0.5) * c]
    np.savez_compressed(os.path.join(out, f"{tag}_{freq}.npz"), data=np.array(data), times=np.array(times),
                        beams=np.array(beams), extent=np.array(ext), freq_mhz=float(h["CRVAL3"]) / 1e6)
    print(freq, len(fs), np.array(data).shape, flush=True)
