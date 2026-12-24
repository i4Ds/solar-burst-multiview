#!/usr/bin/env python3
"""4 December 2015: one 10 s full-Stokes P-AIRCARS image per coarse channel (24 bands,
1.28 MHz each), at 03:52:26.5–36.5 UT around AIA 193 Å 03:52:29.84 UT.

Figures (figures/quiet2015/dec4_aia24/):
  dec4_aia24_I.png      5 x 5: AIA 193 Å with every band's 50 % contour (coloured by
                        frequency), then the 24 Stokes I maps, jet 0–1.4 MK like
                        dec4_paircars_aia.png (Rayleigh–Jeans T_B with each band's beam,
                        blank below 12 % of the peak, contours at 50 / 80 %).
  dec4_aia24_{Q,U,V}.png  5 x 5: Q, U or V in % of that band's Stokes I peak, coolwarm
                        +-3 %, with the Stokes I 50 % contour; panel 1 the DR / leakage
                        spectrum.
  dec4_aia24_spectrum.png  peak T_B, DR and peak |Q|,|U|,|V| / I against frequency.

    python scripts/dec4_aia24.py           # with polarisation self-cal (gallery until 12 Dec 2026)
    python scripts/dec4_aia24.py --nopol   # Stokes I without polarisation self-cal (run of 11-12 Dec 2026):
        dec4_aia24_nopol_I.png (same layout as dec4_aia24_I.png) and dec4_aia24_nopol_spectrum.png
        (peak T_B and flux within 2 R☉, with and without polarisation self-cal). Input
        data/quiet2015/dec4_aia24_nopol/dec4_<freq>.npz (scripts/calculon/dec4_aia24/nopol_post.sh).
Input: data/quiet2015/dec4_aia24/dec4_<freq>.npz (scripts/calculon/paircars_iquv/iquv_crop.py),
       scripts/calculon/dec4_aia24/dr_aia24.tsv (dr_iquv.py).
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Ellipse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quiet_paircars_aia import AIA_FOV, CUT_FRAC, FOV, RSUN, ensure_aia193  # noqa: E402

from solarburst.config import REPO_ROOT  # noqa: E402
from solarburst.maps import aia_hpc_cutout, beam_solid_angle_sr  # noqa: E402

NOPOL = "--nopol" in sys.argv
SRC_POL = REPO_ROOT / "data" / "quiet2015" / "dec4_aia24"
SRC = REPO_ROOT / "data" / "quiet2015" / ("dec4_aia24_nopol" if NOPOL else "dec4_aia24")
STEM = "dec4_aia24_nopol" if NOPOL else "dec4_aia24"
OUT = REPO_ROOT / "figures" / "quiet2015" / "dec4_aia24"
DR_TSV = REPO_ROOT / "scripts" / "calculon" / "dec4_aia24" / "dr_aia24.tsv"
AIA_TIME = "2015-12-04T03:52:27"
VMAX_MK = 1.4
PCT = 3.0
K_B, C = 1.380649e-23, 299792458.0
TITLE = ("4 December 2015, 03:52:26.5–03:52:36.5 UT (10 s). P-AIRCARS full Stokes with polcal, "
         "one image per 1.28 MHz coarse channel, Briggs 0")
if NOPOL:
    TITLE = ("4 December 2015, 03:52:26.5–03:52:36.5 UT (10 s). P-AIRCARS Stokes I, Cen A + intensity "
             "self-cal, no polarisation self-cal, one image per 1.28 MHz coarse channel, Briggs 0")


def load(src=None) -> list[dict]:
    recs = []
    for f in sorted((src or SRC).glob("dec4_*.npz"), key=lambda p: float(p.stem.split("_")[1])):
        z = np.load(f)
        d = z["data"][0].astype(np.float64)  # (4, y, x) Jy/beam
        bmaj, bmin, bpa = (float(x) for x in z["beams"][0])
        nu = float(z["freq_mhz"]) * 1e6
        omega = beam_solid_angle_sr(bmaj / 3600.0, bmin / 3600.0)
        tb = d[0] * 1e-26 * C**2 / (2.0 * K_B * nu**2 * omega) / 1e6
        recs.append({"f": nu / 1e6, "d": d, "tb": tb, "ext": np.asarray(z["extent"]),
                     "beam": (bmaj, bmin, bpa), "time": str(z["times"][0])})
    return recs


def frame(ax, r) -> None:
    for k in (1, 2):
        ax.add_patch(Circle((0, 0), k * RSUN, fill=False, color="brown", lw=0.9))
    bmaj, bmin, bpa = r["beam"]
    ax.add_patch(Ellipse((-2000, -2000), bmin, bmaj, angle=-bpa, fill=False, color="black", lw=0.9))
    ax.set_xlim(-FOV, FOV)
    ax.set_ylim(-FOV, FOV)
    ax.set_aspect("equal")
    ax.tick_params(labelsize=7)


def aia_panel(ax, recs) -> None:
    path = ensure_aia193(AIA_TIME)
    aia, ext = aia_hpc_cutout(path, fov_arcsec=AIA_FOV)
    pos = aia[np.isfinite(aia) & (aia > 0)]
    lo, hi = np.percentile(pos, [1, 99.7])
    ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=ext, cmap="sdoaia193",
              norm=matplotlib.colors.PowerNorm(0.35, lo, hi))
    cmap = plt.get_cmap("viridis")
    fs = np.array([r["f"] for r in recs])
    for r in recs:
        c = cmap((r["f"] - fs.min()) / (fs.max() - fs.min()))
        ax.contour(r["tb"], levels=[0.5 * np.nanmax(r["tb"])], extent=r["ext"], origin="lower",
                   colors=[c], linewidths=0.8)
    ax.set_xlim(-AIA_FOV, AIA_FOV)
    ax.set_ylim(-AIA_FOV, AIA_FOV)
    ax.set_aspect("equal")
    ax.tick_params(labelsize=7)
    ax.set_title("AIA 193 Å 03:52:30 + 50 % contours", fontsize=9)
    sm = matplotlib.cm.ScalarMappable(cmap=cmap, norm=matplotlib.colors.Normalize(fs.min(), fs.max()))
    cb = plt.colorbar(sm, ax=ax, shrink=0.8, pad=0.02)
    cb.set_label("contour frequency (MHz)", fontsize=7)
    cb.ax.tick_params(labelsize=7)


def mosaic_I(recs) -> Path:
    fig, axes = plt.subplots(5, 5, figsize=(17, 17.6), constrained_layout=True)
    aia_panel(axes.flat[0], recs)
    im = None
    for ax, r in zip(axes.flat[1:], recs):
        tb = r["tb"]
        peak = float(np.nanmax(tb))
        im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower", extent=r["ext"],
                       cmap="jet", vmin=0.0, vmax=VMAX_MK, interpolation="nearest")
        ax.contour(tb, levels=[f * peak for f in (0.5, 0.8)], extent=r["ext"], origin="lower",
                   colors="black", linewidths=0.6)
        frame(ax, r)
        ax.set_title(f"{r['f']:.2f} MHz", fontsize=10)
        ax.text(0.03, 0.97, f"peak {peak:.2f} MK", transform=ax.transAxes, va="top", fontsize=8,
                color="white", bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.5, lw=0))
    for ax in axes.flat[1 + len(recs):]:
        ax.axis("off")
    cb = fig.colorbar(im, ax=axes[1:, :], fraction=0.015, pad=0.01)
    cb.set_label("Stokes I brightness temperature (MK)")
    fig.suptitle(TITLE + ".\nStokes I, Rayleigh–Jeans T_B with each band's beam, 0–1.4 MK; "
                 "contours at 50 % and 80 % of each band's peak; circles at 1 and 2 R☉. Axes in arcsec.",
                 fontsize=12)
    out = OUT / f"{STEM}_I.png"
    fig.savefig(out, dpi=90)
    plt.close(fig)
    return out


def spectrum(ax, recs, dr, legend=True) -> None:
    f = dr["freq_mhz"]
    ax.plot(f, dr["dr"], "o-", color="black", ms=3, lw=1, label="Stokes I DR")
    ax.set_ylabel("dynamic range", fontsize=8)
    ax.set_xlabel("frequency (MHz)", fontsize=8)
    ax.tick_params(labelsize=7)
    ax2 = ax.twinx()
    for k, c in (("q_frac", "tab:blue"), ("u_frac", "tab:green"), ("v_frac", "tab:red")):
        ax2.plot(f, 100 * dr[k], "s--", color=c, ms=2.5, lw=0.8, label=f"|{k[0].upper()}| / I")
    ax2.set_ylabel("peak |X| / peak I (%)", fontsize=8)
    ax2.tick_params(labelsize=7)
    if legend:
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, fontsize=7, loc="upper left")


def mosaic_pol(recs, dr, s: int, name: str) -> Path:
    fig, axes = plt.subplots(5, 5, figsize=(17, 17.6), constrained_layout=True)
    spectrum(axes.flat[0], recs, dr)
    axes.flat[0].set_title("DR and leakage per band", fontsize=9)
    im = None
    for ax, r in zip(axes.flat[1:], recs):
        ipk = float(np.nanmax(r["d"][0]))
        x = 100.0 * r["d"][s] / ipk
        im = ax.imshow(x, origin="lower", extent=r["ext"], cmap="coolwarm", vmin=-PCT, vmax=PCT,
                       interpolation="nearest")
        ax.contour(r["d"][0], levels=[0.5 * ipk], extent=r["ext"], origin="lower", colors="black",
                   linewidths=0.6)
        frame(ax, r)
        ax.set_title(f"{r['f']:.2f} MHz", fontsize=10)
        lo, hi = np.nanmin(x), np.nanmax(x)
        ax.text(0.03, 0.97, f"{lo:+.1f} … {hi:+.1f} %", transform=ax.transAxes, va="top",
                fontsize=8, color="white",
                bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.5, lw=0))
    cb = fig.colorbar(im, ax=axes[1:, :], fraction=0.015, pad=0.01)
    cb.set_label(f"Stokes {name} / peak Stokes I (%)")
    fig.suptitle(TITLE + f".\nStokes {name} in % of that band's Stokes I peak, ±{PCT:.0f} %; "
                 "black: Stokes I 50 % contour; label: min … max in the field.", fontsize=12)
    out = OUT / f"dec4_aia24_{name}.png"
    fig.savefig(out, dpi=90)
    plt.close(fig)
    return out


def spectrum_fig(recs, dr) -> Path:
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 4.6), constrained_layout=True)
    a.plot([r["f"] for r in recs], [np.nanmax(r["tb"]) for r in recs], "o-", color="tab:orange")
    a.set_xlabel("frequency (MHz)")
    a.set_ylabel("Stokes I peak T_B (MK)")
    a.set_title("Peak brightness temperature")
    a.grid(alpha=0.3)
    spectrum(b, recs, dr)
    b.set_title("Dynamic range and polarisation leakage")
    fig.suptitle("4 December 2015, 03:52:26.5 UT, 10 s, 24 coarse channels (P-AIRCARS IQUV)")
    out = OUT / "dec4_aia24_spectrum.png"
    fig.savefig(out, dpi=110)
    plt.close(fig)
    return out


def flux_kjy(r) -> float:
    """Stokes I within 2 R☉ in kJy (Jy/beam summed over pixels / pixels per beam)."""
    ny, nx = r["d"][0].shape
    x0, x1, y0, y1 = r["ext"]
    px = (x1 - x0) / nx
    x = x0 + (np.arange(nx) + 0.5) * px
    y = y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny
    rr = np.hypot(*np.meshgrid(x, y))
    bmaj, bmin, _ = r["beam"]
    bpix = np.pi * bmaj * bmin / (4 * np.log(2)) / px**2
    return float(np.nansum(r["d"][0][rr < 2 * RSUN]) / bpix / 1e3)


def nopol_spectrum_fig(recs, pol) -> Path:
    f = [r["f"] for r in recs]
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 4.6), constrained_layout=True)
    a.plot(f, [np.nanmax(r["tb"]) for r in pol], "s--", color="0.55", label="with polarisation self-cal")
    a.plot(f, [np.nanmax(r["tb"]) for r in recs], "o-", color="tab:orange", label="without (Cen A + intensity self-cal)")
    a.set_xlabel("frequency (MHz)"); a.set_ylabel("Stokes I peak T_B (MK)"); a.set_title("Peak brightness temperature")
    a.grid(alpha=0.3); a.legend(fontsize=8)
    b.plot(f, [flux_kjy(p) / flux_kjy(r) for p, r in zip(pol, recs)], "o-", color="black")
    b.axhline(1, color="0.5", lw=0.7)
    b.set_xlabel("frequency (MHz)"); b.set_ylabel("with / without"); b.set_title("Flux within 2 R☉: with / without polarisation self-cal")
    b.grid(alpha=0.3)
    fig.suptitle("4 December 2015, 03:52:26.5 UT, 10 s, 24 coarse channels (P-AIRCARS Stokes I)")
    out = OUT / f"{STEM}_spectrum.png"
    fig.savefig(out, dpi=110)
    plt.close(fig)
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    recs = load()
    if NOPOL:
        pol = load(SRC_POL)
        assert len(recs) == 24 == len(pol) and all(abs(a["f"] - b["f"]) < 0.01 for a, b in zip(recs, pol))
        for p in (mosaic_I(recs), nopol_spectrum_fig(recs, pol)):
            print(f"wrote {p} ({p.stat().st_size / 1e6:.1f} MB)")
        for r in recs:
            print(f"{r['f']:7.2f} MHz  peak {np.nanmax(r['tb']):.3f} MK  flux {flux_kjy(r):6.2f} kJy  beam {r['beam'][0]:.0f}x{r['beam'][1]:.0f}")
        return 0
    dr = np.genfromtxt(DR_TSV, names=True, delimiter="\t", skip_header=1)
    assert len(recs) == 24 == len(dr), (len(recs), len(dr))
    for p in (mosaic_I(recs), *(mosaic_pol(recs, dr, s, n) for s, n in ((1, "Q"), (2, "U"), (3, "V"))),
              spectrum_fig(recs, dr)):
        print(f"wrote {p} ({p.stat().st_size / 1e6:.1f} MB)")
    for r in recs:
        print(f"{r['f']:7.2f} MHz  peak {np.nanmax(r['tb']):.2f} MK  beam {r['beam'][0]:.0f}x{r['beam'][1]:.0f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
