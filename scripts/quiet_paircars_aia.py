#!/usr/bin/env python3
"""P-AIRCARS quiet-Sun maps with AIA 193 Å, one figure per scan.

Top row: P-AIRCARS Stokes I, primary-beam corrected, Rayleigh–Jeans T_B
with the restoring beam of each image, one colour scale for the four bands.
Bottom row: AIA 193 Å (Fe XII) nearest the scan midpoint, with that band's
P-AIRCARS contours at 50 % and 80 % of its peak. Both rows solar north up.

    python scripts/quiet_paircars_aia.py 1132976944

Cubes: data/quiet2015/<obsid>_ch<pair>_quiet.npz (from the pbcor HPC FITS
on calculon). AIA: data/quiet2015/aia/aia193_<YYYYmmddTHHMMSS>.fits, fetched
with sunpy Fido when missing.
"""

from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import astropy.units as u
import matplotlib.pyplot as plt
import numpy as np
import sunpy.visualization.colormaps  # noqa: F401  registers sdoaia193
from astropy.time import Time
from matplotlib.patches import Circle, Ellipse

from solarburst.config import REPO_ROOT
from solarburst.maps import aia_hpc_cutout, beam_solid_angle_sr

DATA = REPO_ROOT / "data" / "quiet2015"
AIA_DIR = Path(os.environ.get("QS_AIA_DIR") or DATA / "aia")   # the pipeline sets its own cache on calculon
OUTDIR = REPO_ROOT / "figures" / "quiet2015"
RSUN = 958.0
FOV = 2500.0
AIA_FOV = 1400.0
CUT_FRAC = 0.12
LEVELS = (0.3, 0.5, 0.7, 0.9)                       # contours on AIA, of each band's peak
LEVEL_COLOURS = ("#4fc3f7", "white", "#ffd54f", "#ff5252")
K_B, C = 1.380649e-23, 299792458.0
BANDS = (
    ("108", "84-85", 108.0),
    ("162", "125-126", 162.0),
    ("217", "169-170", 217.0),
    ("240", "187-188", 240.0),
)
EVENTS = {
    "1132976944": {
        "tag": "dec1",
        "title": "1 December 2015, 03:48–03:53 UT",
        "aia_time": "2015-12-01T03:51:15",
        "cal": "Cen A 1132966928",
    },
    "1133236216": {
        "tag": "dec4",
        "title": "4 December 2015, 03:49–03:54 UT",
        "aia_time": "2015-12-04T03:52:27",
        "cal": "Cen A 1133236576",
    },
    # Quiet-Sun pipeline gate days (cubes from the pipeline's P-AIRCARS runs, 20 Dec 2026)
    "1089174016": {
        "tag": "jul12_2014_qs",
        "title": "12 July 2014, 04:20–04:24 UT",
        "aia_time": "2014-07-12T04:22:00",
        "cal": "Vir A 1089193288",
    },
    "1111376776": {
        "tag": "mar26_2015_qs",
        "title": "26 March 2015, 03:46–03:51 UT",
        "aia_time": "2015-03-26T03:48:28",
        "cal": "3C444 1111367952",
    },
    "1133581016": {
        "tag": "dec8_2015_qs",
        "title": "8 December 2015, 03:37–03:41 UT",
        "aia_time": "2015-12-08T03:39:07",
        "cal": "Cen A 1133571896",
    },
    "1093148224": {
        "tag": "aug27_2014_qs",
        "title": "27 August 2014, 04:17–04:22 UT",
        "aia_time": "2014-08-27T04:19:16",
        "cal": "Cen A 1093159024",
    },
    "1094959208": {
        "tag": "sep17_2014_qs",
        "title": "17 September 2014, 03:20–03:24 UT",
        "aia_time": "2014-09-17T03:22:14",
        "cal": "Hyd A 1094949488",
    },
    "1097380880": {
        "tag": "oct15_2014_qs",
        "title": "15 October 2014, 04:01–04:05 UT",
        "aia_time": "2014-10-15T04:03:26",
        "cal": "Her A 1097391680",
    },
}
# Full-Stokes scan means (scripts/calculon/deepdive/iquv_mean.py): <obsid>/d<obsid>_<MHz>_iquv.npz
IQUV = REPO_ROOT / "data" / "quiet2015" / "iquv"


