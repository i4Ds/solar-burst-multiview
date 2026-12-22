"""Peak, off-Sun rms and dynamic range of the snapshot images (2013 calibrator test).
    python snap_metrics.py OUTDIR > metrics.csv
Sun position from astropy at the image time; rms from pixels 2-4 deg from the Sun."""
import glob
import sys

import numpy as np
from astropy.coordinates import get_sun, SkyCoord
from astropy.io import fits
from astropy.time import Time
from astropy.wcs import WCS
import astropy.units as u

print("image,peak,rms,dr,sun_sum_jy,peak_offset_arcmin")
for f in sorted(glob.glob(f"{sys.argv[1]}/*-image.fits")):
    h = fits.getheader(f); im = fits.getdata(f)[0, 0]
    w = WCS(h).celestial
    sun = get_sun(Time(h["DATE-OBS"]))
    sun = SkyCoord(sun.ra, sun.dec)
    yy, xx = np.indices(im.shape)
    sky = w.pixel_to_world(xx, yy)
    r = sky.separation(sun).deg
    on = r < 1.0
    ann = (r > 2) & (r < 4)
    peak = np.nanmax(im[on])
    rms = 1.4826 * np.nanmedian(np.abs(im[ann] - np.nanmedian(im[ann])))
    beam = np.pi * h["BMAJ"] * h["BMIN"] / (4 * np.log(2)) / abs(h["CDELT1"] * h["CDELT2"])
    iy, ix = np.unravel_index(np.nanargmax(np.where(on, im, -np.inf)), im.shape)
    off = sky[iy, ix].separation(sun).arcmin
    print(f"{f.split('/')[-1]},{peak:.4g},{rms:.4g},{peak / rms:.1f},{np.nansum(im[on]) / beam:.4g},{off:.1f}")
