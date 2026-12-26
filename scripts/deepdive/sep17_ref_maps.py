#!/usr/bin/env python3
"""17 Sep 2014 deep dive: the reference run's final maps at 177.9 / 179.2 MHz.

Mean of the 28 Stokes I frames (10 s, beam corrected, helioprojective) of each channel, in
brightness temperature, agreed colour table: jet, linear 0-1.6 MK, contours at 30/50/70/90 %
of the peak, circles at 1 and 2 solar radii.
Input: the run's final_hpcs FITS copied to data/quiet2014/sep17/wt_ref_final_hpcs.
"""
import glob
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
from astropy.io import fits

plt.rcParams["svg.fonttype"] = "none"
ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/quiet2014/sep17/wt_ref_final_hpcs"
OUT = ROOT / "figures/quiet2014/sep17_wt"
K_B, C = 1.380649e-23, 299792458.0
RSUN = 954.3   # arcsec, 17 Sep 2014 03:22 UT


def tb_mk(img, h):
    nu = h["CRVAL3"] if h.get("CTYPE3", "").startswith("FREQ") else h["CRVAL4"]
    om = np.pi * np.radians(h["BMAJ"]) * np.radians(h["BMIN"]) / (4 * np.log(2))
    return img * 1e-26 * C**2 / (2 * K_B * nu**2 * om) / 1e6, nu / 1e6


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(1, 2, figsize=(11, 5.2), constrained_layout=True)
    for a, f in zip(ax, ("177.91", "179.19")):
        files = sorted(glob.glob(str(SRC / f"*_freq_{f}_pol_IQUV_pbcor_HPC.fits")))
        h = fits.getheader(files[0])
        stack = np.array([fits.getdata(x)[0, 0] for x in files])
        tb, mhz = tb_mk(np.nanmean(stack, axis=0), h)
        n = tb.shape[1]
        pix = abs(h["CDELT1"])                       # arcsec (HPLN/HPLT in arcsec)
        e = [(-(h["CRPIX1"] - 1) - 0.5) * pix, (n - h["CRPIX1"] + 0.5) * pix,
             (-(h["CRPIX2"] - 1) - 0.5) * pix, (tb.shape[0] - h["CRPIX2"] + 0.5) * pix]
        im = a.imshow(tb, origin="lower", extent=e, cmap="jet", vmin=0, vmax=1.6)
        pk = np.nanmax(tb)
        a.contour(tb, levels=[q * pk for q in (0.3, 0.5, 0.7, 0.9)], extent=e, colors="w", linewidths=0.6)
        for r in (1, 2):
            a.add_patch(plt.Circle((0, 0), r * RSUN, fill=False, color="w", lw=0.8, ls="--"))
        a.set_xlim(-2.5 * RSUN, 2.5 * RSUN); a.set_ylim(-2.5 * RSUN, 2.5 * RSUN)
        a.set_xlabel("solar X (arcsec)"); a.set_ylabel("solar Y (arcsec)")
        iy, ix = np.unravel_index(np.nanargmax(tb), tb.shape)
        a.set_title(f"{mhz:.2f} MHz, Stokes I, mean of {len(files)} × 10 s\n"
                    f"peak {pk:.2f} MK at ({e[0] + (ix + 0.5) * pix:+.0f}″, {e[2] + (iy + 0.5) * pix:+.0f}″)")
        print(f"{mhz:.2f} MHz: {len(files)} frames, peak {pk:.2f} MK")
    fig.colorbar(im, ax=ax, label="brightness temperature (million K)", shrink=0.85)
    fig.suptitle("17 Sep 2014 03:20–03:25 UT, deep-dive reference run (P-AIRCARS, Hyd A)")
    for ext in ("svg", "png"):
        fig.savefig(OUT / f"ref_run_maps.{ext}", dpi=130)


if __name__ == "__main__":
    main()
