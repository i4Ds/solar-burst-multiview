"""Half-sky dirty images of the 3C444 calibrator scan (1132988648, 1 Dec 2015 07:04 UT),
calibrated with the Cen A bandpass, at 108, 178, 217 and 240 MHz. Marks 3C444, the Sun, the
horizon and the grating-lobe direction predicted from the dipole delays (array factor only).

Input: data/quiet2015/dec1_3c444/allsky/3c444_ch<pair>-dirty.fits
(scripts/calculon/dec1_3c444/allsky.sbatch). Output: figures/quiet2015/dec1_3c444/dec1_3c444_allsky.{png,svg}
"""
from pathlib import Path

import astropy.units as u
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.coordinates import AltAz, EarthLocation, SkyCoord, get_sun
from astropy.io import fits
from astropy.time import Time
from astropy.wcs import WCS

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/quiet2015/dec1_3c444/allsky"
OUT = ROOT / "figures/quiet2015/dec1_3c444"
plt.rcParams["svg.fonttype"] = "none"
MWA = EarthLocation(lat=-26.703319 * u.deg, lon=116.67081 * u.deg, height=377 * u.m)
T = Time("2015-12-01T07:04:47", scale="utc")
FRAME = AltAz(obstime=T, location=MWA)
DELAYS = np.array([3, 8, 13, 18, 2, 7, 12, 17, 1, 6, 11, 16, 0, 5, 10, 15])
import sys
# pairs from the command line (e.g. 103-104 113-114 125-126), else the default four; centre frequency = (ch + 0.5) * 1.28 MHz
_ARGS = sys.argv[1:] or ["84-85", "139-140", "169-170", "187-188"]
PAIRS = [(pr, (int(pr.split("-")[0]) + 0.5) * 1.28) for pr in _ARGS]
STEM = "dec1_3c444_allsky" + ("" if not sys.argv[1:] else "_" + "_".join(_ARGS))


