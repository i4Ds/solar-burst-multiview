#!/usr/bin/env python3
"""Deep dive maps for one test day: what the pipeline imaged.

<day>_maps.svg: Stokes I and V (mean of the 10 s frames over the scan) at four frequencies,
and AIA 193 Å, with NOAA regions marked. Region positions: NOAA SRS at 00 UT of the day,
rotated to the scan time at 13.2 deg/day.

Usage: day_maps.py jul12|sep17
Input: data/quiet2014/deepdive/<day>/ (scan-mean maps from iquv_mean.py, copied from
/scratch/andre_csillaghy/qs/deepdive/<obsid>/maps/), AIA 193 Å FITS in data/quiet2014/deepdive/.
"""
import sys

import matplotlib
matplotlib.use("Agg")
import astropy.units as u
import matplotlib.pyplot as plt
import numpy as np
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.time import Time
from sunpy.coordinates import frames, get_body_heliographic_stonyhurst
import sunpy.visualization.colormaps  # noqa: F401  (registers sdoaia193)

from solarburst.config import REPO_ROOT

DAYS = {
    "jul12": dict(
        obsid="1089174016", t="2014-07-12T04:22:30", t0="2014-07-12T00:00",
        title="12 July 2014, 04:20–04:25 UT",
        aia="aia193_20140712T042154.fits",
        freqs=["88.31", "131.84", "145.91", "195.84"],
        # name: (lat, lon east positive, radius in R_sun)
        regions={"NOAA 12108": (-7, -64, 1.0), "NOAA 12107": (-19, -80, 1.0),
                 "NOAA 12104 (at the limb)": (-12, -92, 1.0)},
        xlim=(-1500, 1800)),
    "sep17": dict(
        obsid="1094959208", t="2014-09-17T03:22:00", t0="2014-09-17T00:00",
        title="17 September 2014, 03:20–03:24 UT",
        aia="aia193_20140917T032214.fits",
        freqs=["88.31", "119.03", "145.91", "216.31"],
        regions={"NOAA 12164": (-13, -40, 1.0), "NOAA 12166": (12, 13, 1.0),
                 "NOAA 12165": (-8, -3, 1.0), "NOAA 12158": (16, -81, 1.0)},
        xlim=(-1500, 1800)),
}
RSUN = 955.0
MARKERS = ("x", "+", "^", "s")


def region(T, t0, lat, lon_e, r):
    obs = get_body_heliographic_stonyhurst("earth", T)
    lon = -lon_e + 13.2 * (T - Time(t0)).to_value(u.day)
    c = SkyCoord(lon * u.deg, lat * u.deg, r * u.R_sun, frame=frames.HeliographicStonyhurst, obstime=T)
    h = c.transform_to(frames.Helioprojective(observer=obs, obstime=T))
    return h.Tx.to_value(u.arcsec), h.Ty.to_value(u.arcsec)


def main(day):
    cfg = DAYS[day]
    D = REPO_ROOT / "data" / "quiet2014" / "deepdive" / day
    OUT = REPO_ROOT / "figures" / "quiet2014" / f"{day}_deepdive"
    OUT.mkdir(parents=True, exist_ok=True)
    T = Time(cfg["t"])
    reg = {n: region(T, cfg["t0"], *v) for n, v in cfg["regions"].items()}
    for n, (x, y) in reg.items():
        print(f"{n}: ({x:+.0f}, {y:+.0f}) arcsec")
    xl = cfg["xlim"]; yl = (-1600, 1600)

    def marks(a, light=False):
        c = "w" if light else "k"
        a.add_patch(plt.Circle((0, 0), RSUN, fill=False, color=c, lw=1.0, ls="--"))
        for (name, (x, y)), mk in zip(reg.items(), MARKERS):
            a.plot(x, y, mk, color=c, ms=8, mew=1.5, mfc="none", label=name)

    fig, axs = plt.subplots(2, 5, figsize=(16, 6.8), constrained_layout=True)
    for j, f in enumerate(cfg["freqs"]):
        z = np.load(D / f"d{cfg['obsid']}_{f}_iquv.npz")
        x, y = z["x"], z["y"]
        ext = [x[0], x[-1], y[0], y[-1]]
        I, V = z["I"], z["V"]
        pk = np.nanmax(I)
        k = np.unravel_index(np.nanargmax(I), I.shape)
        for i, (m, cmap, lo, lab) in enumerate(((I, "inferno", 0, "I"), (V, "RdBu_r", -1, "V"))):
            a = axs[i, j]
            im = a.imshow(m / pk, origin="lower", extent=ext, cmap=cmap, vmin=lo, vmax=1)
            a.contour(x, y, I / pk, levels=[0.1, 0.3, 0.7], colors="0.6" if lab == "I" else "0.35",
                      linewidths=1.0)
            marks(a, light=(lab == "I"))
            a.set_xlim(*xl); a.set_ylim(*yl); a.set_aspect("equal")
            a.tick_params(labelsize=6)
            t = f"{float(f):.2f} MHz, Stokes {lab}"
            if lab == "V":
                t += f"  (V/I at the I peak {V[k] / I[k]:+.2f})"
            a.set_title(t, fontsize=8)
            plt.colorbar(im, ax=a, shrink=0.75).ax.tick_params(labelsize=6)
    h = fits.open(REPO_ROOT / "data" / "quiet2014" / "deepdive" / cfg["aia"])[-1]
    img = h.data.astype(float); hd = h.header
    ny, nx = img.shape
    xa = (np.arange(nx) - (hd["CRPIX1"] - 1)) * hd["CDELT1"] + hd["CRVAL1"]
    ya = (np.arange(ny) - (hd["CRPIX2"] - 1)) * hd["CDELT2"] + hd["CRVAL2"]
    a = axs[0, 4]
    sq = np.sqrt(np.clip(img / hd.get("EXPTIME", 1), 0, None))
    a.imshow(sq, origin="lower", extent=[xa[0], xa[-1], ya[0], ya[-1]], cmap="sdoaia193",
             vmin=0, vmax=np.nanpercentile(sq, 99.7))
    marks(a, light=True)
    a.set_xlim(*xl); a.set_ylim(*yl); a.set_aspect("equal"); a.tick_params(labelsize=6)
    a.set_title(f"AIA 193 Å, {hd.get('DATE-OBS', '')[:16]} UT", fontsize=8)
    leg = axs[1, 4]
    leg.axis("off")
    hs, ls = axs[1, 0].get_legend_handles_labels()
    leg.legend(hs, ls, loc="center", fontsize=9, frameon=False, title="NOAA regions")
    fig.suptitle(f"{cfg['title']}, P-AIRCARS pipeline run: mean of the 10 s frames. Colours: fraction of the "
                 "Stokes I peak. Grey contours: I at 10, 30 and 70 %. Dashed circle: optical limb. Axes in arcsec.",
                 fontsize=10)
    fig.savefig(OUT / f"{day}_maps.svg"); fig.savefig(OUT / f"{day}_maps.png", dpi=90)
    print("wrote", OUT / f"{day}_maps.svg")


if __name__ == "__main__":
    main(sys.argv[1])