def _aia193_synoptic(t: Time, dest: Path) -> Path | None:
    """JSOC AIA synoptic 193 Å (1024 x 1024, one image every 2 min), plain https: reachable from
    calculon's compute nodes, unlike the export server behind Fido (sdo7.nascom.nasa.gov timed out
    on 21 Dec 2026). Enough resolution for contour overlays."""
    import urllib.request
    from datetime import timedelta
    d = t.datetime.replace(second=0, microsecond=0)
    d -= timedelta(minutes=d.minute % 2)                 # synoptic images are on even minutes
    for dm in (0, 2, -2, 4, -4):
        u_ = d + timedelta(minutes=dm)
        url = (f"https://jsoc1.stanford.edu/data/aia/synoptic/{u_:%Y/%m/%d}/H{u_:%H}00/"
               f"AIA{u_:%Y%m%d_%H%M}_0193.fits")
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(dest, "wb") as fh:
                shutil.copyfileobj(r, fh)
            if dest.stat().st_size > 500_000:
                return dest
        except Exception:  # noqa: BLE001
            continue
    dest.unlink(missing_ok=True)
    return None


def ensure_aia193(iso: str) -> Path:
    AIA_DIR.mkdir(parents=True, exist_ok=True)
    dest = AIA_DIR / f"aia193_{Time(iso).strftime('%Y%m%dT%H%M%S')}.fits"
    if dest.is_file() and dest.stat().st_size > 500_000:
        return dest
    # an image already fetched within 2 min of this time (the VSO search fails now and then)
    t = Time(iso)
    for f in sorted(AIA_DIR.glob(f"aia193_{t.strftime('%Y%m%d')}T*.fits")):
        if f.stat().st_size > 500_000 and abs((Time.strptime(f.stem[7:22], "%Y%m%dT%H%M%S") - t).to_value("s")) < 120:
            return f
    syn = _aia193_synoptic(t, dest)
    if syn:
        return syn
    from sunpy.net import Fido, attrs as a

    res = Fido.search(a.Time((t - 40 * u.s).isot, (t + 40 * u.s).isot),
                      a.Instrument.aia, a.Wavelength(193 * u.angstrom))
    if res.file_num == 0:
        raise FileNotFoundError(f"no AIA 193 Å near {iso}")
    starts = Time(res[0]["Start Time"])
    idx = int(np.argmin(np.abs((starts - t).to_value("s"))))
    got = Fido.fetch(res[0, idx], path=str(AIA_DIR / "{file}"))
    if not got:
        raise FileNotFoundError(f"AIA 193 Å download failed for {iso}")
    shutil.copy2(got[0], dest)
    return dest


def load_paircars(path: Path, target_mhz: float) -> dict:
    z = np.load(path)
    freqs = np.asarray(z["freqs"], dtype=np.float64)
    chan = int(np.argmin(np.abs(freqs - target_mhz)))
    img = np.nanmean(np.asarray(z["data"], dtype=np.float64)[:, chan], axis=0)
    nu = float(freqs[chan]) * 1e6
    bmaj, bmin = (float(x) for x in z["beams"][chan][:2])
    bpa = float(z["beams"][chan][2]) if len(z["beams"][chan]) > 2 else 0.0
    omega = beam_solid_angle_sr(bmaj / 3600.0, bmin / 3600.0)
    tb_mk = img * 1e-26 * C**2 / (2.0 * K_B * nu**2 * omega) / 1e6
    return {
        "tb": tb_mk,
        "jybeam": img,
        "extent": np.asarray(z["extent"], dtype=np.float64),
        "beam": (bmaj, bmin, bpa),
        "freq_mhz": nu / 1e6,
        "time": str(z["times"][0]),
        "dur_s": 10 * len(z["times"]) if len(z["times"]) > 1 else 280,   # 10 s frames, or one scan map
    }


def limbs(ax) -> None:
    for r in (1, 2):
        ax.add_patch(Circle((0, 0), r * RSUN, fill=False, color="brown", lw=1.1))


