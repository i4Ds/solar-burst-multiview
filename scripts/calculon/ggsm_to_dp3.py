#!/usr/bin/env python3
"""Write a DP3 / makesourcedb sky model from the GGSM FITS catalogue (hyperdrive's
GGSM_updated.fits: Name, RAJ2000, DEJ2000, S_200, alpha, beta, a, b, pa).

Spectrum: S(nu) = S_200 (nu/200 MHz)^alpha exp(beta ln^2(nu/200 MHz)), which is DP3's
logarithmic spectral index [alpha, beta] at 200 MHz. Keeps the NSRC brightest sources
(true flux at --freq) within --radius of the pointing; sources with a major axis above
--gauss-min arcsec are Gaussians, the rest points. DP3 applies the MWA beam itself.

  python3 ggsm_to_dp3.py GGSM_updated.fits --ra 332.39 --dec -14.68 --out 3c444.skymodel
"""
import argparse
import numpy as np
from astropy.io import fits

ap = argparse.ArgumentParser()
ap.add_argument("ggsm")
ap.add_argument("--ra", type=float, required=True, help="pointing RA (deg)")
ap.add_argument("--dec", type=float, required=True, help="pointing Dec (deg)")
ap.add_argument("--radius", type=float, default=20.0, help="deg")
ap.add_argument("--freq", type=float, default=108e6, help="Hz, for ranking")
ap.add_argument("--nsrc", type=int, default=300)
ap.add_argument("--gauss-min", type=float, default=180.0, help="arcsec")
ap.add_argument("--out", required=True)
a = ap.parse_args()

d = fits.open(a.ggsm)[1].data
ra, dec = np.radians(d["RAJ2000"].astype(float)), np.radians(d["DEJ2000"].astype(float))
r0, d0 = np.radians(a.ra), np.radians(a.dec)
sep = np.degrees(np.arccos(np.clip(np.sin(dec) * np.sin(d0) + np.cos(dec) * np.cos(d0) * np.cos(ra - r0), -1, 1)))
x = np.log(a.freq / 200e6)
s = d["S_200"] * np.exp(d["alpha"] * x + np.nan_to_num(d["beta"]) * x * x)
sel = np.where((sep < a.radius) & np.isfinite(s) & (s > 0))[0]
sel = sel[np.argsort(-s[sel])][: a.nsrc]


def hms(v):
    v = (v % 360) / 15
    h = int(v); m = int((v - h) * 60); sec = ((v - h) * 60 - m) * 60
    return f"{h:02d}:{m:02d}:{sec:07.4f}"


def dms(v):
    sg = "-" if v < 0 else "+"; v = abs(v)
    dg = int(v); m = int((v - dg) * 60); sec = ((v - dg) * 60 - m) * 60
    return f"{sg}{dg:02d}.{m:02d}.{sec:07.4f}"


with open(a.out, "w") as f:
    # One patch for all sources: DDECal then solves one direction (direction-independent
    # gains). Without a Patch column every source is its own direction (job 365775:
    # 300 directions, no convergence in 200 iterations).
    f.write("FORMAT = Name, Type, Patch, Ra, Dec, I, ReferenceFrequency='200000000', "
            "SpectralIndex='[]', LogarithmicSI, MajorAxis, MinorAxis, Orientation\n")
    f.write(f", , field, {hms(a.ra)}, {dms(a.dec)}\n")
    for i in sel:
        maj, mnr, pa = float(d["a"][i]), float(d["b"][i]), float(d["pa"][i])
        beta = float(np.nan_to_num(d["beta"][i]))
        name = "s%d" % i
        if np.isfinite(maj) and maj > a.gauss_min:
            f.write(f"{name}, GAUSSIAN, field, {hms(d['RAJ2000'][i])}, {dms(d['DEJ2000'][i])}, {d['S_200'][i]:.5f}, , "
                    f"[{d['alpha'][i]:.5f},{beta:.5f}], true, {maj:.1f}, {mnr:.1f}, {pa:.1f}\n")
        else:
            f.write(f"{name}, POINT, field, {hms(d['RAJ2000'][i])}, {dms(d['DEJ2000'][i])}, {d['S_200'][i]:.5f}, , "
                    f"[{d['alpha'][i]:.5f},{beta:.5f}], true, , , \n")
print(f"{len(sel)} sources within {a.radius} deg, total {s[sel].sum():.0f} Jy at {a.freq/1e6:.1f} MHz; "
      f"brightest {d['Name'][sel[0]]} {s[sel[0]]:.0f} Jy")
