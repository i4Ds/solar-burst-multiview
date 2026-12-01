#!/usr/bin/env python3
"""8 December 2015, 03:36–03:41 UT: CASA SuperUniform and P-AIRCARS.

Same four-band brightness-temperature layout as the CASA maps (solar north
up, million K, 1 R_⊙ / 2 R_⊙). P-AIRCARS is Rayleigh–Jeans from Jy/beam
and the restoring beam, one map over the scan.

    python scripts/dec8_casa_vs_paircars.py
"""

from __future__ import annotations

import os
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

OUTDIR = ROOT / "figures" / "quiet2015"
CASA = ROOT / "data" / "quiet2015" / "dec8"
PC_DIR = ROOT / "data" / "quiet2015"
OBS_TIME = Time("2015-12-08T03:39:07")
RSUN = 958.0
FOV = 2500.0
CONTOURS = (0.70, 0.75, 0.80, 0.85, 0.90, 0.95)
K_B, C = 1.380649e-23, 299792458.0
BANDS = (
    ("108", "84-85", 108.0),
    ("162", "125-126", 162.0),
    ("217", "169-170", 217.0),
    ("240", "187-188", 240.0),
)


def p_angle_deg() -> float:
    return float(sun.P(OBS_TIME).to_value("deg"))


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


def casa_tb(lab: str, rotate_deg: float) -> dict:
    z = np.load(CASA / f"{lab}MHz_tb.npz")
    return {
        "tb": rotate_map(z["tb"] / 1e6, rotate_deg),
        "extent": z["extent"],
        "beam_arcsec": (
            float(z["bmaj_deg"]) * 3600.0,
            float(z["bmin_deg"]) * 3600.0,
            float(z["bpa_deg"]),
        ),
        "rotate_deg": rotate_deg,
        "n": int(z["n"]),
        "freq_mhz": float(z["freq_hz"]) / 1e6 if "freq_hz" in z.files else float(lab),
    }


def paircars_tb(pair: str, target_mhz: float) -> dict:
    d = np.load(PC_DIR / f"1133581016_ch{pair}_quiet.npz")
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


def show(ax, rec: dict, vmax: float, *, ylabel: bool, xlabel: bool, title: str | None):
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
        vmax=max(vmax, 1e-6),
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
    if xlabel:
        ax.set_xlabel("Solar X (arcsec)", fontsize=8)
    else:
        ax.set_xticklabels([])
    if ylabel:
        ax.set_ylabel("Solar Y (arcsec)", fontsize=8)
    else:
        ax.set_yticklabels([])
    ax.tick_params(labelsize=8)
    if title:
        ax.set_title(title, fontsize=11)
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
    pang = p_angle_deg()
    rows = []
    for lab, pair, target in BANDS:
        casa = casa_tb(lab, pang)
        pc = paircars_tb(pair, target)
        rows.append((lab, casa, pc))

    OUTDIR.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 4, figsize=(14.8, 3.9), constrained_layout=True)
    for ax, (lab, casa, pc) in zip(axes, rows):
        show(
            ax,
            pc,
            float(np.nanmax(pc["tb"])),
            ylabel=(ax is axes[0]),
            xlabel=True,
            title=f"{lab} MHz",
        )
    fig.suptitle(
        "8 December 2015, 03:36–03:41 UT · P-AIRCARS, one map over the scan, "
        "Rayleigh–Jeans. Each panel scaled to its own peak. Solar north up.",
        fontsize=11,
    )
    path_pc = OUTDIR / "dec8_paircars_mean.png"
    fig.savefig(path_pc, dpi=140, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(2, 4, figsize=(14.8, 7.4))
    for j, (lab, casa, pc) in enumerate(rows):
        vmax = max(float(np.nanmax(casa["tb"])), float(np.nanmax(pc["tb"])))
        show(
            axes[0, j],
            casa,
            vmax,
            ylabel=(j == 0),
            xlabel=False,
            title=f"{lab} MHz" if j == 0 else f"{lab} MHz",
        )
        show(
            axes[1, j],
            pc,
            vmax,
            ylabel=(j == 0),
            xlabel=True,
            title=None,
        )
    axes[0, 0].set_ylabel("CASA SuperUniform\nSolar Y (arcsec)", fontsize=8)
    axes[1, 0].set_ylabel("P-AIRCARS\nSolar Y (arcsec)", fontsize=8)
    fig.suptitle(
        "8 December 2015, 03:36–03:41 UT. Top: CASA SuperUniform, mean of "
        "583 × 0.5 s. Bottom: P-AIRCARS, one map over the scan. "
        "Each column shares a colour scale. Solar north up.",
        fontsize=11,
        y=0.98,
    )
    fig.subplots_adjust(left=0.08, right=0.99, top=0.88, bottom=0.08, wspace=0.06, hspace=0.08)
    path_vs = OUTDIR / "dec8_casa_vs_paircars.png"
    fig.savefig(path_vs, dpi=140, bbox_inches="tight")
    plt.close(fig)

    print(f"wrote {path_pc}")
    print(f"wrote {path_vs}")
    print(f"P {pang:.3f} deg")
    for lab, casa, pc in rows:
        print(
            f"  {lab} MHz  CASA {np.nanmax(casa['tb']):.3f} MK  "
            f"P-AIRCARS {np.nanmax(pc['tb']):.3f} MK ({pc['freq_mhz']:.1f} MHz)"
        )


if __name__ == "__main__":
    main()
