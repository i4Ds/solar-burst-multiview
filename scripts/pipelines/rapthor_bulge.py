#!/usr/bin/env python3
"""Rapthor test runs on 3 December 2015, 03:39–03:44 UT, channel 84: the southern bulge.

Top row: final-cycle brightness temperature of each run, solar north up. White line:
12 % of peak in that map. Dashed line: 12 % of peak in cycle 1 (before self-cal changes
anything), the same in every run. Bottom row: the residual (data minus clean model)
of the same image, which shows how much of the Sun the self-cal model leaves out.

    python scripts/pipelines/rapthor_bulge.py [--runs A A2 A3 A4] [--out PNG]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.io import fits
from matplotlib.patches import Circle

from solarburst.config import REPO_ROOT
from solarburst.maps import radec_to_hpc

DATA = REPO_ROOT / "data" / "quiet2015" / "rapthor"
OUTDIR = REPO_ROOT / "figures" / "quiet2015"
RSUN, FOV, CELL = 973.0, 2400.0, 40.0
WHAT = {
    "A": "A: as first run\n(2 clean cycles)",
    "A2": "A2: full clean\n(10 cycles)",
    "A3": "A3: A2, calibrate\nonly > 100 λ",
    "A4": "A4: A2, halo cleaned\n(global noise)",
    "A5": "A5: A4, mask 3σ\n(more halo)",
}


def hpc(run: str, cycle: int, kind: str):
    path = DATA / f"1133149192_ch84_{run}" / f"image_{cycle}" / f"field-MFS-{kind}.fits.fz"
    with fits.open(path) as hdul:
        hdu = next(h for h in hdul if h.data is not None)
        data = np.squeeze(np.asarray(hdu.data, dtype=np.float64))
        header = hdu.header.copy()
    img, ext = radec_to_hpc(data, header, fov_arcsec=FOV + 200, cell_arcsec=CELL)
    return img, ext, header


def stats(run: str, cycle: int) -> dict:
    img, ext, h = hpc(run, cycle, "image-pb")
    mod, _, _ = hpc(run, cycle, "model-pb")
    n = img.shape[0]
    ax = (np.arange(n) - (n - 1) / 2) * CELL
    X, Y = np.meshgrid(ax, ax)
    R = np.hypot(X, Y)
    beam_pix = np.pi * h["BMAJ"] * h["BMIN"] * 3600**2 / (4 * np.log(2)) / CELL**2
    flux = np.nansum(np.where(R < 2 * RSUN, img, 0)) / beam_pix
    model = np.nansum(np.where(R < 2 * RSUN, mod, 0))
    prof = np.nanmean(img[:, np.abs(ax) <= 300], axis=1) / np.nanmax(img)
    south = ax < 0
    edge = ax[south][np.argmax(prof[south] >= 0.12)]
    return {"model_frac": model / flux, "edge": edge}


def plot(runs: list[str], out: Path) -> Path:
    ref, ext, _ = hpc(runs[0], 1, "image-pb")
    ref = ref / np.nanmax(ref)
    fig, axes = plt.subplots(2, len(runs), figsize=(3.9 * len(runs), 8.2), constrained_layout=True)
    for j, run in enumerate(runs):
        last = 3
        img, ext, h = hpc(run, last, "image-pb")
        res, _, _ = hpc(run, last, "residual")
        st, st1 = stats(run, last), stats(run, 1)
        nu = float(h["CRVAL3"])
        omega = np.pi * np.radians(h["BMAJ"]) * np.radians(h["BMIN"]) / (4 * np.log(2))
        tb = img * 1e-26 * 299792458.0**2 / (2 * 1.380649e-23 * nu**2 * omega) / 1e6

        ax = axes[0, j]
        im = ax.imshow(tb, origin="lower", extent=ext, cmap="inferno", vmin=0, vmax=0.9)
        ax.contour(img / np.nanmax(img), levels=[0.12], extent=ext, origin="lower",
                   colors="white", linewidths=1.6)
        ax.contour(ref, levels=[0.12], extent=ext, origin="lower", colors="cyan",
                   linewidths=1.0, linestyles="dashed")
        ax.add_patch(Circle((0, 0), RSUN, fill=False, color="0.6", lw=0.8))
        ax.annotate("", xy=(0, st["edge"]), xytext=(0, st1["edge"]),
                    arrowprops=dict(arrowstyle="->", color="lime", lw=1.8))
        ax.set_title(WHAT.get(run, run), fontsize=11)
        ax.text(0.03, 0.03, f"south edge {st1['edge']:.0f}″ → {st['edge']:.0f}″\n"
                f"shift {st1['edge'] - st['edge']:.0f}″",
                transform=ax.transAxes, color="lime", fontsize=10, va="bottom",
                bbox=dict(fc="black", alpha=0.6, lw=0))
        ax.set_xlim(-FOV, FOV)
        ax.set_ylim(-FOV, FOV)
        ax.set_aspect("equal")
        if j == 0:
            ax.set_ylabel("Solar Y (arcsec)")
        if j == len(runs) - 1:
            fig.colorbar(im, ax=ax, shrink=0.8, label="T_B (MK)")

        ax = axes[1, j]
        rim = ax.imshow(res, origin="lower", extent=ext, cmap="RdBu_r", vmin=-40, vmax=40)
        ax.add_patch(Circle((0, 0), RSUN, fill=False, color="k", lw=0.8))
        ax.add_patch(Circle((0, 0), 2 * RSUN, fill=False, color="k", lw=0.8, ls=":"))
        ax.text(0.03, 0.03, f"model holds {100 * st['model_frac']:.0f} % of the flux",
                transform=ax.transAxes, fontsize=10, va="bottom",
                bbox=dict(fc="white", alpha=0.8, lw=0))
        ax.set_xlim(-FOV, FOV)
        ax.set_ylim(-FOV, FOV)
        ax.set_aspect("equal")
        ax.set_xlabel("Solar X (arcsec)")
        if j == 0:
            ax.set_ylabel("Residual (Jy/beam)\nSolar Y (arcsec)")
        if j == len(runs) - 1:
            fig.colorbar(rim, ax=ax, shrink=0.8, label="Jy/beam")
    fig.suptitle("3 December 2015, 03:39–03:44 UT · 107.5 MHz · rapthor round 3 · "
                 "white: 12 % of peak, cyan dashed: round 1 · green arrow: bulge", fontsize=12)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110)
    plt.close(fig)
    print(f"wrote {out}")
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", nargs="+", default=["A", "A2", "A3", "A4"])
    p.add_argument("--out", type=Path, default=OUTDIR / "rapthor_bulge_ch84.png")
    a = p.parse_args(argv)
    plot(a.runs, a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
