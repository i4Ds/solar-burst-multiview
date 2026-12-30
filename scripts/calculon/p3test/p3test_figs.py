"""Figures for the Phase III test walkthrough (docs/p3test-walkthrough.md).

Reads the small products of p3test.sbatch, copied to LOCAL/<obsid>_ch<ch>/
(info.json, antennas.json, vis.npz, tables.npz, img/*.fits, pc/*.fits) and writes
figures/quiet2015/p3test/s*.png.
"""
import glob
import json
import os
import sys
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.coordinates import SkyCoord
from astropy.io import fits
import astropy.units as u
from scipy.special import j1

LOCAL = sys.argv[1]
OUT = sys.argv[2]
DAYS = [("1416196816", "21 Nov 2024 (normal disk in P-AIRCARS)"),
        ("1443844816", "7 Oct 2025 (flux in one spot in P-AIRCARS)")]
CHS = ["69", "120", "177", "210"]
MADE = f"made {datetime.now():%Y-%m-%d %H:%M}"
K_B = 1.380649e-23


def d(obs, ch):
    return f"{LOCAL}/{obs}_ch{ch}"


def info(obs, ch):
    return json.load(open(d(obs, ch) + "/info.json"))


def disk_flux_jy(mhz, t_mk=1.0, diam_arcmin=40.0):
    lam = 299.792458 / mhz
    om = np.pi * (np.radians(diam_arcmin / 60) / 2) ** 2
    return 2 * K_B * t_mk * 1e6 * om / lam ** 2 / 1e-26


def tb_mk(img, hdr, mhz):
    bmaj, bmin = hdr["BMAJ"] * 3600, hdr["BMIN"] * 3600
    return 1.222e3 * img * 1e3 / ((mhz / 1e3) ** 2 * bmaj * bmin) / 1e6   # Jy/beam -> MK


def load_img(path, sun):
    h = fits.open(path)[0]
    img = np.squeeze(h.data).astype(float)
    if img.ndim == 3:
        img = img[0]          # Stokes I of an IQUV cube
    hd = h.header
    from astropy.wcs import WCS
    cdelt = abs(hd["CDELT1"]) * 3600
    n = img.shape[0]
    w = WCS(hd).celestial
    ra, dec = w.wcs_pix2world([[(n - 1) / 2, (n - 1) / 2]], 0)[0]
    c = SkyCoord(ra * u.deg, dec * u.deg)          # image centre
    dra, ddec = sun.spherical_offsets_to(c)
    cx, cy = dra.to(u.arcsec).value, ddec.to(u.arcsec).value    # east offset; plotted with east to the left
    half = n * cdelt / 2
    # RA increases to the left: flip so east is left as on the sky.
    ext = [cx + half, cx - half, cy - half, cy + half]
    return img, hd, ext, cdelt


def measures(img, hd, ext, cdelt, mhz):
    """Total flux within 2 R_sun of the Sun centre, and the fraction of it within 3 arcmin of the peak."""
    n = img.shape[0]
    xs = np.linspace(ext[0], ext[1], n)
    ys = np.linspace(ext[2], ext[3], n)
    X, Y = np.meshgrid(xs, ys)
    r = np.hypot(X, Y)
    beam_pix = np.pi * hd["BMAJ"] * hd["BMIN"] * 3600 ** 2 / (4 * np.log(2)) / cdelt ** 2
    m = (r < 2 * 960) & np.isfinite(img)
    tot = np.nansum(np.where(m, img, 0)) / beam_pix
    iy, ix = np.unravel_index(np.nanargmax(np.where(m, img, -np.inf)), img.shape)
    near = np.hypot(X - X[iy, ix], Y - Y[iy, ix]) < 180
    comp = np.nansum(np.where(m & near, img, 0)) / beam_pix / tot if tot > 0 else np.nan
    return tot, comp, (X[iy, ix], Y[iy, ix])


def fig_antennas():
    fig, ax = plt.subplots(1, 2, figsize=(13, 6))
    for a, (obs, lab) in zip(ax, DAYS):
        an = json.load(open(d(obs, "120") + "/antennas.json"))
        sun, cal = an["sun"], an["cal"]
        j = [cal.index(n) if n in cal else -1 for n in sun]
        a.plot(range(len(sun)), j, "o", ms=3, label="calibrator row of the same tile")
        a.plot(range(len(sun)), range(len(sun)), "k:", label="row P-AIRCARS applies (same number)")
        a.set_xlabel("antenna number in the Sun data")
        a.set_ylabel("antenna number in the calibrator table")
        same = sum(1 for i, n in enumerate(sun) if i < len(cal) and cal[i] == n)
        a.set_title(f"{lab}\nSun {len(sun)} tiles, calibrator {len(cal)}; same tile at same number: {same}")
        a.legend(fontsize=8)
    fig.suptitle(f"Step 2. Which calibrator solution does each Sun tile get? ({MADE})")
    fig.tight_layout()
    fig.savefig(f"{OUT}/s2_antennas.png", dpi=110)