def plot(obsid: str) -> Path:
    ev = EVENTS[obsid]
    recs = [(lab, load_paircars(DATA / f"{obsid}_ch{pair}_quiet.npz", tgt))
            for lab, pair, tgt in BANDS]
    vmax = float(np.ceil(max(np.nanmax(r["tb"]) for _, r in recs) * 10.0) / 10.0)
    aia_path = ensure_aia193(ev["aia_time"])
    aia, aia_ext = aia_hpc_cutout(aia_path, fov_arcsec=AIA_FOV)
    pos = aia[np.isfinite(aia) & (aia > 0)]
    lo, hi = np.percentile(pos, [1, 99.7])

    fig, axes = plt.subplots(2, 4, figsize=(17.5, 9.4), constrained_layout=True)
    im = None
    for j, (lab, r) in enumerate(recs):
        ax = axes[0, j]
        tb = r["tb"]
        peak = float(np.nanmax(tb))
        im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower",
                       extent=r["extent"], cmap="jet", vmin=0.0, vmax=vmax,
                       interpolation="nearest", rasterized=True)
        ax.contour(tb, levels=[f * peak for f in LEVELS], extent=r["extent"],
                   origin="lower", colors="black", linewidths=0.7)
        limbs(ax)
        bmaj, bmin, bpa = r["beam"]
        ax.add_patch(Ellipse((-2000, -2000), bmin, bmaj, angle=-bpa,
                             fill=False, color="black", lw=1.0))
        ax.set_xlim(-FOV, FOV)
        ax.set_ylim(-FOV, FOV)
        ax.set_aspect("equal")
        ax.set_title(f"P-AIRCARS {r['freq_mhz']:.2f} MHz", fontsize=11)
        ax.text(0.03, 0.97, f"peak {peak:.2f} MK", transform=ax.transAxes, va="top",
                fontsize=9, color="white",
                bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.5, lw=0))

        ax = axes[1, j]
        ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=aia_ext,
                  cmap="sdoaia193", norm=matplotlib.colors.PowerNorm(0.35, lo, hi), rasterized=True)
        ax.contour(tb, levels=[f * peak for f in LEVELS], extent=r["extent"], origin="lower",
                   colors=list(LEVEL_COLOURS), linewidths=1.0)
        ax.add_patch(Circle((0, 0), RSUN, fill=False, color="white", lw=0.6, alpha=0.6))
        ax.set_xlim(-AIA_FOV, AIA_FOV)
        ax.set_ylim(-AIA_FOV, AIA_FOV)
        ax.set_aspect("equal")
        ax.set_title(f"AIA 193 Å + {lab} MHz contours", fontsize=11)
        ax.set_xlabel("Solar X (arcsec)", fontsize=9)
    axes[0, 0].set_ylabel("Solar Y (arcsec)", fontsize=9)
    axes[1, 0].set_ylabel("Solar Y (arcsec)", fontsize=9)
    cb = fig.colorbar(im, ax=axes[0, :], fraction=0.02, pad=0.01)
    cb.set_label("brightness temperature (MK)")
    t = recs[0][1]["time"]
    fig.suptitle(
        f"{ev['title']}. P-AIRCARS: {ev['cal']}, then intensity self-calibration; "
        f"mean of {recs[0][1]['dur_s']:.0f} s of Stokes I maps from {t[8:10]}:{t[10:12]}:{t[12:14]} UT, Briggs 0.\n"
        f"AIA 193 Å at {aia_path.stem[16:18]}:{aia_path.stem[18:20]}:{aia_path.stem[20:22]} UT. "
        "Contours on AIA at 30 (blue), 50 (white), 70 (yellow) and 90 % (red) of each band's peak.",
        fontsize=11,
    )
    out = OUTDIR / f"{ev['tag']}_paircars_aia.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=120)
    fig.savefig(out.with_suffix(".svg"), dpi=150)   # real text, rasterised images
    plt.close(fig)
    print(f"wrote {out}")
    for lab, r in recs:
        print(f"  {lab} MHz ({r['freq_mhz']:.2f}): peak {np.nanmax(r['tb']):.2f} MK, "
              f"{np.nanmax(r['jybeam']):.0f} Jy/beam, beam {r['beam'][0]:.0f}″×{r['beam'][1]:.0f}″")
    return out


