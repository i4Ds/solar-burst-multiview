#!/usr/bin/env python3
"""Four-band CASA SuperUniform Mohan mean, solar north.

    python scripts/plot_quiet_casa_mean.py DATA_DIR OUT.png \\
        --title "..." --obs-time 2014-11-18T04:02:36
"""
from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

os.environ.setdefault("SUNPY_CONFIGDIR", tempfile.mkdtemp(prefix="sunpy-"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.time import Time
from matplotlib.patches import Circle, Ellipse
from scipy.ndimage import rotate
from sunpy.coordinates import sun

BANDS = ("108", "162", "217", "240")
RSUN = 958.0
FOV = 2500.0
CONTOURS = (0.70, 0.75, 0.80, 0.85, 0.90, 0.95)


def p_angle(iso: str) -> float:
    return float(sun.P(Time(iso)).to_value("deg"))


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


def load_band(path: Path, rotate_deg: float) -> dict:
    z = np.load(path)
    return {
        "tb": rotate_map(z["tb"] / 1e6, rotate_deg),
        "extent": z["extent"],
        "beam_arcsec": (
            float(z["bmaj_deg"]) * 3600.0,
            float(z["bmin_deg"]) * 3600.0,
            float(z["bpa_deg"]),
        ),
        "n": int(z["n"]),
        "f_nu": float(z["f_nu_mean"]),
        "sfu": float(z["s_odot_jy"]) / 1e4,
        "rotate_deg": rotate_deg,
    }


def show(ax, rec: dict, title: str, *, ylabel: bool) -> float:
    tb = rec["tb"]
    peak = float(np.nanmax(tb))
    cut = 0.12 * peak if peak > 0 else 0.0
    shown = np.where(tb > cut, tb, np.nan)
    ax.imshow(
        shown,
        origin="lower",
        extent=rec["extent"],
        cmap="jet",
        vmin=0.0,
        vmax=max(peak, 1e-6),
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
    ax.set_title(title, fontsize=11)
    ax.set_xlabel("Solar X (arcsec)", fontsize=8)
    if ylabel:
        ax.set_ylabel("Solar Y (arcsec)", fontsize=8)
    else:
        ax.set_yticklabels([])
    ax.tick_params(labelsize=8)
    ax.text(
        0.03,
        0.97,
        f"{peak:.2f} MK",
        transform=ax.transAxes,
        va="top",
        fontsize=9,
        color="white",
        bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.45, lw=0),
    )
    return peak


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("data_dir", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--title", required=True)
    p.add_argument("--obs-time", required=True)
    args = p.parse_args()
    pang = p_angle(args.obs_time)
    recs = {lab: load_band(args.data_dir / f"{lab}MHz_tb.npz", pang) for lab in BANDS}
    fig, axes = plt.subplots(1, 4, figsize=(14.8, 3.9), constrained_layout=True)
    peaks = []
    for ax, lab in zip(axes, BANDS):
        peaks.append(show(ax, recs[lab], f"{lab} MHz", ylabel=(ax is axes[0])))
    fig.suptitle(args.title, fontsize=11)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=140, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {args.out}")
    print("peaks MK", [round(x, 3) for x in peaks])
    print("SFU", [round(recs[lab]["sfu"], 3) for lab in BANDS])
    print("F(nu)", [round(recs[lab]["f_nu"], 2) for lab in BANDS])
    print("n", [recs[lab]["n"] for lab in BANDS])
    print(f"P {pang:.3f} deg")


if __name__ == "__main__":
    main()