def fig_gains():
    fig, ax = plt.subplots(1, 2, figsize=(14, 5.5))
    for a, (obs, lab) in zip(ax, DAYS):
        t = np.load(d(obs, "120") + "/tables.npz")
        an = json.load(open(d(obs, "120") + "/antennas.json"))
        k = [x for x in t.files if x.endswith("_bcal_att10_0_par") or (x.endswith("_bcal_par") and "calibrator" in x)][0]
        par = t[k]                        # (pol, chan, row)
        ant = t[k.replace("_par", "_ant")]
        g = np.nanmean(np.abs(par[0]), axis=0)   # XX amplitude, mean over channels, per row
        gain = dict(zip(ant, g))
        sun, cal = an["sun"], an["cal"]
        by_num = [gain.get(i, np.nan) for i in range(len(sun))]
        by_name = [gain.get(cal.index(n), np.nan) if n in cal else np.nan for n in sun]
        a.plot(by_name, by_num, "o", ms=4)
        lim = [0, np.nanmax(by_name + by_num) * 1.05]
        a.plot(lim, lim, "k:")
        a.set_xlabel("XX bandpass amplitude of the right tile (by name)")
        a.set_ylabel("XX bandpass amplitude applied (by number)")
        a.set_title(lab)
    fig.suptitle(f"Step 3. Calibrator gain applied to each Sun tile, 153.5 MHz; on the dotted line it is the right one ({MADE})")
    fig.tight_layout()
    fig.savefig(f"{OUT}/s3_gains.png", dpi=110)


def fig_vis():
    fig, ax = plt.subplots(2, 4, figsize=(20, 9), sharex=True)
    for r, (obs, lab) in enumerate(DAYS):
        for c, ch in enumerate(CHS):
            a = ax[r, c]
            v = np.load(d(obs, ch) + "/vis.npz")
            inf = info(obs, ch)
            for k, col, lb in [("cal", "tab:orange", "calibrator tables as P-AIRCARS applies them"),
                               ("byname", "tab:green", "calibrator tables matched by tile name"),
                               ("self", "tab:purple", "plus P-AIRCARS self-cal tables")]:
                if k + "_q" in v.files:
                    a.plot(v[k + "_q"], v[k + "_amp"], ".", ms=1.5, color=col, alpha=.5, label=lb)
            q = np.logspace(0, 3.5, 300)
            z = np.pi * np.radians(40 / 60) * q
            S = disk_flux_jy(inf["mhz"])
            a.plot(q, S * np.abs(2 * j1(z) / z), "k-", lw=1.5, label=f"1 MK disk, 40′ ({S:.0f} Jy)")
            a.set_xscale("log"); a.set_yscale("log")
            a.set_xlim(2, 3000)
            a.set_ylim(S * 1e-3, S * 30)
            a.set_title(f"{lab.split(' (')[0]}, {inf['mhz']:.2f} MHz", fontsize=10)
            if c == 0:
                a.set_ylabel("Stokes I amplitude (Jy), 10 s mean")
            if r == 1:
                a.set_xlabel("baseline length (wavelengths)")
            if r == 0 and c == 0:
                a.legend(fontsize=7, markerscale=6)
    fig.suptitle(f"Step 4. Visibility amplitude against baseline length, compared with a 1 MK quiet disk ({MADE})")
    fig.tight_layout()
    fig.savefig(f"{OUT}/s4_vis.png", dpi=110)


COLS = [("img/raw_dirty-dirty.fits", "raw data, no calibration (dirty)"),
        ("img/cal-image.fits", "calibrator tables, as P-AIRCARS applies them"),
        ("img/byname-image.fits", "calibrator tables matched by tile name"),
        ("img/byname_short-image.fits", "same, baselines < 300 λ only"),
        ("img/self-image.fits", "plus P-AIRCARS self-cal tables"),
        ("pc/pbcor.fits", "P-AIRCARS final map")]


