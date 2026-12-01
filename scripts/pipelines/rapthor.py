#!/usr/bin/env python3
"""Rapthor quiet-Sun column, compared with P-AIRCARS on the same data.

Calibration: P-AIRCARS calibrated MS without self-cal (3C444 applied), then rapthor
(rapthor-mwa image) phase-only self-cal in one direction, three cycles
(configs/rapthor/). Imaging: WSClean inside rapthor, 40 arcsec cells, Briggs 0,
multiscale, MWA primary beam; one 2 deg sector on the Sun. Flux: the same 3C444
scale as P-AIRCARS, so the comparison isolates the self-cal step. Brightness
temperature: Rayleigh–Jeans with the restoring beam in the FITS header.

Launch on calculon: scripts/calculon/rapthor-quiet.sbatch. Images are copied to
data/quiet2015/rapthor/<run>/image_<cycle>/field-MFS-image-pb.fits.fz.

    python scripts/pipelines/rapthor.py [--run 1133149192_ch84_A] [--out PNG]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sunpy.visualization.colormaps  # noqa: F401  registers sdoaia193
from astropy.io import fits
from matplotlib.patches import Circle, Ellipse

from solarburst.config import REPO_ROOT
from solarburst.maps import aia_hpc_cutout, beam_solid_angle_sr, radec_to_hpc

DATA = REPO_ROOT / "data" / "quiet2015"
OUTDIR = REPO_ROOT / "figures" / "quiet2015"
RSUN, FOV, AIA_FOV = 973.0, 2500.0, 1400.0
CUT_FRAC = 0.12
K_B, C = 1.380649e-23, 299792458.0
OBS_TIME = "3 December 2015, 03:39–03:44 UT"
AIA = DATA / "aia" / "aia193_20151203T034204.fits"


def rj_mk(jybeam, nu_hz: float, bmaj_arcsec: float, bmin_arcsec: float):
    omega = beam_solid_angle_sr(bmaj_arcsec / 3600.0, bmin_arcsec / 3600.0)
    return np.asarray(jybeam) * 1e-26 * C**2 / (2.0 * K_B * nu_hz**2 * omega) / 1e6


def disc_flux_jy(jybeam, extent, bmaj_arcsec, bmin_arcsec, radius=2 * RSUN) -> float:
    """Sum of Jy/beam within `radius` of disc centre, divided by pixels per beam."""
    ny, nx = jybeam.shape
    cx = (extent[1] - extent[0]) / nx
    cy = (extent[3] - extent[2]) / ny
    x = extent[0] + (np.arange(nx) + 0.5) * cx
    y = extent[2] + (np.arange(ny) + 0.5) * cy
    xx, yy = np.meshgrid(x, y)
    inside = (np.hypot(xx, yy) <= radius) & np.isfinite(jybeam)
    beam_pix = np.pi * bmaj_arcsec * bmin_arcsec / (4 * np.log(2)) / (cx * cy)
    return float(np.sum(jybeam[inside]) / beam_pix)


def load_rapthor(run: str, cycle: int) -> dict:
    path = DATA / "rapthor" / run / f"image_{cycle}" / "field-MFS-image-pb.fits.fz"
    with fits.open(path) as hdul:
        hdu = next(h for h in hdul if h.data is not None)
        data = np.squeeze(np.asarray(hdu.data, dtype=np.float64))
        header = hdu.header.copy()
    hpc, extent = radec_to_hpc(data, header, fov_arcsec=FOV + 100.0)
    bmaj, bmin, bpa = (float(header[k]) * (3600.0 if k != "BPA" else 1.0)
                       for k in ("BMAJ", "BMIN", "BPA"))
    nu = float(header["CRVAL3"])
    return {"label": f"rapthor A, cycle {cycle}", "jybeam": hpc, "extent": extent,
            "beam": (bmaj, bmin, bpa), "freq_mhz": nu / 1e6,
            "tb": rj_mk(hpc, nu, bmaj, bmin)}


def load_paircars(name: str, label: str, target_mhz: float = 107.5) -> dict:
    z = np.load(DATA / f"{name}.npz")
    freqs = np.asarray(z["freqs"], dtype=np.float64)
    chan = int(np.argmin(np.abs(freqs - target_mhz)))
    img = np.nanmean(np.asarray(z["data"], dtype=np.float64)[:, chan], axis=0)
    bmaj, bmin, bpa = (float(x) for x in z["beams"][chan][:3])
    nu = float(freqs[chan]) * 1e6
    return {"label": label, "jybeam": img, "extent": np.asarray(z["extent"], float),
            "beam": (bmaj, bmin, bpa), "freq_mhz": nu / 1e6,
            "tb": rj_mk(img, nu, bmaj, bmin)}


def plot(run: str, out: Path) -> Path:
    recs = [
        load_paircars("1133149192_ch84-85_noself_noself", "P-AIRCARS, no self-cal"),
        load_paircars("1133149192_ch84-85_quiet", "P-AIRCARS, self-cal"),
        load_rapthor(run, 1),
        load_rapthor(run, 3),
    ]
    vmax = float(np.ceil(max(np.nanmax(r["tb"]) for r in recs) * 10.0) / 10.0)
    aia, aia_ext = aia_hpc_cutout(AIA, fov_arcsec=AIA_FOV)
    pos = aia[np.isfinite(aia) & (aia > 0)]
    lo, hi = np.percentile(pos, [1, 99.7])

    fig, axes = plt.subplots(2, len(recs), figsize=(4.4 * len(recs), 9.4),
                             constrained_layout=True)
    im = None
    for j, r in enumerate(recs):
        tb, ext = r["tb"], r["extent"]
        peak = float(np.nanmax(tb))
        flux = disc_flux_jy(r["jybeam"], ext, *r["beam"][:2])
        r["peak"], r["flux"] = peak, flux
        ax = axes[0, j]
        im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower",
                       extent=ext, cmap="jet", vmin=0.0, vmax=vmax, interpolation="nearest")
        ax.contour(tb, levels=[f * peak for f in (0.70, 0.75, 0.80, 0.85, 0.90, 0.95)],
                   extent=ext, origin="lower", colors="black", linewidths=0.6)
        for k in (1, 2):
            ax.add_patch(Circle((0, 0), k * RSUN, fill=False, color="brown", lw=1.1))
        bmaj, bmin, bpa = r["beam"]
        ax.add_patch(Ellipse((-2000, -2000), bmin, bmaj, angle=-bpa,
                             fill=False, color="black", lw=1.0))
        ax.set_xlim(-FOV, FOV)
        ax.set_ylim(-FOV, FOV)
        ax.set_aspect("equal")
        ax.set_title(f"{r['label']}\n{r['freq_mhz']:.2f} MHz", fontsize=10)
        ax.text(0.03, 0.97, f"peak {peak:.2f} MK\n{flux / 1e3:.1f} kJy within 2 R☉",
                transform=ax.transAxes, va="top", fontsize=9, color="white",
                bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.5, lw=0))

        ax = axes[1, j]
        ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=aia_ext, cmap="sdoaia193",
                  norm=matplotlib.colors.PowerNorm(0.35, lo, hi))
        ax.contour(tb, levels=[0.5 * peak], extent=ext, origin="lower", colors="white",
                   linewidths=0.9, linestyles="dashed")
        ax.contour(tb, levels=[0.8 * peak], extent=ext, origin="lower", colors="cyan",
                   linewidths=1.1)
        ax.add_patch(Circle((0, 0), RSUN, fill=False, color="white", lw=0.6, alpha=0.6))
        ax.set_xlim(-AIA_FOV, AIA_FOV)
        ax.set_ylim(-AIA_FOV, AIA_FOV)
        ax.set_aspect("equal")
        ax.set_title("AIA 193 Å + 50 % (dashed) / 80 % contours", fontsize=10)
        ax.set_xlabel("Solar X (arcsec)", fontsize=9)
    axes[0, 0].set_ylabel("Solar Y (arcsec)", fontsize=9)
    axes[1, 0].set_ylabel("Solar Y (arcsec)", fontsize=9)
    fig.colorbar(im, ax=axes[0, :], shrink=0.8, label="T_B (MK), Rayleigh–Jeans")
    fig.suptitle(f"{OBS_TIME}  ·  108 MHz band  ·  3C444 flux scale  ·  "
                 "time mean over the scan  ·  solar north up", fontsize=12)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")
    for r in recs:
        print(f"  {r['label']:26s} {r['freq_mhz']:.2f} MHz  peak {r['peak']:.3f} MK  "
              f"disc {r['flux']:.0f} Jy  beam {r['beam'][0]:.0f}″×{r['beam'][1]:.0f}″")
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", default="1133149192_ch84_A")
    p.add_argument("--out", type=Path, default=None)
    a = p.parse_args(argv)
    plot(a.run, a.out or OUTDIR / f"rapthor_{a.run}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
