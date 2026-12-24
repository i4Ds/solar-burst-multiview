"""Image grid of the 2013 calibrator test: one 10 s Stokes I image per run, 3 bands x N runs.

Each FITS file is <fitsdir>/<run>_<pair>.fits (P-AIRCARS final_hpcs image, JY/BEAM, HPC), here
03:51:14 UT on 1 Dec 2015. T_B from Rayleigh-Jeans with the clean beam; one colour scale per row,
set by the standard run (99.9th percentile).

    python scripts/qs2013/fulltest_figure.py data/quiet2013/fulltest/fits out.png \
        --runs reference near d7 d440 none
"""
import argparse

import matplotlib
import numpy as np
from astropy.io import fits

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

K, C, JY = 1.380649e-23, 299792458.0, 1e-26
TITLE = {"reference": "Reference\n(same-day Cen A, standard run)",
         "near": "Same-day Cen A\n(bandpass outside P-AIRCARS)",
         "d7": "Cen A 7 days away\n(bandpass outside)", "d440": "Hyd A 440 days away\n(bandpass outside)",
         "none": "No calibrator\n(Sun only)",
         "cal_near": "Same-day Cen A\n(P-AIRCARS calibrator step)",
         "cal_d7": "Cen A 7 days away\n(P-AIRCARS calibrator step)",
         "cal_d440": "Hyd A 440 days away\n(P-AIRCARS calibrator step)"}
ROWS = [("84-85", "108 MHz"), ("125-126", "160 MHz"), ("169-170", "217 MHz")]
W = 2.5


def load(fn):
    h = fits.getheader(fn)
    d = fits.getdata(fn)[0, 0].astype(float)
    bs = np.pi * np.radians(h["BMAJ"]) * np.radians(h["BMIN"]) / (4 * np.log(2))
    tb = d * JY * C**2 / (2 * K * h["CRVAL3"] ** 2 * bs) / 1e6
    rs = h["RSUN_OBS"]
    n = d.shape[0]
    x = ((np.arange(n) + 1 - h["CRPIX1"]) * h["CDELT1"] + h["CRVAL1"]) / rs
    y = ((np.arange(n) + 1 - h["CRPIX2"]) * h["CDELT2"] + h["CRVAL2"]) / rs
    ix, iy = np.abs(x) <= W, np.abs(y) <= W
    return tb[np.ix_(iy, ix)], [x[ix][0], x[ix][-1], y[iy][0], y[iy][-1]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fitsdir")
    ap.add_argument("out")
    ap.add_argument("--runs", nargs="+", default=["reference", "near", "d7", "d440", "none"])
    ap.add_argument("--notes", nargs="*", default=[], help="run:pair:text written on that panel")
    a = ap.parse_args()
    notes = {tuple(s.split(":", 2)[:2]): s.split(":", 2)[2].replace("\\n", "\n") for s in a.notes}
    nc = len(a.runs)
    fig, ax = plt.subplots(3, nc, figsize=(3 * nc, 9.6), constrained_layout=True, squeeze=False)
    for r, (p, lab) in enumerate(ROWS):
        imgs = {}
        for v in a.runs:
            try:
                imgs[v] = load(f"{a.fitsdir}/{v}_{p}.fits")
            except FileNotFoundError:
                pass
        vmax = np.nanpercentile(imgs["reference"][0], 99.9) if "reference" in imgs else None
        m = None
        for c, v in enumerate(a.runs):
            x = ax[r, c]
            x.set_xticks([-2, 0, 2])
            x.set_yticks([-2, 0, 2])
            x.tick_params(labelsize=8)
            if r == 0:
                x.set_title(TITLE.get(v, v), fontsize=11)
            if c == 0:
                x.set_ylabel(f"{lab}\n(R$_\\odot$)", fontsize=11)
            if v not in imgs:
                x.set_facecolor("#ddd")
                x.text(.5, .5, "no image yet", ha="center", va="center", transform=x.transAxes)
                x.set_xlim(-W, W)
                x.set_ylim(-W, W)
                x.set_aspect("equal")
                continue
            im, ext = imgs[v]
            m = x.imshow(im, origin="lower", extent=ext, cmap="jet", vmin=0, vmax=vmax)
            for rr in (1, 2):
                x.add_patch(plt.Circle((0, 0), rr, fill=False, color="w", lw=.8, ls="-" if rr == 1 else "--"))
            x.text(.03, .04, f"peak {np.nanmax(im):.2f} MK", color="w", fontsize=9, transform=x.transAxes)
            if (v, p) in notes:
                x.text(.5, .9, notes[(v, p)], color="w", ha="center", va="top", fontsize=9, transform=x.transAxes)
        if m is not None:
            fig.colorbar(m, ax=ax[r, :], shrink=.9, label="T$_B$ (MK), same scale across the row")
    fig.suptitle("1 Dec 2015 Sun, 03:51:14 UT (10 s), after P-AIRCARS self-calibration: each calibration "
                 "choice vs the standard run   (white: 1 and 2 R$_\\odot$)", fontsize=12)
    fig.savefig(a.out, dpi=72)


if __name__ == "__main__":
    main()
