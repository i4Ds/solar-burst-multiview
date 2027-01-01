#!/usr/bin/env python3
"""One channel of a burst, frame by frame, in the agreed layout (André, 1 Jan 2027:
"frame by frame but only one overlay. and with the correct color table").

  <stem>.png/.svg   panel 1 (top left): AIA 193 Å with the 50 % contour of every frame shown,
                    coloured by time, and the peak position of every frame of the series;
                    then the frames as Stokes I maps, jet, linear, one fixed T_B scale for all.
  <stem>.mp4        (--movie) every frame: AIA 193 Å with that frame's contours (left) and
                    the map in jet on the same fixed scale (right), with the light curve.

Input: a cube from make_cube.py (data[time, freq, y, x] in Jy/beam, primary-beam corrected;
times "YYYYmmddHHMMSS.s", freqs MHz, beams arcsec, extent). T_B: Rayleigh–Jeans with the beam.

    python scripts/burst_series_aia.py CUBE.npz OUTSTEM --title "..." [--t0 HH:MM:SS --t1 HH:MM:SS]
        [--step N] [--ncols 8] [--aia FILE] [--movie]
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.time import Time
from matplotlib.patches import Circle, Ellipse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quiet_paircars_aia import AIA_FOV, CUT_FRAC, LEVEL_COLOURS, LEVELS, RSUN, ensure_aia193  # noqa: E402

from solarburst.maps import aia_hpc_cutout, beam_solid_angle_sr  # noqa: E402

K_B, C = 1.380649e-23, 299792458.0
plt.rcParams["svg.fonttype"] = "none"


def tstamp(t: str) -> datetime:
    return datetime.strptime(t[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc) + timedelta(seconds=float("0" + t[14:]))


def load(cube: Path):
    z = np.load(cube)
    assert len(z["freqs"]) == 1, "one channel per cube"
    f = float(z["freqs"][0])
    bmaj, bmin, bpa = (float(x) for x in z["beams"][0][:3])
    k = 1e-26 * C**2 / (2 * K_B * (f * 1e6) ** 2 * beam_solid_angle_sr(bmaj / 3600, bmin / 3600)) / 1e6
    tb = np.asarray(z["data"][:, 0], dtype=np.float64) * k          # MK
    times = [tstamp(str(t)) for t in z["times"]]
    return f, (bmaj, bmin, bpa), tb, times, np.asarray(z["extent"], float)


def peak_xy(img, ext):
    j = np.nanargmax(img)
    y, x = np.unravel_index(j, img.shape)
    ny, nx = img.shape
    return ext[0] + (x + 0.5) * (ext[1] - ext[0]) / nx, ext[2] + (y + 0.5) * (ext[3] - ext[2]) / ny


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cube", type=Path)
    p.add_argument("out", type=Path, help="output stem")
    p.add_argument("--title", default="")
    p.add_argument("--t0"), p.add_argument("--t1")
    p.add_argument("--step", type=int, default=1, help="show every N-th frame in the grid")
    p.add_argument("--ncols", type=int, default=8)
    p.add_argument("--fov", type=float, default=1100.0, help="half width of the map panels (arcsec)")
    p.add_argument("--aia", type=Path)
    p.add_argument("--movie", action="store_true")
    p.add_argument("--lc", type=Path, help="light curve from the data, 2 columns: unix time (s), flux "
                   "(e.g. the 0.25 s short-baseline flux): drawn with the map peaks under the movie")
    p.add_argument("--no-cut", action="store_true", help="show the whole map, not only above 12 %% of the peak")
    a = p.parse_args(argv)

    f, beam, tb, times, ext = load(a.cube)
    ok = np.array([np.isfinite(m).any() for m in tb])
    day = times[0].strftime("%Y-%m-%d")
    sel = np.arange(len(times))[ok]
    if a.t0:
        sel = sel[[times[i] >= datetime.fromisoformat(f"{day}T{a.t0}+00:00") for i in sel]]
    if a.t1:
        sel = sel[[times[i] <= datetime.fromisoformat(f"{day}T{a.t1}+00:00") for i in sel]]
    grid = sel[:: a.step]
    peaks = np.array([np.nanmax(tb[i]) for i in range(len(times))])
    vmax = float(np.nanmax(peaks[sel]))                    # one fixed linear scale for every frame
    xy = np.array([peak_xy(tb[i], ext) for i in sel])

    ipk = sel[np.nanargmax(peaks[sel])]
    try:
        aia_path = a.aia or ensure_aia193(Time(times[ipk]).isot[:19])
        aia, aext = aia_hpc_cutout(aia_path, fov_arcsec=AIA_FOV)
        pos = aia[np.isfinite(aia) & (aia > 0)]
        lo, hi = np.percentile(pos, [1, 99.7])
        lbl = f"AIA 193 Å {aia_path.stem[16:18]}:{aia_path.stem[18:20]}:{aia_path.stem[20:22]}" \
            if aia_path.stem.startswith("aia193_") else "AIA 193 Å"
    except Exception as e:  # noqa: BLE001
        print("AIA 193 Å not available:", e)
        aia = None
        lbl = "AIA 193 Å not available"

    def aia_panel(ax):
        if aia is not None:
            ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=aext, cmap="sdoaia193",
                      norm=matplotlib.colors.PowerNorm(0.35, lo, hi), rasterized=True)
        else:
            ax.set_facecolor("0.85")
        ax.add_patch(Circle((0, 0), RSUN, fill=False, color="white", lw=0.5, alpha=0.6))
        ax.set_xlim(-AIA_FOV, AIA_FOV), ax.set_ylim(-AIA_FOV, AIA_FOV), ax.set_aspect("equal")
        ax.tick_params(labelsize=7)

    def map_panel(ax, i):
        m = tb[i]
        pk = float(np.nanmax(m))
        im = ax.imshow(m if a.no_cut else np.where(m > CUT_FRAC * pk, m, np.nan), origin="lower", extent=ext, cmap="jet",
                       vmin=0.0, vmax=vmax, interpolation="nearest", rasterized=True)
        ax.contour(m, levels=[l * pk for l in LEVELS], extent=ext, origin="lower", colors="black", linewidths=0.4)
        ax.add_patch(Circle((0, 0), RSUN, fill=False, color="brown", lw=0.8))
        ax.add_patch(Ellipse((-a.fov + 250, -a.fov + 250), beam[1], beam[0], angle=-beam[2], fill=False, lw=0.8))
        ax.set_xlim(-a.fov, a.fov), ax.set_ylim(-a.fov, a.fov), ax.set_aspect("equal")
        ax.tick_params(labelsize=6)
        return im, pk

    tfmt = lambda t: t.strftime("%H:%M:%S.") + f"{t.microsecond // 100000}"  # noqa: E731
    made = "made " + datetime.now().strftime("%-d %b %Y")
    cmap_t = plt.get_cmap("viridis")
    tn = matplotlib.colors.Normalize(0, len(sel) - 1)

    # the grid
    n = len(grid) + 1
    nc = a.ncols
    nr = int(np.ceil(n / nc))
    fig, axes = plt.subplots(nr, nc, figsize=(2.3 * nc, 2.35 * nr + 1.0), constrained_layout=True)
    axes = np.atleast_2d(axes)
    ax = axes.flat[0]
    aia_panel(ax)
    for k, i in enumerate(grid):
        m = tb[i]
        ax.contour(m, levels=[0.5 * np.nanmax(m)], extent=ext, origin="lower",
                   colors=[cmap_t(tn(int(np.where(sel == i)[0][0])))], linewidths=0.6)
    ax.scatter(xy[:, 0], xy[:, 1], c=np.arange(len(sel)), cmap=cmap_t, s=4, zorder=5, linewidths=0)
    ax.set_title(f"{lbl}: 50 % contours, peak positions\n(colour = time)", fontsize=7)
    im = None
    for ax, i in zip(axes.flat[1:], grid):
        im, pk = map_panel(ax, i)
        ax.set_title(f"{tfmt(times[i])}  {pk:.0f} MK", fontsize=7)
    for ax in axes.flat[n:]:
        ax.axis("off")
    cb = fig.colorbar(im, ax=axes, fraction=0.012, pad=0.005)
    cb.set_label("Stokes I T_B (MK), Rayleigh–Jeans")
    dt = (times[sel[-1]] - times[sel[0]]).total_seconds() / max(len(sel) - 1, 1)
    fig.suptitle(f"{a.title}\n{f:.2f} MHz, {len(grid)} of {len(sel)} frames ({dt:.2f} s each, every {a.step}. shown), "
                 f"{tfmt(times[sel[0]])}–{tfmt(times[sel[-1]])} UT. Jet, linear 0–{vmax:.0f} MK for every frame; "
                 f"contours 30/50/70/90 % of each frame's peak; beam bottom left; arcsec. {made}", fontsize=9)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out.with_suffix(".png"), dpi=90)
    fig.savefig(a.out.with_suffix(".svg"), dpi=90)
    plt.close(fig)
    print("wrote", a.out.with_suffix(".png"), f"vmax {vmax:.0f} MK, {len(grid)} panels")

    if a.movie:
        from matplotlib.animation import FFMpegWriter
        fig = plt.figure(figsize=(12, 7.2))
        gs = fig.add_gridspec(2, 2, height_ratios=[4, 1.2])
        a1, a2, a3 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
        tt = np.array([(times[i] - times[sel[0]]).total_seconds() for i in sel])
        t0s = times[sel[0]].timestamp()
        lc = np.loadtxt(a.lc) if a.lc else None
        w = FFMpegWriter(fps=8, bitrate=2400)
        with w.saving(fig, str(a.out.with_suffix(".mp4")), dpi=90):
            for k, i in enumerate(sel):
                fig.clf()
                gs = fig.add_gridspec(2, 2, height_ratios=[4, 1.2])
                a1, a2, a3 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
                aia_panel(a1)
                m = tb[i]
                pk = float(np.nanmax(m))
                a1.contour(m, levels=[l * pk for l in LEVELS], extent=ext, origin="lower",
                           colors=list(LEVEL_COLOURS), linewidths=0.9)
                a1.set_title(f"{lbl} + this frame's contours", fontsize=9)
                map_panel(a2, i)
                a2.set_title(f"{f:.2f} MHz  {tfmt(times[i])} UT  peak {pk:.0f} MK", fontsize=9)
                a3.plot(tt, peaks[sel], color="tab:blue", lw=0.9, label="map peak T_B (MK)")
                a3.set_ylabel("map peak T_B (MK)", fontsize=8, color="tab:blue")
                if lc is not None:
                    b3 = a3.twinx()
                    b3.plot(lc[:, 0] - t0s, lc[:, 1], color="0.3", lw=0.7)
                    b3.set_ylabel("flux from the data", fontsize=8, color="0.3")
                    b3.tick_params(labelsize=7)
                a3.axvline(tt[k], color="red", lw=1.2)
                a3.set_xlim(tt[0], tt[-1])
                a3.set_xlabel(f"seconds from {tfmt(times[sel[0]])} UT", fontsize=8)
                a3.tick_params(labelsize=7)
                fig.suptitle(f"{a.title}. Jet, linear 0–{vmax:.0f} MK. {made}", fontsize=9)
                w.grab_frame()
        print("wrote", a.out.with_suffix(".mp4"), len(sel), "frames")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
