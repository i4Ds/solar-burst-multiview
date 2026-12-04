#!/usr/bin/env python3
"""Rapthor raw_A5 setup at all 24 coarse channels of the 3 December 2015 quiet-Sun scan.

Each coarse channel (1.28 MHz, 8 x 160 kHz) is calibrated on 3C444 by DP3 from the raw
birli visibilities, scaled for the attenuation difference and self-calibrated by rapthor
(phase only, one direction, three cycles; scripts/calculon/raw24/prep.sbatch). Images are
copied to data/quiet2015/rapthor/1133149192_ch<cc>_raw24/image_<cycle>/.

Figure: top, the cycle-3 maps in T_B (Rayleigh–Jeans, restoring beam from the header),
one colour scale, 50 % (white, dashed) and 80 % (black) of each map's peak, visible Sun
and 2 R_sun; bottom, peak T_B and flux within 2 R_sun against frequency for rapthor
cycles 1 and 3, the CASA remake (Haslam/Mohan scale) and P-AIRCARS with self-cal at
108, 145 and 161 MHz (at 217 and 240 MHz P-AIRCARS gives noise on this scan).

    python scripts/pipelines/rapthor_spectrum.py [--cycle 3] [--out PNG]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Ellipse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rapthor import (DATA, FOV, OBS_TIME, OUTDIR, RSUN, disc_flux_jy,  # noqa: E402
                     load_casa, load_paircars, load_rapthor)

CHANNELS = [62, 63, 69, 70, 76, 77, 84, 85, 93, 94, 103, 104,
            113, 114, 125, 126, 139, 140, 153, 154, 169, 170, 187, 188]
# P-AIRCARS at 217 and 240 MHz (169-170, 187-188) is noise on this scan, and one
# channel of the 113 cube is empty: only maps above 0.3 MK are plotted.
PAIRCARS = ["84-85", "113", "125-126"]
# Channels whose 3C444 solution diverged (DP3 ddecal, 4-5 Dec 2026): gain amplitudes
# off by more than 3x for 88-103 of 128 tiles, and Sun peak / off-Sun rms of the dirty
# image 0.5-8 instead of 30-58. Left out of the figure; cause not confirmed.
FAILED_CAL = {103, 104, 113, 114, 139, 140, 153, 154, 169, 170, 187, 188}


def run_name(cc: int) -> str:
    return f"1133149192_ch{cc}_raw24"


def stats(r: dict) -> tuple[float, float]:
    return float(np.nanmax(r["tb"])), disc_flux_jy(r["tb"], r["extent"], r["freq_mhz"] * 1e6)


def references() -> dict[str, list[tuple[float, float, float]]]:
    """(MHz, peak MK, flux Jy) for the CASA remake and P-AIRCARS self-cal."""
    out: dict[str, list] = {"CASA remake (Haslam/Mohan)": [], "P-AIRCARS self-cal (3C444)": []}
    for band in ("108", "162", "217", "240"):
        r = load_casa(band)
        out["CASA remake (Haslam/Mohan)"].append((r["freq_mhz"], *stats(r)))
    for pair in PAIRCARS:
        z = np.load(DATA / f"1133149192_ch{pair}_quiet.npz")
        for f in np.asarray(z["freqs"], float)[[0, -1]] if len(z["freqs"]) > 1 else z["freqs"]:
            r = load_paircars(f"1133149192_ch{pair}_quiet", "", float(f))
            pk, fl = stats(r)
            if pk > 0.3:
                out["P-AIRCARS self-cal (3C444)"].append((r["freq_mhz"], pk, fl))
    return out


def plot(cycle: int, out: Path) -> Path:
    recs, missing = [], []
    for cc in CHANNELS:
        if cc in FAILED_CAL:
            missing.append(cc)
            continue
        try:
            r = load_rapthor(run_name(cc), cycle)
            r1 = load_rapthor(run_name(cc), 1)
        except FileNotFoundError:
            missing.append(cc)
            continue
        r["cc"] = cc
        r["peak"], r["flux"] = stats(r)
        r["peak1"], r["flux1"] = stats(r1)
        recs.append(r)
    if missing:
        print("not shown:", missing)
    vmax = float(np.ceil(max(r["peak"] for r in recs) * 10) / 10)

    ncol = 6
    nrow = int(np.ceil(len(recs) / ncol))
    fig = plt.figure(figsize=(3.1 * ncol, 3.1 * nrow + 4.6), constrained_layout=True)
    gs = fig.add_gridspec(nrow + 1, ncol, height_ratios=[1] * nrow + [1.35])
    im = None
    lim = 2.2 * RSUN
    for i, r in enumerate(recs):
        ax = fig.add_subplot(gs[i // ncol, i % ncol])
        tb, ext, pk = r["tb"], r["extent"], r["peak"]
        im = ax.imshow(np.where(tb > 0.12 * pk, tb, np.nan), origin="lower", extent=ext,
                       cmap="jet", vmin=0, vmax=vmax, interpolation="nearest")
        ax.contour(tb, levels=[0.5 * pk], extent=ext, origin="lower", colors="white",
                   linewidths=0.8, linestyles="--")
        ax.contour(tb, levels=[0.8 * pk], extent=ext, origin="lower", colors="black",
                   linewidths=0.9)
        for k in (1, 2):
            ax.add_patch(Circle((0, 0), k * RSUN, fill=False, color="brown", lw=0.8))
        bmaj, bmin, bpa = r["beam"]
        ax.add_patch(Ellipse((-0.8 * lim, -0.8 * lim), bmin, bmaj, angle=bpa, fill=False,
                             color="black", lw=0.8))
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal")
        ax.set_title(f"ch {r['cc']}  {r['freq_mhz']:.1f} MHz", fontsize=9)
        ax.text(0.03, 0.97, f"{pk:.2f} MK\n{r['flux'] / 1e3:.1f} kJy", transform=ax.transAxes,
                va="top", fontsize=7.5, color="white",
                bbox=dict(facecolor="0.3", alpha=0.7, lw=0, pad=1.5))
        ax.tick_params(labelsize=7)
        if i % ncol:
            ax.set_yticklabels([])
        if i // ncol < nrow - 1:
            ax.set_xticklabels([])
    fig.colorbar(im, ax=fig.axes, shrink=0.5, location="right",
                 label="T_B (MK), Rayleigh–Jeans")

    f = np.array([r["freq_mhz"] for r in recs])
    refs = references()
    styles = {"CASA remake (Haslam/Mohan)": ("s", "tab:green"),
              "P-AIRCARS self-cal (3C444)": ("^", "tab:purple")}
    for j, (key, unit, scale) in enumerate((("peak", "peak T_B (MK)", 1.0),
                                             ("flux", "flux within 2 R☉ (kJy)", 1e-3))):
        ax = fig.add_subplot(gs[nrow, 3 * j:3 * j + 3])
        # break the lines across gaps wider than one channel pair
        gap = np.r_[False, np.diff(f) > 5.0]
        fx = np.insert(f, np.where(gap)[0], np.nan)
        for k, colour, lab in ((key + "1", "0.6", "rapthor cycle 1"),
                               (key, "tab:red", f"rapthor cycle {cycle}")):
            y = np.insert(np.array([r[k] * scale for r in recs]), np.where(gap)[0], np.nan)
            ax.plot(fx, y, "o-", color=colour, ms=4, label=lab)
        for name, pts in refs.items():
            if pts:
                p = np.array(pts)
                m, c = styles[name]
                ax.plot(p[:, 0], p[:, 1 + j] * scale, m, color=c, ms=7, mfc="none", mew=1.5,
                        label=name)
        ax.set_xlabel("frequency (MHz)")
        ax.set_ylabel(unit)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    gone = sorted(set(CHANNELS) - {r["cc"] for r in recs})
    fig.suptitle(f"{OBS_TIME} · rapthor, cycle {cycle}, own DP3 calibration on 3C444 from the raw "
                 f"visibilities · solar north up\nnot shown (3C444 calibration failed or run "
                 f"missing): ch {', '.join(map(str, gone))}", fontsize=12)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110)
    print(f"wrote {out}")
    for r in recs:
        print(f"  ch {r['cc']:3d} {r['freq_mhz']:6.2f} MHz  peak {r['peak1']:.3f} -> {r['peak']:.3f} MK"
              f"  flux {r['flux1'] / 1e3:5.1f} -> {r['flux'] / 1e3:5.1f} kJy  beam {r['beam'][0]:.0f}\"")
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cycle", type=int, default=3)
    p.add_argument("--out", type=Path, default=None)
    a = p.parse_args(argv)
    plot(a.cycle, a.out or OUTDIR / "rapthor_raw24_spectrum.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
