#!/usr/bin/env python3
"""15 October 2014 deep dive: what the pipeline imaged.

oct15_maps.svg: Stokes I and V (mean of the 28 frames of 10 s) at 88.31, 108.80, 145.91 and
195.84 MHz, and AIA 193 Å, with NOAA 12187 (on the disk) and NOAA 12192 (about 20 degrees
behind the east limb) marked. Region positions: NOAA SRS, rotated to 04:03 UT
(12187 S09E44 at 15 Oct 00 UT; 12192 S13E68 at 18 Oct 00 UT), 13.2 deg/day.

Input: data/quiet2014/deepdive/oct15/ (scan-mean maps from scripts/calculon/deepdive/iquv_mean.py,
copied from /scratch/andre_csillaghy/qs/deepdive/1097380880/), AIA 193 Å synoptic FITS (argument).
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import astropy.units as u
import matplotlib.pyplot as plt
import numpy as np
from astropy.coordinates import SkyCoord
from astropy.time import Time
from sunpy.coordinates import frames, get_body_heliographic_stonyhurst
import sunpy.visualization.colormaps  # noqa: F401  (registers sdoaia193)

from solarburst.config import REPO_ROOT

D = REPO_ROOT / "data" / "quiet2014" / "deepdive" / "oct15"
OUT = REPO_ROOT / "figures" / "quiet2014" / "oct15_deepdive"
OUT.mkdir(parents=True, exist_ok=True)
T = Time("2014-10-15T04:03:30")
RSUN = 962.0


def region(lat, lon_e, tref, r=1.0):
    obs = get_body_heliographic_stonyhurst("earth", T)
    lon = -lon_e + 13.2 * (T - Time(tref)).to_value(u.day)
    c = SkyCoord(lon * u.deg, lat * u.deg, r * u.R_sun, frame=frames.HeliographicStonyhurst, obstime=T)
    h = c.transform_to(frames.Helioprojective(observer=obs, obstime=T))
    return h.Tx.to_value(u.arcsec), h.Ty.to_value(u.arcsec)


REG = {"NOAA 12187": region(-9, 44, "2014-10-15T00:00"),
       "NOAA 12192, 0.3 R☉ above\n(region behind the limb)": region(-13, 68, "2014-10-18T00:00", 1.3)}


def marks(a, light=False):
    c = "w" if light else "k"
    a.add_patch(plt.Circle((0, 0), RSUN, fill=False, color=c, lw=1.0, ls="--"))
    for (name, (x, y)), mk, xyt in zip(REG.items(), ("x", "+"), ((150, -1250), (-1900, -1450))):
        a.plot(x, y, mk, color=c, ms=9, mew=1.6)
        a.annotate(name, (x, y), xytext=xyt, color=c, fontsize=6.5, ha="left", va="center",
                   arrowprops=dict(arrowstyle="-", color=c, lw=0.6))


freqs = ["88.31", "108.8", "145.91", "195.84"]
fig, axs = plt.subplots(2, 5, figsize=(16, 6.8), constrained_layout=True)
for j, f in enumerate(freqs):
    z = np.load(D / f"oct15_{f}_iquv.npz")
    x, y = z["x"], z["y"]
    ext = [x[0], x[-1], y[0], y[-1]]
    I, V = z["I"], z["V"]
    pk = np.nanmax(I)
    k = np.unravel_index(np.nanargmax(I), I.shape)
    for i, (m, cmap, lo, lab) in enumerate(((I, "inferno", 0, "I"), (V, "RdBu_r", -1, "V"))):
        a = axs[i, j]
        im = a.imshow(m / pk, origin="lower", extent=ext, cmap=cmap, vmin=lo, vmax=1)
        a.contour(x, y, I / pk, levels=[0.1, 0.3, 0.7], colors="0.6" if lab == "I" else "0.35", linewidths=1.0)
        marks(a, light=(lab == "I"))
        a.set_xlim(-2000, 1500); a.set_ylim(-1700, 1500); a.set_aspect("equal")
        a.tick_params(labelsize=6)
        t = f"{float(f):.2f} MHz, Stokes {lab}"
        if lab == "V":
            t += f"  (V/I at the I peak {V[k] / I[k]:+.2f})"
        a.set_title(t, fontsize=8)
        plt.colorbar(im, ax=a, shrink=0.75).ax.tick_params(labelsize=6)
# AIA
if len(sys.argv) > 1:
    from astropy.io import fits
    h = fits.open(sys.argv[1])[-1]
    img = h.data.astype(float); hd = h.header
    ny, nx = img.shape
    xa = (np.arange(nx) - (hd["CRPIX1"] - 1)) * hd["CDELT1"] + hd["CRVAL1"]
    ya = (np.arange(ny) - (hd["CRPIX2"] - 1)) * hd["CDELT2"] + hd["CRVAL2"]
    a = axs[0, 4]
    a.imshow(np.sqrt(np.clip(img / hd.get("EXPTIME", 1), 0, None)), origin="lower",
             extent=[xa[0], xa[-1], ya[0], ya[-1]], cmap="sdoaia193")
    marks(a, light=True)
    a.set_xlim(-2000, 1500); a.set_ylim(-1700, 1500); a.set_aspect("equal"); a.tick_params(labelsize=6)
    a.set_title(f"AIA 193 Å, {hd.get('DATE-OBS', '')[:16]} UT", fontsize=8)
else:
    axs[0, 4].set_visible(False)
axs[1, 4].set_visible(False)
fig.suptitle("15 October 2014, 04:01–04:05 UT, P-AIRCARS pipeline run: mean of 28 frames of 10 s. Colours: fraction "
             "of the Stokes I peak. Grey contours: I at 10, 30 and 70 %. Dashed circle: optical limb. ×, +: NOAA regions. Axes in arcsec.",
             fontsize=10)
fig.savefig(OUT / "oct15_maps.svg"); fig.savefig(OUT / "oct15_maps.png", dpi=90)
print("wrote", OUT / "oct15_maps.svg")