def fig_images(obs, lab, tag):
    fig, ax = plt.subplots(len(CHS), len(COLS), figsize=(3.3 * len(COLS), 3.2 * len(CHS)))
    rows = []
    for r, ch in enumerate(CHS):
        inf = info(obs, ch)
        sun = SkyCoord(inf["sun"].split()[0], inf["sun"].split()[1])
        for c, (f, title) in enumerate(COLS):
            a = ax[r, c]
            p = d(obs, ch) + "/" + f
            if not os.path.exists(p):
                a.text(.5, .5, "missing", ha="center", transform=a.transAxes); a.set_axis_off(); continue
            img, hd, ext, cdelt = load_img(p, sun)
            if "BMAJ" in hd and c > 0:
                tb = tb_mk(img, hd, inf["mhz"])
                tot, comp, pk = measures(img, hd, ext, cdelt, inf["mhz"])
                rows.append((ch, inf["mhz"], title, np.nanmax(tb), tot, disk_flux_jy(inf["mhz"]), comp))
                im = a.imshow(tb, origin="lower", extent=ext, cmap="jet", vmin=0, vmax=np.nanpercentile(tb, 99.9))
                a.text(0.03, 0.95, f"peak {np.nanmax(tb):.1f} MK\nflux {tot:.0f} Jy\nin 3′: {comp:.0%}",
                       transform=a.transAxes, va="top", fontsize=7, color="w",
                       bbox=dict(fc="0.3", alpha=.6, lw=0))
            else:
                im = a.imshow(img, origin="lower", extent=ext, cmap="jet")
                a.text(0.03, 0.95, "Jy/beam, uncalibrated", transform=a.transAxes, va="top", fontsize=7, color="w")
            for rr in (960, 1920):
                a.add_patch(plt.Circle((0, 0), rr, fill=False, color="w", lw=.7))
            a.set_xlim(2500, -2500); a.set_ylim(-2500, 2500)
            a.tick_params(labelsize=6)
            if r == 0:
                a.set_title(title, fontsize=9)
            if c == 0:
                a.set_ylabel(f"{inf['mhz']:.2f} MHz\nΔDec (″)", fontsize=8)
    fig.suptitle(f"{lab}: one 10 s frame ({info(obs, CHS[0])['t0'][:19]} UT), Stokes I, Briggs 0; "
                 f"axes: RA/Dec offset from the Sun centre (arcsec), circles 1 and 2 R☉; {MADE}", fontsize=10)
    fig.tight_layout()
    fig.savefig(f"{OUT}/s5_images_{tag}.png", dpi=100)
    return rows


def fig_tracked(allrows):
    fig, ax = plt.subplots(1, 2, figsize=(14, 5))
    for (obs, lab), rows, mk in zip(DAYS, allrows, ["o", "s"]):
        for title, col in [(COLS[1][1], "tab:orange"), (COLS[2][1], "tab:green"),
                           (COLS[4][1], "tab:purple"), (COLS[5][1], "k")]:
            rr = [x for x in rows if x[2] == title]
            if not rr:
                continue
            f = [x[1] for x in rr]
            ax[0].plot(f, [x[4] / x[5] for x in rr], mk + "-", color=col, label=f"{lab.split(' (')[0]}: {title}")
            ax[1].plot(f, [x[6] for x in rr], mk + "-", color=col)
    ax[0].set_yscale("log"); ax[0].axhline(1, color="0.5", ls=":")
    ax[0].set_ylabel("total flux / flux of a 1 MK, 40′ disk"); ax[0].set_xlabel("MHz")
    ax[1].set_ylabel("fraction of the flux within 3′ of the peak"); ax[1].set_xlabel("MHz")
    ax[1].set_ylim(0, 1)
    ax[0].legend(fontsize=7)
    fig.suptitle(f"Step 6. The two tracked numbers for every image (circles 21 Nov 2024, squares 7 Oct 2025) ({MADE})")
    fig.tight_layout()
    fig.savefig(f"{OUT}/s6_tracked.png", dpi=110)
    json.dump([dict(obs=o, rows=r) for (o, _), r in zip(DAYS, allrows)], open(f"{OUT}/tracked.json", "w"), indent=1,
              default=float)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fig_antennas()
    fig_gains()
    fig_vis()
    allrows = [fig_images(o, l, o) for o, l in DAYS]
    fig_tracked(allrows)
    for o, r in zip(DAYS, allrows):
        for x in r:
            print(o[0], *[f"{y:.3g}" if isinstance(y, float) else y for y in x])
