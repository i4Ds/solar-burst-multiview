#!/usr/bin/env python3
"""Pipeline comparison for every quiet-Sun scan except Figure 4.

Rows: 108 / 162 / 217 / 240 MHz.
Columns: CASA SuperUniform, P-AIRCARS, AIA 193 Å (Fe XII; Sharma & Oberoi
2020 Figure 4 used this channel. AIA has no 192 Å band).

    python scripts/quiet_casa_vs_paircars.py
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("SUNPY_CONFIGDIR", tempfile.mkdtemp(prefix="sunpy-"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.time import Time
from matplotlib.patches import Circle, Ellipse
from scipy.ndimage import rotate
from sunpy.coordinates import sun

DATA = ROOT / "data" / "quiet2015"
AIA_DIR = DATA / "aia"
OUTDIR = ROOT / "figures" / "quiet2015"
sys.path.insert(0, str(ROOT / "src"))
RSUN = 958.0
FOV = 2500.0
AIA_FOV = 1400.0  # AIA 4096² at 0.6″/pix reaches ±1229″; paper Figure 4 uses 1400″.
CUT_MK = 0.2
CONTOURS = (0.70, 0.75, 0.80, 0.85, 0.90, 0.95)
K_B, C = 1.380649e-23, 299792458.0
BANDS = (
    ("108", "84-85", 108.0),
    ("162", "125-126", 162.0),
    ("217", "169-170", 217.0),
    ("240", "187-188", 240.0),
)
# Peaks above this (MK) are Mohan-thinned burst frames, not the quiet disk.
# They still plot (and saturate) but they do not set the colour scale.
DISK_VMAX_CAP = 10.0

EVENTS = (
    {
        "name": "nov18",
        "out": "nov18_casa_vs_paircars.png",
        "title": "18 November 2014, 04:00–04:05 UT",
        "obs_time": "2014-11-18T04:02:36",
        "casa_dir": DATA / "nov18",
        "casa_n": 30,
        "casa_dt": "10 s",
        "pc_obsid": "1100318424",
        "casa_kind": "casa",
    },
    {
        "name": "dec18",
        "out": "dec18_casa_vs_paircars.png",
        "title": "18 December 2014, 04:21–04:26 UT",
        "obs_time": "2014-12-18T04:23:48",
        "casa_dir": DATA / "dec18",
        "casa_n": 30,
        "casa_dt": "10 s",
        "pc_obsid": "1102911696",
        "casa_kind": "casa",
    },
    {
        "name": "dec1",
        "out": "dec1_casa_vs_paircars.png",
        "title": "1 December 2015, 03:48–03:53 UT",
        "obs_time": "2015-12-01T03:51:15",
        "casa_dir": DATA / "dec1",
        "casa_n": 579,
        "pc_obsid": "1132976944",
        "casa_kind": "casa",
    },
    {
        "name": "dec8",
        "out": "dec8_casa_vs_paircars.png",
        "title": "8 December 2015, 03:36–03:41 UT",
        "obs_time": "2015-12-08T03:39:07",
        "casa_dir": DATA / "dec8",
        "casa_n": 583,
        "pc_obsid": "1133581016",
        "casa_kind": "casa",
    },
    {
        "name": "dec4",
        "out": "dec4_casa_vs_paircars.png",
        "title": "4 December 2015, 03:50–03:55 UT",
        "obs_time": "2015-12-04T03:52:27",
        "casa_dir": DATA / "dec4",
        "casa_n": 579,
        "pc_obsid": "1133236216",
        "casa_kind": "casa",
    },
    {
        "name": "march26",
        "out": "march26_casa_vs_paircars.png",
        "title": "26 March 2015, 03:46–03:50 UT",
        "obs_time": "2015-03-26T03:48:28",
        "casa_dir": DATA / "march26" / "mean_tb",
        "casa_n": 586,
        "pc_obsid": "1111376776",
        "casa_kind": "casa",
    },
    {
        "name": "dec3noon",
        "out": "dec3noon_casa_vs_paircars.png",
        "title": "3 December 2015, 03:49–03:54 UT",
        "obs_time": "2015-12-03T03:52:03",
        "casa_dir": DATA / "dec3_noon",
        "casa_n": 570,
        "pc_obsid": "1133149792",
        "casa_kind": "published",
    },
)


def p_angle_deg(iso: str) -> float:
    return float(sun.P(Time(iso)).to_value("deg"))


def ensure_aia193(iso: str) -> Path:
    """Level-1 AIA 193 Å near ``iso``, cached under data/quiet2015/aia/."""
    AIA_DIR.mkdir(parents=True, exist_ok=True)
    stamp = Time(iso).strftime("%Y%m%dT%H%M%S")
    dest = AIA_DIR / f"aia193_{stamp}.fits"
    if dest.is_file() and dest.stat().st_size > 1_000_000:
        return dest
    import astropy.units as u
    from sunpy.net import Fido, attrs as a

    t = Time(iso)
    search = Fido.search(
        a.Time((t - 40 * u.s).isot, (t + 40 * u.s).isot),
        a.Instrument.aia,
        a.Wavelength(193 * u.angstrom),
    )
    if search.file_num == 0:
        raise FileNotFoundError(f"no AIA 193 Å near {iso}")
    table = search[0]
    starts = Time(table["Start Time"])
    idx = int(np.argmin(np.abs((starts - t).to_value("s"))))
    fetched = None
    for attempt in range(4):
        fetched = Fido.fetch(search[0, idx], path=str(AIA_DIR / "{file}"))
        if len(fetched) > 0:
            break
        print(f"AIA 193 fetch retry {attempt + 1} for {iso}", flush=True)
    if not fetched:
        raise FileNotFoundError(f"AIA 193 Å download failed for {iso}")
    src = Path(fetched[0])
    if src.resolve() != dest.resolve():
        shutil.copy2(src, dest)
    return dest


def load_aia193(iso: str) -> dict:
    from solarburst.maps import aia_hpc_cutout

    path = ensure_aia193(iso)
    data, extent = aia_hpc_cutout(path, fov_arcsec=AIA_FOV)
    return {"data": data, "extent": extent, "path": path}


def rotate_map(tb: np.ndarray, angle_deg: float) -> np.ndarray:
    if not angle_deg:
        return np.asarray(tb, dtype=np.float64)
    return rotate(
        np.nan_to_num(np.asarray(tb, dtype=np.float64), nan=0.0),
        angle_deg,
        reshape=False,
        order=1,
        cval=0.0,
    )


def load_casa(path: Path, rotate_deg: float) -> dict:
    z = np.load(path)
    key = "tb" if "tb" in z.files else None
    if key is None:
        raise KeyError(path)
    bmaj = float(z["bmaj_deg"] if "bmaj_deg" in z.files else z["108_bmaj_deg"])
    bmin = float(z["bmin_deg"] if "bmin_deg" in z.files else z["108_bmin_deg"])
    bpa = float(z["bpa_deg"] if "bpa_deg" in z.files else 0.0)
    return {
        "tb": rotate_map(z["tb"] / 1e6, rotate_deg),
        "extent": z["extent"],
        "beam_arcsec": (bmaj * 3600.0, bmin * 3600.0, bpa),
        "rotate_deg": rotate_deg,
    }


def load_paircars(path: Path, target_mhz: float) -> dict:
    d = np.load(path)
    freqs = np.asarray(d["freqs"], dtype=np.float64)
    chan = int(np.argmin(np.abs(freqs - target_mhz)))
    img = np.nanmean(d["data"][:, chan], axis=0)
    nu = float(freqs[chan]) * 1e6
    bmaj, bmin = (float(x) for x in d["beams"][chan][:2])
    bpa = float(d["beams"][chan][2]) if len(d["beams"][chan]) > 2 else 0.0
    omega = np.pi * np.radians(bmaj / 3600.0) * np.radians(bmin / 3600.0) / (4.0 * np.log(2.0))
    tb_mk = img * 1e-26 * C**2 / (2.0 * K_B * nu**2 * omega) / 1e6
    return {
        "tb": tb_mk,
        "extent": d["extent"],
        "beam_arcsec": (bmaj, bmin, bpa),
        "rotate_deg": 0.0,
        "freq_mhz": nu / 1e6,
    }


def show(ax, rec: dict, vmax: float, overlay: dict | None, *,
         ylabel: bool, xlabel: bool, coltitle: str | None):
    tb = rec["tb"]
    peak = float(np.nanmax(tb))
    shown = np.where(tb > CUT_MK, tb, np.nan)
    im = ax.imshow(
        shown,
        origin="lower",
        extent=rec["extent"],
        cmap="jet",
        vmin=0.0,
        vmax=vmax,
        interpolation="nearest",
    )
    if peak > 0:
        ax.contour(
            tb,
            levels=[f * peak for f in CONTOURS],
            extent=rec["extent"],
            origin="lower",
            colors="black",
            linewidths=0.6,
        )
    if overlay is not None:
        opk = float(np.nanmax(overlay["tb"]))
        if opk > 0:
            ax.contour(
                overlay["tb"],
                levels=[0.50 * opk, 0.80 * opk],
                extent=overlay["extent"],
                origin="lower",
                colors="white",
                linewidths=0.9,
                linestyles=("dashed", "solid"),
            )
    for r in (1, 2):
        ax.add_patch(Circle((0, 0), r * RSUN, fill=False, color="brown", lw=1.3))
    bmaj, bmin, bpa = rec["beam_arcsec"]
    ax.add_patch(
        Ellipse(
            (-2000, -2000),
            bmin,
            bmaj,
            angle=-bpa + rec.get("rotate_deg", 0.0),
            fill=False,
            color="black",
            lw=1.0,
        )
    )
    ax.set_xlim(-FOV, FOV)
    ax.set_ylim(-FOV, FOV)
    ax.set_aspect("equal")
    if xlabel:
        ax.set_xlabel("Solar X (arcsec)")
    else:
        ax.set_xticklabels([])
    if ylabel:
        ax.set_ylabel("Solar Y (arcsec)")
    else:
        ax.set_yticklabels([])
    if coltitle:
        ax.set_title(coltitle, fontsize=11)
    ax.text(
        0.03,
        0.97,
        f"{peak:.2f} MK",
        transform=ax.transAxes,
        va="top",
        fontsize=8,
        color="white",
        bbox=dict(boxstyle="round,pad=0.12", fc="black", alpha=0.45, lw=0),
    )
    return im


def show_aia(ax, aia: dict, overlay: dict, *, xlabel: bool, coltitle: str | None):
    try:
        import sunpy.visualization.colormaps  # noqa: F401
        cmap = "sdoaia193"
    except Exception:
        cmap = "Oranges"
    ax.imshow(
        aia["data"],
        origin="lower",
        extent=aia["extent"],
        cmap=cmap,
        vmin=50,
        vmax=4000,
        interpolation="nearest",
    )
    opk = float(np.nanmax(overlay["tb"]))
    if opk > 0:
        ax.contour(
            overlay["tb"],
            levels=[0.50 * opk, 0.80 * opk],
            extent=overlay["extent"],
            origin="lower",
            colors="white",
            linewidths=0.9,
            linestyles=("dashed", "solid"),
        )
    ax.add_patch(Circle((0, 0), RSUN, fill=False, color="brown", lw=1.3))
    ax.set_xlim(-AIA_FOV, AIA_FOV)
    ax.set_ylim(-AIA_FOV, AIA_FOV)
    ax.set_aspect("equal")
    if xlabel:
        ax.set_xlabel("Solar X (arcsec)")
    else:
        ax.set_xticklabels([])
    ax.set_yticklabels([])
    ax.tick_params(labelsize=8)
    if coltitle:
        ax.set_title(coltitle, fontsize=11)


def casa_missing(ev: dict) -> list[str]:
    return [
        f"casa {lab}"
        for lab, _pair, _tgt in BANDS
        if not (ev["casa_dir"] / f"{lab}MHz_tb.npz").is_file()
    ]


def paircars_missing(ev: dict) -> list[str]:
    return [
        f"paircars {pair}"
        for _lab, pair, _tgt in BANDS
        if not (DATA / f"{ev['pc_obsid']}_ch{pair}_quiet.npz").is_file()
    ]


def event_ready(ev: dict) -> list[str]:
    return casa_missing(ev) + paircars_missing(ev)


def _casa_vmax(rows: list) -> float:
    disk_peaks = []
    for lab, casa, *rest in rows:
        del rest
        if lab in ("108", "162"):
            casa_pk = float(np.nanmax(casa["tb"]))
            if casa_pk <= DISK_VMAX_CAP:
                disk_peaks.append(casa_pk)
    vmax = 1.10
    if disk_peaks and max(disk_peaks) > vmax:
        vmax = float(np.ceil(max(disk_peaks) * 10.0) / 10.0)
    return vmax


def plot_casa_aia(ev: dict) -> Path:
    """CASA SuperUniform next to AIA 193 Å when P-AIRCARS maps are not on disk."""
    pang = p_angle_deg(ev["obs_time"])
    rows = []
    for lab, _pair, _tgt in BANDS:
        casa = load_casa(ev["casa_dir"] / f"{lab}MHz_tb.npz", pang)
        rows.append((lab, casa))
    vmax = _casa_vmax(rows)
    aia = load_aia193(ev["obs_time"])
    aia_stamp = Time(ev["obs_time"]).strftime("%H:%M")
    left = (
        "Published SuperUniform\n570 × 0.5 s"
        if ev["casa_kind"] == "published"
        else f"CASA SuperUniform\n{ev['casa_n']} × {ev.get('casa_dt', '0.5 s')}"
    )
    fig, axes = plt.subplots(4, 2, figsize=(8.4, 14.2))
    last = None
    for i, (lab, casa) in enumerate(rows):
        last = show(
            axes[i, 0], casa, vmax, None,
            ylabel=True, xlabel=(i == 3),
            coltitle=left if i == 0 else None,
        )
        show_aia(
            axes[i, 1], aia, casa,
            xlabel=(i == 3),
            coltitle="AIA 193 Å\nFe XII, 1.6 MK" if i == 0 else None,
        )
        axes[i, 0].text(
            -0.38,
            0.5,
            f"{lab} MHz",
            transform=axes[i, 0].transAxes,
            rotation=90,
            va="center",
            ha="center",
            fontsize=12,
        )
    fig.subplots_adjust(left=0.14, right=0.88, top=0.90, bottom=0.06, wspace=0.08, hspace=0.08)
    cb = fig.colorbar(last, ax=axes[:, 0], fraction=0.045, pad=0.04)
    cb.set_label("brightness temperature (million K)")
    fig.suptitle(
        f"{ev['title']}. Radio colour scale 0–{vmax:.2f} million K. "
        "AIA 193 Å is the EUV reference.",
        fontsize=11,
        y=0.98,
    )
    fig.text(
        0.50,
        0.012,
        f"CASA maps were celestial north; they are rotated by {pang:+.1f}° "
        "(P-angle) onto solar north. AIA is already solar north. "
        f"White contours are the CASA 50 % and 80 %. AIA 193 Å near {aia_stamp} UT, "
        "Fe XII (1.6 MK), the channel in Sharma & Oberoi 2020 Figure 4.",
        ha="center",
        va="bottom",
        fontsize=8,
    )
    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = OUTDIR / ev["out"].replace("_vs_paircars", "_vs_aia")
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(f"wrote {out}  P={pang:.3f} deg  vmax={vmax:.2f} MK")
    for lab, casa in rows:
        print(f"  {lab} MHz  CASA {np.nanmax(casa['tb']):.3f}")
    return out


def plot_event(ev: dict) -> Path:
    pang = p_angle_deg(ev["obs_time"])
    rows = []
    for lab, pair, tgt in BANDS:
        casa = load_casa(ev["casa_dir"] / f"{lab}MHz_tb.npz", pang)
        pc = load_paircars(DATA / f"{ev['pc_obsid']}_ch{pair}_quiet.npz", tgt)
        rows.append((lab, casa, pc))

    vmax = _casa_vmax(rows)
    for lab, casa, pc in rows:
        pc_pk = float(np.nanmax(pc["tb"]))
        if pc_pk <= DISK_VMAX_CAP and pc_pk > vmax:
            vmax = float(np.ceil(pc_pk * 10.0) / 10.0)

    aia = load_aia193(ev["obs_time"])
    left = (
        "Published SuperUniform\n570 × 0.5 s"
        if ev["casa_kind"] == "published"
        else f"CASA SuperUniform\n{ev['casa_n']} × 0.5 s"
    )
    coltitles = (
        left,
        "P-AIRCARS\none map over the scan",
        "AIA 193 Å\nFe XII, 1.6 MK",
    )

    fig, axes = plt.subplots(4, 3, figsize=(11.8, 14.2))
    last = None
    for i, (lab, casa, pc) in enumerate(rows):
        last = show(
            axes[i, 0], casa, vmax, None,
            ylabel=True, xlabel=(i == 3),
            coltitle=coltitles[0] if i == 0 else None,
        )
        last = show(
            axes[i, 1], pc, vmax, casa,
            ylabel=False, xlabel=(i == 3),
            coltitle=coltitles[1] if i == 0 else None,
        )
        show_aia(
            axes[i, 2], aia, casa,
            xlabel=(i == 3),
            coltitle=coltitles[2] if i == 0 else None,
        )
        axes[i, 0].text(
            -0.38,
            0.5,
            f"{lab} MHz",
            transform=axes[i, 0].transAxes,
            rotation=90,
            va="center",
            ha="center",
            fontsize=12,
        )
    fig.subplots_adjust(left=0.12, right=0.90, top=0.90, bottom=0.06, wspace=0.06, hspace=0.08)
    cb = fig.colorbar(last, ax=axes[:, :2], fraction=0.045, pad=0.03)
    cb.set_label("brightness temperature (million K)")
    fig.suptitle(
        f"{ev['title']}. Radio colour scale 0–{vmax:.2f} million K. "
        "AIA 193 Å is the EUV reference.",
        fontsize=11,
        y=0.98,
    )
    fig.text(
        0.50,
        0.012,
        f"CASA maps were celestial north; they are rotated by {pang:+.1f}° "
        "(P-angle) onto solar north. P-AIRCARS and AIA are already solar north. "
        "White contours are the CASA 50 % and 80 %. AIA 193 Å is Fe XII (1.6 MK), "
        "the channel in Sharma & Oberoi 2020 Figure 4.",
        ha="center",
        va="bottom",
        fontsize=8,
    )
    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = OUTDIR / ev["out"]
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(f"wrote {out}  P={pang:.3f} deg  vmax={vmax:.2f} MK")
    for lab, casa, pc in rows:
        print(
            f"  {lab} MHz  CASA {np.nanmax(casa['tb']):.3f}  "
            f"P-AIRCARS {np.nanmax(pc['tb']):.3f} ({pc['freq_mhz']:.1f} MHz)"
        )
    return out


def main() -> None:
    names = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    wrote = []
    skipped = []
    for ev in EVENTS:
        if names and ev["name"] not in names:
            continue
        casa_miss = casa_missing(ev)
        if casa_miss:
            skipped.append((ev["name"], casa_miss))
            print(f"skip {ev['name']}: missing {', '.join(casa_miss)}")
            continue
        pc_miss = paircars_missing(ev)
        if pc_miss:
            print(f"{ev['name']}: P-AIRCARS maps missing ({', '.join(pc_miss)}); CASA + AIA only")
            wrote.append(plot_casa_aia(ev))
            continue
        wrote.append(plot_event(ev))
    if skipped:
        print("skipped", len(skipped), "event(s)")
    print("wrote", len(wrote), "figure(s)")


if __name__ == "__main__":
    main()
