#!/usr/bin/env python3
"""12 July 2014, 04:20-04:24 UT: calibrated CASA maps (Vir A, imaged at the Sun) with AIA 193 Å.

Top row: CASA SuperUniform Mohan mean of 24 x 10 s, Vir A phase-only bandpass, phase
centre at the Sun (MS phase centre), Haslam 1982 at this pointing, one colour scale for
the four bands, solar north up. Bottom row: AIA 193 Å (Fe XII) nearest the scan
midpoint with that band's 50 % (dashed) and 80 % contours.

    python scripts/jul12_aia.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sunpy.visualization.colormaps  # noqa: F401  registers sdoaia193
from matplotlib.patches import Circle, Ellipse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_quiet_casa_mean import BANDS, load_band, p_angle  # noqa: E402
from quiet_paircars_aia import AIA_FOV, CUT_FRAC, FOV, RSUN, ensure_aia193  # noqa: E402
from solarburst.maps import aia_hpc_cutout  # noqa: E402

D = Path("data/quiet2015/jul12/mean_tb_VirA_sunpc")
OUT = Path("figures/quiet2015/jul12_vira_aia.png")
T_MID = "2014-07-12T04:22:00"
T_AIA = "2014-07-12T04:21:30"   # nearest AIA 193 Å frame (04:21:30.84)


def main() -> None:
    pang = p_angle(T_MID)
    recs = [(lab, load_band(D / f"{lab}MHz_tb.npz", pang)) for lab in BANDS]
    vmax = float(np.ceil(max(np.nanmax(r["tb"]) for _, r in recs) * 10.0) / 10.0)
    aia_path = ensure_aia193(T_AIA)
    aia, aia_ext = aia_hpc_cutout(aia_path, fov_arcsec=AIA_FOV)
    pos = aia[np.isfinite(aia) & (aia > 0)]
    lo, hi = np.percentile(pos, [1, 99.7])

    fig, axes = plt.subplots(2, 4, figsize=(17.5, 9.4), constrained_layout=True)
    im = None
    for j, (lab, r) in enumerate(recs):
        tb = r["tb"]
        peak = float(np.nanmax(tb))
        ax = axes[0, j]
        im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower",
                       extent=r["extent"], cmap="jet", vmin=0.0, vmax=vmax, interpolation="nearest")
        ax.contour(tb, levels=[f * peak for f in (0.5, 0.8)], extent=r["extent"], origin="lower",
                   colors="black", linewidths=0.7)
        for k in (1, 2):
            ax.add_patch(Circle((0, 0), k * RSUN, fill=False, color="brown", lw=1.1))
        bmaj, bmin, bpa = r["beam_arcsec"]
        ax.add_patch(Ellipse((-2000, -2000), bmin, bmaj, angle=-bpa + pang,
                             fill=False, color="black", lw=1.0))
        ax.set_xlim(-FOV, FOV)
        ax.set_ylim(-FOV, FOV)
        ax.set_aspect("equal")
        ax.set_title(f"CASA {lab} MHz ({r['n']} of 24 frames)", fontsize=11)
        ax.text(0.03, 0.97, f"peak {peak:.2f} MK", transform=ax.transAxes, va="top",
                fontsize=9, color="white",
                bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.5, lw=0))

        ax = axes[1, j]
        ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=aia_ext, cmap="sdoaia193",
                  norm=matplotlib.colors.PowerNorm(0.35, lo, hi))
        ax.contour(tb, levels=[0.5 * peak], extent=r["extent"], origin="lower",
                   colors="white", linewidths=0.9, linestyles="dashed")
        ax.contour(tb, levels=[0.8 * peak], extent=r["extent"], origin="lower",
                   colors="cyan", linewidths=1.1)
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
    s = aia_path.stem
    fig.suptitle(
        "12 July 2014, 04:20–04:24 UT. CASA SuperUniform, Mohan mean of 24 × 10 s, Vir A phase-only "
        "bandpass (+5.4 h), phase centre at the Sun, Haslam 1982 at this pointing.\n"
        f"AIA 193 Å at {s[16:18]}:{s[18:20]}:{s[20:22]} UT. Contours at 50 % (dashed) and 80 % "
        "of each band's peak. Solar north up.", fontsize=11)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=120)
    print(f"wrote {OUT}  (AIA {aia_path.name})")
    for lab, r in recs:
        print(f"  {lab} MHz: peak {np.nanmax(r['tb']):.2f} MK, S_sun {r['sfu']:.2f} sfu, n {r['n']}")


if __name__ == "__main__":
    main()
