#!/usr/bin/env python3
"""P-AIRCARS full-Stokes 10 s frames as a 2 x 2 I / Q / U / V GIF per frequency.

Stokes I in the colour table of dec*_paircars_aia.png: Rayleigh–Jeans T_B (MK) with each
frame's restoring beam, jet 0–1.4 MK, blank below 12 % of the frame peak, contours at 50 %
and 80 %, circles at 1 and 2 R_sun. Q, U, V in Jy/beam, coolwarm, one symmetric scale per
Stokes parameter for all frames. Solar north up (P-AIRCARS HPC FITS).

    python scripts/quiet_iquv_gif.py dec4
Input:  data/quiet2015/<tag>_iquv/<tag>_<freq>.npz (scripts/calculon/paircars_iquv/iquv_crop.py)
Output: figures/quiet2015/<tag>_iquv/<tag>_iquv_<freq>.gif (+ first frame as .png)
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Ellipse
from PIL import Image

from solarburst.config import REPO_ROOT
from solarburst.maps import beam_solid_angle_sr

RSUN = 958.0
CUT_FRAC = 0.12
VMAX_MK = 1.4
K_B, C = 1.380649e-23, 299792458.0


def tb_mk(jy: np.ndarray, nu_hz: float, bmaj: float, bmin: float) -> np.ndarray:
    omega = beam_solid_angle_sr(bmaj / 3600.0, bmin / 3600.0)
    return jy * 1e-26 * C**2 / (2.0 * K_B * nu_hz**2 * omega) / 1e6


def frame(z, k: int, lims: dict, tag: str) -> Image.Image:
    d, ext = z["data"][k].astype(np.float64), z["extent"]
    bmaj, bmin, bpa = (float(x) for x in z["beams"][k])
    nu = float(z["freq_mhz"]) * 1e6
    fig, axes = plt.subplots(2, 2, figsize=(11.0, 10.0), constrained_layout=True)
    t = str(z["times"][k]).replace("T", " ")
    fig.suptitle(f"{t} UT  P-AIRCARS {float(z['freq_mhz']):.2f} MHz, 10 s",
                 fontsize=13)
    for s, (ax, name) in enumerate(zip(axes.flat, "IQUV")):
        if s == 0:
            tb = tb_mk(d[0], nu, bmaj, bmin)
            peak = float(np.nanmax(tb))
            im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower", extent=ext,
                           cmap="jet", vmin=0.0, vmax=VMAX_MK, interpolation="nearest")
            ax.contour(tb, levels=[f * peak for f in (0.5, 0.8)], extent=ext, origin="lower",
                       colors="black", linewidths=0.7)
            ax.text(0.03, 0.96, f"peak {peak:.2f} MK", transform=ax.transAxes, va="top",
                    fontsize=9, color="white", bbox=dict(fc="0.35", ec="none", pad=1.5))
            fig.colorbar(im, ax=ax, shrink=0.85, label="brightness temperature (MK)")
        else:
            v = lims[name]
            im = ax.imshow(d[s], origin="lower", extent=ext, cmap="coolwarm", vmin=-v, vmax=v,
                           interpolation="nearest")
            fig.colorbar(im, ax=ax, shrink=0.85, label="Jy/beam")
        for r in (1, 2):
            ax.add_patch(Circle((0, 0), r * RSUN, fill=False, color="brown", lw=1.1))
        ax.add_patch(Ellipse((-2000, -2000), bmin, bmaj, angle=-bpa, fill=False, color="black", lw=1.0))
        ax.set_title(f"Stokes {name}")
        ax.set_xlim(ext[0], ext[1])
        ax.set_ylim(ext[2], ext[3])
        ax.set_aspect("equal")
        ax.set_xlabel("Solar X (arcsec)")
        ax.set_ylabel("Solar Y (arcsec)")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=80)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    args = ap.parse_args()
    src = REPO_ROOT / "data" / "quiet2015" / f"{args.tag}_iquv"
    out = REPO_ROOT / "figures" / "quiet2015" / f"{args.tag}_iquv"
    out.mkdir(parents=True, exist_ok=True)
    for npz in sorted(src.glob(f"{args.tag}_*.npz")):
        z = np.load(npz)
        freq = npz.stem.split("_", 1)[1]
        lims = {n: float(np.nanpercentile(np.abs(z["data"][:, s]), 99.9)) for s, n in enumerate("IQUV") if s}
        frames = [frame(z, k, lims, args.tag) for k in range(len(z["times"]))]
        frames[0].save(out / f"{args.tag}_iquv_{freq}.png")
        pal = [f.quantize(colors=256, method=Image.Quantize.MEDIANCUT) for f in frames]
        gif = out / f"{args.tag}_iquv_{freq}.gif"
        pal[0].save(gif, save_all=True, append_images=pal[1:], duration=400, loop=0, optimize=True)
        print(f"{gif.name}: {len(frames)} frames, {gif.stat().st_size / 1e6:.1f} MB, "
              f"Q/U/V scale ±{lims['Q']:.1f} / {lims['U']:.1f} / {lims['V']:.1f} Jy/beam")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