def tile_power(alt, az, f):
    """4x4 array factor (1.1 m, 435 ps delay steps) times ground-plane factor, unnormalised."""
    za = np.radians(90 - alt); a = np.radians(az)
    e, n, up = np.sin(za) * np.sin(a), np.sin(za) * np.cos(a), np.cos(za)
    i = np.arange(16); x = (i % 4 - 1.5) * 1.1; y = (1.5 - i // 4) * 1.1
    ph = 2 * np.pi * f * (DELAYS[:, None] * 435e-12 - (x[:, None] * e + y[:, None] * n) / 299792458.0)
    af = np.abs(np.exp(1j * ph).sum(0)) ** 2
    return af * (2 * np.sin(2 * np.pi * 0.3 * up * f / 299792458.0)) ** 2


def grating_lobe(f):
    """Brightest tile response more than 30 deg from the main lobe (alt, az), or None."""
    alt, az = np.meshgrid(np.arange(1, 90, 0.5), np.arange(0, 360, 0.5))
    p = tile_power(alt.ravel(), az.ravel(), f * 1e6)
    main = SkyCoord(az=78.69 * u.deg, alt=52.81 * u.deg, frame="altaz")
    sep = SkyCoord(az=az.ravel() * u.deg, alt=alt.ravel() * u.deg, frame="altaz").separation(main).deg
    p0 = tile_power(np.array([52.81]), np.array([78.69]), f * 1e6)[0]
    p = np.where(sep > 30, p, 0)
    k = int(np.argmax(p))
    return (alt.ravel()[k], az.ravel()[k], p[k] / p0) if p[k] / p0 > 0.05 else None


def main():
    _s = get_sun(T)  # geocentric direction; .icrs would be seen from the barycentre (near the Sun)
    sun = SkyCoord(_s.ra, _s.dec, frame="icrs")
    cal = SkyCoord("22h14m25.54s", "-17d01m40.3s")
    fig, axa = plt.subplots(3, len(PAIRS), figsize=(4.5 * len(PAIRS), 13), constrained_layout=True,
                            gridspec_kw={"height_ratios": [1.6, 1, 1]})
    for col, (pair, f) in enumerate(PAIRS):
        ax = axa[0, col]
        h = fits.open(SRC / f"3c444_ch{pair}-dirty.fits")[0]
        w = WCS(h.header).celestial
        img = h.data[0, 0]
        ny, nx = img.shape
        # horizon: alt of a coarse pixel grid
        yy, xx = np.mgrid[0:ny:32, 0:nx:32]
        sk = w.pixel_to_world(xx, yy)
        ok = np.isfinite(sk.ra.deg)
        alt = np.full(xx.shape, np.nan)
        alt[ok] = sk[ok].transform_to(FRAME).alt.deg
        # mask outside the projection (more than 90 deg from 3C444) and below the horizon
        jj, ii = np.mgrid[0:ny, 0:nx]
        l = (ii - (h.header["CRPIX1"] - 1)) * np.radians(h.header["CDELT1"])
        m = (jj - (h.header["CRPIX2"] - 1)) * np.radians(h.header["CDELT2"])
        img = np.where(l**2 + m**2 < 1, img, np.nan)
        from scipy.ndimage import zoom
        altf = zoom(np.nan_to_num(alt, nan=-90), (ny / alt.shape[0], nx / alt.shape[1]), order=1)[:ny, :nx]
        img = np.where(altf > 0, img, np.nan)
        v = np.nanpercentile(img, [1, 99.9])
        ax.imshow(img, origin="lower", cmap="inferno", vmin=v[0], vmax=v[1])
        ax.contour(xx, yy, alt, levels=[0], colors="w", linewidths=0.8, linestyles="--")
        for c, lab, clr in ((cal, "3C444", "c"), (sun, "Sun", "lime")):
            px, py = w.world_to_pixel(c)
            ax.plot(px, py, "o", mfc="none", mec=clr, ms=14, mew=1.5)
            ax.text(px + 40, py + 40, lab, color=clr, fontsize=10)
        gl = grating_lobe(f)
        if gl:
            g = SkyCoord(az=gl[1] * u.deg, alt=gl[0] * u.deg, frame=FRAME).icrs
            px, py = w.world_to_pixel(g)
            ax.plot(px, py, "x", color="deepskyblue", ms=12, mew=2)
            ax.text(px + 40, py - 90, f"grating lobe\n(est. {gl[2]:.0%} of main)", color="deepskyblue", fontsize=8)
        # brightest pixel and its value
        jy, jx = np.unravel_index(np.nanargmax(img), img.shape)
        pk = w.pixel_to_world(jx, jy)
        sp = w.world_to_pixel(sun); r = 15  # Sun box +-15 px (1.35 deg)
        box = img[int(sp[1]) - r:int(sp[1]) + r, int(sp[0]) - r:int(sp[0]) + r]
        cp = w.world_to_pixel(cal); cb = img[int(cp[1]) - r:int(cp[1]) + r, int(cp[0]) - r:int(cp[0]) + r]
        print(f"{f:.0f} MHz: brightest pixel {np.nanmax(img):.3g} at {pk.separation(sun).deg:.1f} deg from the Sun; "
              f"max near Sun {np.nanmax(box):.3g}, near 3C444 {np.nanmax(cb):.3g}, sky rms {np.nanstd(img):.3g}")
        ax.set_title(f"{f:.0f} MHz: near Sun {np.nanmax(box):.0f}, near 3C444 {np.nanmax(cb):.0f} (rms {np.nanstd(img):.0f})", fontsize=10)
        ax.set_xticks([]); ax.set_yticks([])
        # close-ups (+-8 deg) of the Sun and of 3C444 on one colour scale per frequency
        vmax = max(np.nanmax(box), np.nanmax(cb)); R = 90
        for row, (c, lab) in ((1, (sun, "Sun")), (2, (cal, "3C444"))):
            q = w.world_to_pixel(c); x0, y0 = int(q[0]), int(q[1])
            a = axa[row, col]
            a.imshow(img[y0 - R:y0 + R, x0 - R:x0 + R], origin="lower", cmap="inferno", vmin=-0.1 * vmax, vmax=vmax,
                     extent=[-R * 0.09, R * 0.09, -R * 0.09, R * 0.09])
            a.set_title(f"{lab}, {f:.0f} MHz: max {np.nanmax(img[y0 - 15:y0 + 15, x0 - 15:x0 + 15]):.0f}", fontsize=10)
            a.set_xlabel("degrees (image grid)", fontsize=8); a.tick_params(labelsize=7)
    fig.suptitle("3C444 scan, 1 Dec 2015 07:04 UT, calibrated with the Cen A bandpass: dirty image of half the sky "
                 "(dashed: horizon).\nRows 2-3: close-ups of the Sun and of 3C444, same colour scale per column",
                 fontsize=12)
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"{STEM}.{ext}", dpi=110)
    print("wrote", OUT / f"{STEM}.png")


if __name__ == "__main__":
    main()
