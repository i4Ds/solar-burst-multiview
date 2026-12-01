#!/usr/bin/env python3
"""1 December 2015, 03:48–03:53 UT: CASA remake against P-AIRCARS, with AIA 193 Å.

Rows 108 / 162 / 217 / 240 MHz. Columns:
  CASA SuperUniform 0.5 s frames, Cen A 1132966928 phase-only bandpass solved
  against the GGSM sky model (scripts/calculon/cena_model) and applied (CORRECTED_DATA), Mohan 5σ, Haslam 1982 at this pointing, mean T_B;
  P-AIRCARS, one 280 s map (Rayleigh–Jeans);
  AIA 193 Å with the CASA 50 % (dashed) and 80 % contours.
Each radio panel has its own colour scale (its own peak).

    python scripts/dec1_casa_vs_paircars.py [CASA_DIR]
    python scripts/dec1_casa_vs_paircars.py --highlight   # 3 x 4 landscape, both contours on AIA

CASA_DIR defaults to data/quiet2015/dec1_model (mean_tb_model from calculon,
/scratch/$USER/mwa/quiet_noon/1132976944/mean_tb_model). data/quiet2015/dec1_cal holds the
earlier point-model bandpass maps (offset ~200" south).
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sunpy.visualization.colormaps  # noqa: F401
from astropy.time import Time
from matplotlib.colors import PowerNorm
from matplotlib.patches import Circle, Ellipse
from scipy.ndimage import rotate
from sunpy.coordinates import sun

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quiet_paircars_aia import BANDS, DATA, OUTDIR, ensure_aia193, load_paircars  # noqa: E402
from solarburst.maps import aia_hpc_cutout  # noqa: E402

OBSID = "1132976944"
TITLE = "1 December 2015, 03:48–03:53 UT"
AIA_TIME = "2015-12-01T03:51:15"
RSUN, FOV, AIA_FOV = 958.0, 2500.0, 1400.0
CUT_FRAC = 0.12


def load_casa(path: Path, pang: float) -> dict:
    z = np.load(path)
    tb = np.nan_to_num(np.asarray(z["tb"], dtype=np.float64) / 1e6)
    tb = rotate(tb, pang, reshape=False, order=1, cval=0.0)  # celestial -> solar north
    return {
        "tb": tb,
        "extent": np.asarray(z["extent"], dtype=np.float64),
        "beam": (float(z["bmaj_deg"]) * 3600, float(z["bmin_deg"]) * 3600, float(z["bpa_deg"]) + pang),
        "n": int(z["n"]),
        "f_nu": float(z["f_nu_mean"]),
        "s_sfu": float(z["s_odot_jy"]) / 1e4,
    }


def radio(ax, tb, extent, beam, title=None):
    peak = float(np.nanmax(tb))
    im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower", extent=extent,
                   cmap="jet", vmin=0, vmax=peak, interpolation="nearest")
    ax.contour(tb, levels=[0.5 * peak, 0.8 * peak], extent=extent, origin="lower",
               colors="black", linewidths=0.7)
    for r in (1, 2):
        ax.add_patch(Circle((0, 0), r * RSUN, fill=False, color="brown", lw=1.1))
    ax.add_patch(Ellipse((-2000, -2000), beam[1], beam[0], angle=-beam[2], fill=False, lw=1.0))
    ax.set_xlim(-FOV, FOV)
    ax.set_ylim(-FOV, FOV)
    ax.set_aspect("equal")
    ax.text(0.03, 0.97, f"{peak:.2f} MK", transform=ax.transAxes, va="top", fontsize=9,
            color="white", bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.5, lw=0))
    if title:
        ax.set_title(title, fontsize=11)
    return im, peak


def highlight(casa_dir: Path, pang: float, aia, aia_ext, lo, hi) -> Path:
    """Columns are bands; rows CASA, P-AIRCARS, AIA 193 with both 80 % contours."""
    fig, axes = plt.subplots(3, 4, figsize=(17.0, 12.6), constrained_layout=True)
    for j, (lab, pair, tgt) in enumerate(BANDS):
        c = load_casa(casa_dir / f"{lab}MHz_tb.npz", pang)
        p = load_paircars(DATA / f"{OBSID}_ch{pair}_quiet.npz", tgt)
        for r, (d, name) in enumerate(((c, "CASA"), (p, "P-AIRCARS"))):
            im, pk = radio(axes[r, j], d["tb"], d["extent"], d["beam"])
            fig.colorbar(im, ax=axes[r, j], fraction=0.046, pad=0.02, label="million K")
            if j == 0:
                axes[r, j].set_ylabel(f"{name}\nSolar Y (arcsec)", fontsize=11)
        axes[0, j].set_title(f"{lab} MHz", fontsize=13)
        ax = axes[2, j]
        ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=aia_ext, cmap="sdoaia193",
                  norm=PowerNorm(0.35, lo, hi))
        for d, col in ((c, "cyan"), (p, "magenta")):
            ax.contour(d["tb"], levels=[0.8 * np.nanmax(d["tb"])], extent=d["extent"],
                       origin="lower", colors=col, linewidths=1.3)
        ax.set_xlim(-AIA_FOV, AIA_FOV)
        ax.set_ylim(-AIA_FOV, AIA_FOV)
        ax.set_aspect("equal")
        ax.set_xlabel("Solar X (arcsec)")
        if j == 0:
            ax.set_ylabel("SDO/AIA 193 Å\nSolar Y (arcsec)", fontsize=11)
    fig.suptitle(f"Quiet Sun, {TITLE}: two pipelines, four frequencies. Bottom: 80 % contours, "
                 "CASA (cyan) and P-AIRCARS (magenta).", fontsize=13)
    out = OUTDIR / "dec1_quiet_sun_highlight.png"
    fig.savefig(out, dpi=100)
    print(f"wrote {out}")
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--highlight"]
    casa_dir = Path(args[0]) if args else DATA / "dec1_model"
    pang = float(sun.P(Time(AIA_TIME)).to_value("deg"))
    aia_path = ensure_aia193(AIA_TIME)
    aia, aia_ext = aia_hpc_cutout(aia_path, fov_arcsec=AIA_FOV)
    pos = aia[np.isfinite(aia) & (aia > 0)]
    lo, hi = np.percentile(pos, [1, 99.7])
    if "--highlight" in sys.argv:
        highlight(casa_dir, pang, aia, aia_ext, lo, hi)
        return 0

    fig, axes = plt.subplots(4, 3, figsize=(12.5, 16.5), constrained_layout=True)
    for i, (lab, pair, tgt) in enumerate(BANDS):
        c = load_casa(casa_dir / f"{lab}MHz_tb.npz", pang)
        p = load_paircars(DATA / f"{OBSID}_ch{pair}_quiet.npz", tgt)
        im, cpk = radio(axes[i, 0], c["tb"], c["extent"], c["beam"],
                        "CASA SuperUniform, Cen A bandpass (sky model)" if i == 0 else None)
        fig.colorbar(im, ax=axes[i, 0], fraction=0.046, pad=0.02, label="MK")
        im, ppk = radio(axes[i, 1], p["tb"], p["extent"], p["beam"],
                        "P-AIRCARS, one 280 s map" if i == 0 else None)
        fig.colorbar(im, ax=axes[i, 1], fraction=0.046, pad=0.02, label="MK")
        ax = axes[i, 2]
        ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=aia_ext, cmap="sdoaia193",
                  norm=PowerNorm(0.35, lo, hi))
        ax.contour(c["tb"], levels=[0.5 * cpk], extent=c["extent"], origin="lower",
                   colors="white", linewidths=0.9, linestyles="dashed")
        ax.contour(c["tb"], levels=[0.8 * cpk], extent=c["extent"], origin="lower",
                   colors="cyan", linewidths=1.1)
        ax.set_xlim(-AIA_FOV, AIA_FOV)
        ax.set_ylim(-AIA_FOV, AIA_FOV)
        ax.set_aspect("equal")
        if i == 0:
            ax.set_title("AIA 193 Å + CASA contours", fontsize=11)
        axes[i, 0].set_ylabel(f"{lab} MHz\nSolar Y (arcsec)", fontsize=10)
        print(f"{lab} MHz  CASA peak {cpk:.3f} MK (n={c['n']}, F={c['f_nu']:.1f}, "
              f"S={c['s_sfu']:.2f} sfu)  P-AIRCARS {ppk:.3f} MK")
    for ax in axes[3]:
        ax.set_xlabel("Solar X (arcsec)")
    fig.suptitle(f"{TITLE}. CASA rotated by {pang:+.1f}° (P-angle) to solar north. "
                 f"AIA 193 Å at {aia_path.stem[16:18]}:{aia_path.stem[18:20]}:{aia_path.stem[20:22]} UT.\n"
                 "Each panel on its own scale; contours at 50 % and 80 % of its peak.", fontsize=10.5)
    out = OUTDIR / "dec1_casa_vs_paircars.png"
    fig.savefig(out, dpi=110)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