def plot_quv(obsid: str) -> Path | None:
    """Second figure, same panels as the first: Stokes Q, U and V of the same four bands, mean over
    the scan, in MK (same conversion and beam as Stokes I), one symmetric colour scale for all
    panels in the standard colour table (jet; André, 28 Dec 2026), black contours of Stokes I at 30/50/70/90 % of its peak. Pixels below 12 % of the
    Stokes I peak are blank, as in the Stokes I row."""
    import re
    ev = EVENTS[obsid]
    rows = ("Q", "U", "V")
    recs = []
    for lab, pair, tgt in BANDS:
        z = np.load(DATA / f"{obsid}_ch{pair}_quiet.npz")
        freqs = np.asarray(z["freqs"], dtype=np.float64)
        chan = int(np.argmin(np.abs(freqs - tgt)))
        nu = float(freqs[chan])
        files = list((IQUV / obsid).glob(f"d{obsid}_*_iquv.npz"))
        if not files:
            return None
        f = min(files, key=lambda q: abs(float(re.search(r"_([\d.]+)_iquv", q.name).group(1)) - nu))
        m = np.load(f)
        bmaj, bmin = (float(x) for x in z["beams"][chan][:2])
        k = 1e-26 * C**2 / (2.0 * K_B * (nu * 1e6) ** 2 * beam_solid_angle_sr(bmaj / 3600, bmin / 3600)) / 1e6
        x, y = m["x"], m["y"]
        recs.append(dict(lab=lab, mhz=float(re.search(r"_([\d.]+)_iquv", f.name).group(1)),
                         ext=[x[0], x[-1], y[0], y[-1]], **{s_: m[s_] * k for s_ in ("I",) + rows},
                         nframes=int(m["nframes"])))
    vlim = 0.0
    for r in recs:
        keep = r["I"] > CUT_FRAC * np.nanmax(r["I"])
        for s_ in rows:
            vlim = max(vlim, float(np.nanmax(np.abs(np.where(keep, r[s_], 0)))))
    vlim = float(np.ceil(vlim * 20) / 20) or 0.05
    fig, axes = plt.subplots(3, 4, figsize=(17.5, 13.2), constrained_layout=True)
    im = None
    for j, r in enumerate(recs):
        pk = float(np.nanmax(r["I"]))
        keep = r["I"] > CUT_FRAC * pk
        for i, s_ in enumerate(rows):
            ax = axes[i, j]
            im = ax.imshow(np.where(keep, r[s_], np.nan), origin="lower", extent=r["ext"], cmap="jet",
                           vmin=-vlim, vmax=vlim, interpolation="nearest", rasterized=True)
            ax.contour(r["I"], levels=[f_ * pk for f_ in LEVELS], extent=r["ext"], origin="lower",
                       colors="black", linewidths=0.7)
            limbs(ax)
            ax.set_xlim(-FOV, FOV)
            ax.set_ylim(-FOV, FOV)
            ax.set_aspect("equal")
            ax.set_title(f"P-AIRCARS {r['mhz']:.2f} MHz, Stokes {s_}", fontsize=11)
            ext = np.where(keep, r[s_], 0)
            iy, ix = np.unravel_index(np.nanargmax(np.abs(ext)), ext.shape)
            ax.text(0.03, 0.97, f"strongest {ext[iy, ix]:+.2f} MK = {ext[iy, ix] / pk:+.2f} of the I peak",
                    transform=ax.transAxes, va="top", fontsize=9, color="black",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.7, lw=0))
            if i == 2:
                ax.set_xlabel("Solar X (arcsec)", fontsize=9)
        axes[1, 0].set_ylabel("Solar Y (arcsec)", fontsize=9)
    for i in range(3):
        axes[i, 0].set_ylabel("Solar Y (arcsec)", fontsize=9)
    cb = fig.colorbar(im, ax=axes, fraction=0.02, pad=0.01)
    cb.set_label("brightness temperature (MK)")
    fig.suptitle(
        f"{ev['title']}. P-AIRCARS full Stokes: {ev['cal']}, then intensity and polarisation "
        f"self-calibration; mean of the {recs[0]['nframes']} frames of 10 s, Briggs 0.\n"
        "Stokes Q, U and V of the bands of the Stokes I figure. Black contours: Stokes I at 30, 50, 70 "
        "and 90 % of its peak. Blank where Stokes I is below 12 % of its peak.",
        fontsize=11,
    )
    out = OUTDIR / f"{ev['tag']}_paircars_quv.png"
    fig.savefig(out, dpi=110)
    fig.savefig(out.with_suffix(".svg"), dpi=150)
    plt.close(fig)
    print(f"wrote {out}")
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("obsid", nargs="+", choices=sorted(EVENTS))
    p.add_argument("--quv", action="store_true", help="also the Stokes Q/U/V figure (needs the IQUV scan means)")
    a = p.parse_args(argv)
    for obsid in a.obsid:
        plot(obsid)
        if a.quv:
            plot_quv(obsid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
