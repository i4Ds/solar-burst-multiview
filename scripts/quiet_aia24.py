#!/usr/bin/env python3
"""All 24 coarse channels of one quiet-Sun day (P-AIRCARS from the pipeline), with AIA 193 Å.

Two figures per day, both SVG (real text, images rasterised):

  <tag>_aia24_I.svg        5 x 5: panel 1 AIA 193 Å with every band's 50 % contour
                           (coloured by frequency); then the 24 Stokes I maps, scan mean,
                           Rayleigh–Jeans T_B with each band's beam, one colour scale.
  <tag>_aia24_overlay.svg  6 x 4: AIA 193 Å with that band's contours at 30, 50, 70
                           and 90 % of its peak, one panel per band.

    python scripts/quiet_aia24.py 1133581016 [--cubes DIR] [--out DIR] [--aia FILE]

Input: the pipeline cubes qs2_<obsid>_ch<pair>_qs.npz (make_cube.py: data[time, freq, y, x]
in Jy/beam, primary-beam corrected; times, freqs in MHz, beams in arcsec, extent).
Default cube folder: data/quiet2015/cubes/<obsid>/. AIA: nearest 193 Å image to the scan
midpoint, fetched with sunpy Fido when missing (or given with --aia).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import astropy.units as u
import numpy as np
from astropy.time import Time
from matplotlib.patches import Circle, Ellipse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quiet_paircars_aia import AIA_FOV, CUT_FRAC, FOV, LEVEL_COLOURS, LEVELS, RSUN, ensure_aia193  # noqa: E402

from solarburst.config import REPO_ROOT  # noqa: E402
from solarburst.maps import aia_hpc_cutout, beam_solid_angle_sr  # noqa: E402

K_B, C = 1.380649e-23, 299792458.0
DAYS = {   # title and calibrator per day (the figure says which calibrator was used)
    "1089174016": ("jul12_2014_qs", "12 July 2014", "Vir A 1089193288"),
    "1111376776": ("mar26_2015_qs", "26 March 2015", "3C444 1111367952"),
    "1133581016": ("dec8_2015_qs", "8 December 2015", "Cen A 1133571896"),
    "1093148224": ("aug27_2014_qs", "27 August 2014", "Cen A 1093159024"),
    "1094959208": ("sep17_2014_qs", "17 September 2014", "Hyd A 1094949488"),
    "1097380880": ("oct15_2014_qs", "15 October 2014", "Her A 1097391680"),
}


def load(cubes: Path, obsid: str, run_prefix: str = "qs2") -> list[dict]:
    recs = []
    for f in cubes.glob(f"{run_prefix}_{obsid}_ch*_qs.npz"):
        z = np.load(f)
        if not len(z["freqs"]):
            continue
        times = [str(t) for t in z["times"]]
        for j, fmhz in enumerate(z["freqs"]):
            img = np.nanmean(np.asarray(z["data"][:, j], dtype=np.float64), axis=0)
            bmaj, bmin, bpa = (float(x) for x in z["beams"][j][:3])
            nu = float(fmhz) * 1e6
            omega = beam_solid_angle_sr(bmaj / 3600.0, bmin / 3600.0)
            k = 1e-26 * C**2 / (2.0 * K_B * nu**2 * omega) / 1e6
            tb = img * k
            recs.append({"f": float(fmhz), "tb": tb, "ext": np.asarray(z["extent"], dtype=float),
                         "beam": (bmaj, bmin, bpa), "times": times,
                         "frames": (z["data"][:, j], k)})   # the frames, converted when drawn
    if not recs:
        raise SystemExit(f"no cubes for {obsid} in {cubes}")
    return sorted(recs, key=lambda r: r["f"])


def ts(t: str) -> Time:
    return Time(f"{t[0:4]}-{t[4:6]}-{t[6:8]}T{t[8:10]}:{t[10:12]}:{t[12:]}")


def frame_seconds(times) -> float | None:
    """Length of the image frames (s): the mean step between the frame times
    ("YYYYmmddHHMMSS.s"), (last - first) / (n - 1), rounded to 0.1 s. P-AIRCARS asks
    for 10 s but splits the scan into whole frames: 10.0 s in 2015, 12.5 s on
    2024-2026 days (13 frames; the single steps scatter from 11.9 to 14 s). None
    for a single map."""
    from datetime import datetime
    t = sorted(datetime.strptime(str(x)[:14], "%Y%m%d%H%M%S").timestamp() + float("0" + str(x)[14:])
               for x in times)
    if len(t) < 2:
        return None
    return round((t[-1] - t[0]) / (len(t) - 1), 1)


def radio_axes(ax, r) -> None:
    for k in (1, 2):
        ax.add_patch(Circle((0, 0), k * RSUN, fill=False, color="brown", lw=0.9))
    bmaj, bmin, bpa = r["beam"]
    ax.add_patch(Ellipse((-2000, -2000), bmin, bmaj, angle=-bpa, fill=False, color="black", lw=0.9))
    ax.set_xlim(-FOV, FOV)
    ax.set_ylim(-FOV, FOV)
    ax.set_aspect("equal")
    ax.tick_params(labelsize=7)


def aia_image(ax, aia, ext, lo, hi) -> None:
    if aia is None:
        ax.set_facecolor("0.85")
        ax.text(0.5, 0.5, "AIA 193 Å\nnot available", transform=ax.transAxes, ha="center", va="center", fontsize=8)
        aia, ext, lo, hi = np.full((2, 2), np.nan), [-AIA_FOV, AIA_FOV, -AIA_FOV, AIA_FOV], 0, 1
    ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=ext, cmap="sdoaia193",
              norm=matplotlib.colors.PowerNorm(0.35, lo, hi), rasterized=True)
    ax.add_patch(Circle((0, 0), RSUN, fill=False, color="white", lw=0.5, alpha=0.6))
    ax.set_xlim(-AIA_FOV, AIA_FOV)
    ax.set_ylim(-AIA_FOV, AIA_FOV)
    ax.set_aspect("equal")
    ax.tick_params(labelsize=7)


def mark_panel(ax, r, marks: dict, fontsize: float) -> None:
    """Instrumental label on a channel whose leakage table is suspicious (test S06, 1 Jan 2027).
    marks: coarse channel -> what is unreliable. The map itself is drawn unchanged."""
    what = marks.get(str(round(r["f"] / 1.28)))
    if not what:
        return
    ax.text(0.97, 0.03, "instrumental:\n" + " and\n".join(what) + "\nnot reliable", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=fontsize, color="white", linespacing=1.05,
            bbox=dict(boxstyle="round,pad=0.2", fc="#b00020", alpha=0.9, lw=0))
    for s in ax.spines.values():
        s.set_edgecolor("#b00020")
        s.set_linewidth(2)


MOVIE_VMAX = 1.6   # MK, fixed for every day and frame (gallery maps: jet 0-1.6 MK)


def movie(recs, aia, aext, lo, hi, aia_lbl, date, cal, stem: Path, marks: dict | None = None) -> int:
    """The frame movie (29 Dec 2026, André: "should we not have 10s movies?"): one GIF frame per
    10 s image, same layout as the scan-mean figure (one AIA 193 Å panel top left with every
    channel's 50 % contour of that frame, then the channels in jet 0-1.6 MK), 2 frames a second.
    Channels with fewer frames show their last one; the time printed is the frame's own."""
    import io
    from PIL import Image
    nfr = max(len(r["times"]) for r in recs)
    fsec = frame_seconds(recs[0]["times"]) or 10.0
    cmap = plt.get_cmap("viridis")
    fs = np.array([r["f"] for r in recs])
    norm = matplotlib.colors.Normalize(fs.min(), fs.max())
    ncol = 5
    nrow = int(np.ceil((len(recs) + 1) / ncol))
    pics = []
    for i in range(nfr):
        fig, axes = plt.subplots(nrow, ncol, figsize=(2.4 * ncol, 2.5 * nrow + 0.6), constrained_layout=True)
        ax0 = axes.flat[0]
        aia_image(ax0, aia, aext, lo, hi)
        ax0.set_title(aia_lbl, fontsize=8)
        im = None
        for ax, r in zip(axes.flat[1:], recs):
            data, k = r["frames"]
            j = min(i, data.shape[0] - 1)
            tb = np.asarray(data[j], dtype=np.float64) * k
            peak = float(np.nanmax(tb)) if np.isfinite(tb).any() else 0.0
            im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower", extent=r["ext"],
                           cmap="jet", vmin=0.0, vmax=MOVIE_VMAX, interpolation="nearest")
            if peak > 0:
                ax0.contour(tb, levels=[0.5 * peak], extent=r["ext"], origin="lower",
                            colors=[cmap(norm(r["f"]))], linewidths=0.6)
            radio_axes(ax, r)
            mark_panel(ax, r, marks or {}, 4.5)
            ax.set_xlabel(""); ax.set_ylabel("")
            ax.tick_params(labelsize=5)
            ax.set_title(f"{r['f']:.2f} MHz  {ts(r['times'][j]).isot[11:21]}  peak {peak:.2f} MK", fontsize=6.5)
        for ax in axes.flat[1 + len(recs):]:
            ax.axis("off")
        cb = fig.colorbar(im, ax=axes[1:, :], fraction=0.015, pad=0.01)
        cb.set_label("Stokes I T_B (MK)", fontsize=7)
        cb.ax.tick_params(labelsize=6)
        t = recs[0]["times"][min(i, len(recs[0]["times"]) - 1)]
        fig.suptitle(f"{date}, {ts(t).isot[11:21]} UT ({fsec:g} s frame {i + 1} of {nfr}). P-AIRCARS quiet-Sun pipeline, {cal}; "
                     f"Stokes I, jet 0–{MOVIE_VMAX:g} MK (brighter saturates); AIA with each channel's 50 % contour",
                     fontsize=8)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=72)
        plt.close(fig)
        buf.seek(0)
        pics.append(Image.open(buf).convert("RGB"))
    pics[0].save(stem.with_suffix(".png"))
    pal = [p.quantize(colors=255, method=Image.Quantize.MEDIANCUT) for p in pics]
    pal[0].save(stem.with_suffix(".gif"), save_all=True, append_images=pal[1:], duration=500, loop=0)
    print(f"wrote {stem.with_suffix('.gif')} ({nfr} frames)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("obsid")
    p.add_argument("--cubes", type=Path)
    p.add_argument("--run-prefix", default="qs2", help="run names <prefix>_<obsid>_ch*; the bursts pipeline: as1")
    p.add_argument("--out", type=Path, default=REPO_ROOT / "figures" / "quiet2015")
    p.add_argument("--aia", type=Path, help="AIA 193 Å level-1 FITS (default: fetch near the scan midpoint)")
    p.add_argument("--movie", metavar="STEM",
                   help="write only the 10 s movie: <out>/STEM.gif (+ STEM.png, the first frame)")
    p.add_argument("--names", nargs=2, metavar=("MAPS", "OVERLAY"),
                   help="file stems of the two figures in --out (default <tag>_aia24_I, <tag>_aia24_overlay)")
    p.add_argument("--marks", type=json.loads, default={}, metavar="JSON",
                   help='channels to label instrumental, e.g. {"169": ["brightness"]} (leakage table, test S06)')
    a = p.parse_args(argv)
    tag, date, cal = DAYS.get(a.obsid, (f"{a.obsid}_qs", a.obsid, "calibrator"))
    cubes = a.cubes or REPO_ROOT / "data" / "quiet2015" / "cubes" / a.obsid
    recs = load(cubes, a.obsid, a.run_prefix)
    t0, t1 = ts(recs[0]["times"][0]), ts(recs[0]["times"][-1])
    mid = t0 + (t1 - t0) / 2
    nfr = len(recs[0]["times"])
    try:
        aia_path = a.aia or ensure_aia193(mid.isot[:19])
        aia, aext = aia_hpc_cutout(aia_path, fov_arcsec=AIA_FOV)
        pos = aia[np.isfinite(aia) & (aia > 0)]
        lo, hi = np.percentile(pos, [1, 99.7])
        aia_t = Time.strptime(aia_path.stem[7:22], "%Y%m%dT%H%M%S") if aia_path.stem.startswith("aia193_") else None
        aia_lbl = f"AIA 193 Å {aia_t.isot[11:19]}" if aia_t else "AIA 193 Å"
    except Exception as e:  # noqa: BLE001  (calculon cannot download AIA: the cache may lack this day)
        print(f"AIA 193 Å not available: {e}")
        aia = aext = lo = hi = None
        aia_lbl = "AIA 193 Å not available"
    fsec = frame_seconds(recs[0]["times"]) or 10.0
    head = (f"{date}, {t0.isot[11:19]}–{(t1 + fsec * u.s).isot[11:19]} UT. P-AIRCARS (quiet-Sun pipeline): {cal}, "
            f"then intensity self-calibration; Stokes I, mean of {nfr} × {fsec:g} s, Briggs 0, beam corrected")
    a.out.mkdir(parents=True, exist_ok=True)
    if a.movie:
        return movie(recs, aia, aext, lo, hi, aia_lbl, date, cal, a.out / a.movie, a.marks)

    # Figure 1: the 24 maps
    vmax = MOVIE_VMAX       # one fixed scale for every day, as the movie (1 Jan 2027; before: set per day, up to 11 MK)
    fig, axes = plt.subplots(5, 5, figsize=(17, 17.6), constrained_layout=True)
    ax = axes.flat[0]
    aia_image(ax, aia, aext, lo, hi)
    cmap = plt.get_cmap("viridis")
    fs = np.array([r["f"] for r in recs])
    for r in recs:
        ax.contour(r["tb"], levels=[0.5 * np.nanmax(r["tb"])], extent=r["ext"], origin="lower",
                   colors=[cmap((r["f"] - fs.min()) / (fs.max() - fs.min()))], linewidths=0.8)
    ax.set_title(f"{aia_lbl} + 50 % contours", fontsize=9)
    sm = matplotlib.cm.ScalarMappable(cmap=cmap, norm=matplotlib.colors.Normalize(fs.min(), fs.max()))
    cb = plt.colorbar(sm, ax=ax, shrink=0.8, pad=0.02)
    cb.set_label("contour frequency (MHz)", fontsize=7)
    cb.ax.tick_params(labelsize=7)
    im = None
    for ax, r in zip(axes.flat[1:], recs):
        tb = r["tb"]
        peak = float(np.nanmax(tb))
        im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower", extent=r["ext"],
                       cmap="jet", vmin=0.0, vmax=vmax, interpolation="nearest", rasterized=True)
        ax.contour(tb, levels=[f * peak for f in LEVELS], extent=r["ext"], origin="lower",
                   colors="black", linewidths=0.5)
        radio_axes(ax, r)
        mark_panel(ax, r, a.marks, 8)
        ax.set_title(f"{r['f']:.2f} MHz", fontsize=10)
        ax.text(0.03, 0.97, f"peak {peak:.2f} MK", transform=ax.transAxes, va="top", fontsize=8,
                color="white", bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.5, lw=0))
    for ax in axes.flat[1 + len(recs):]:
        ax.axis("off")
    cb = fig.colorbar(im, ax=axes[1:, :], fraction=0.015, pad=0.01)
    cb.set_label("Stokes I brightness temperature (MK)")
    fig.suptitle(head + f".\nRayleigh–Jeans T_B with each band's beam, 0–{vmax:.1f} MK (bands above it saturate); "
                 "contours at 30, 50, 70 and 90 % of each band's peak; circles at 1 and 2 R☉. Axes in arcsec."
                 + ("\nRed label: the leakage table of that channel is suspicious." if a.marks else ""),
                 fontsize=12)
    n1, n2 = a.names or (f"{tag}_aia24_I", f"{tag}_aia24_overlay")
    out1 = a.out / f"{n1}.svg"
    fig.savefig(out1, dpi=110)
    fig.savefig(out1.with_suffix(".png"), dpi=80)
    plt.close(fig)

    # Figure 2: AIA with each band's contours
    fig, axes = plt.subplots(4, 6, figsize=(20, 14.4), constrained_layout=True)
    for ax, r in zip(axes.flat, recs):
        aia_image(ax, aia, aext, lo, hi)
        peak = float(np.nanmax(r["tb"]))
        ax.contour(r["tb"], levels=[f * peak for f in LEVELS], extent=r["ext"], origin="lower",
                   colors=list(LEVEL_COLOURS), linewidths=0.9)
        ax.set_title(f"{r['f']:.2f} MHz, peak {peak:.2f} MK", fontsize=9)
    for ax in axes.flat[len(recs):]:
        ax.axis("off")
    handles = [matplotlib.lines.Line2D([], [], color=c, lw=1.5) for c in LEVEL_COLOURS]
    fig.legend(handles, [f"{int(100 * f)} %" for f in LEVELS], loc="lower center", ncol=4,
               frameon=False, fontsize=11, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle(head + f".\n{aia_lbl} (Fe XII) with each band's contours at 30, 50, 70 and 90 % of its "
                 "peak. Axes in arcsec, solar north up.", fontsize=12)
    out2 = a.out / f"{n2}.svg"
    fig.savefig(out2, dpi=110, bbox_inches="tight")
    fig.savefig(out2.with_suffix(".png"), dpi=80, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out1}\nwrote {out2}")
    for r in recs:
        print(f"  {r['f']:7.2f} MHz peak {np.nanmax(r['tb']):.2f} MK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
