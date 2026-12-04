#!/usr/bin/env python3
"""P-AIRCARS 10 s Stokes I movie per channel, in the colour table of dec*_paircars_aia.png:
Rayleigh–Jeans T_B (MK) with each frame's restoring beam, jet 0–1.4 MK, blank below 12 % of
the frame peak, contours at 50 % and 80 %, circles at 1 and 2 R_sun. Solar north up.

    python scripts/quiet_stokesI_gif.py dec4_iquv     # data/quiet2015/dec4_iquv/*.npz
Input:  data/quiet2015/<src>/dec4_<freq>.npz (iquv_crop.py; Stokes I is plane 0, or the only plane)
Output: figures/quiet2015/dec4_stokesI/dec4_I_<freq>.gif (+ first frame as .png)
"""
from __future__ import annotations

import argparse
import io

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


def stokes_i(z) -> np.ndarray:
    d = z["data"].astype(np.float64)
    return d[:, 0] if d.ndim == 4 else d  # (t, y, x)


def frame(z, img: np.ndarray, k: int) -> Image.Image:
    ext = z["extent"]
    bmaj, bmin, bpa = (float(x) for x in z["beams"][k])
    nu = float(z["freq_mhz"]) * 1e6
    omega = beam_solid_angle_sr(bmaj / 3600.0, bmin / 3600.0)
    tb = img * 1e-26 * C**2 / (2.0 * K_B * nu**2 * omega) / 1e6
    peak = float(np.nanmax(tb))
    fig, ax = plt.subplots(figsize=(6.2, 5.4), constrained_layout=True)
    im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower", extent=ext,
                   cmap="jet", vmin=0.0, vmax=VMAX_MK, interpolation="nearest")
    ax.contour(tb, levels=[f * peak for f in (0.5, 0.8)], extent=ext, origin="lower",
               colors="black", linewidths=0.7)
    for r in (1, 2):
        ax.add_patch(Circle((0, 0), r * RSUN, fill=False, color="brown", lw=1.1))
    ax.add_patch(Ellipse((-2000, -2000), bmin, bmaj, angle=-bpa, fill=False, color="black", lw=1.0))
    ax.text(0.03, 0.96, f"peak {peak:.2f} MK", transform=ax.transAxes, va="top", fontsize=9,
            color="white", bbox=dict(fc="0.35", ec="none", pad=1.5))
    ax.set_xlim(ext[0], ext[1])
    ax.set_ylim(ext[2], ext[3])
    ax.set_aspect("equal")
    ax.set_xlabel("Solar X (arcsec)")
    ax.set_ylabel("Solar Y (arcsec)")
    t = str(z["times"][k]).replace("T", " ")
    ax.set_title(f"{t} UT  P-AIRCARS Stokes I {float(z['freq_mhz']):.2f} MHz, 10 s", fontsize=10)
    fig.colorbar(im, ax=ax, shrink=0.85, label="brightness temperature (MK)")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=80)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="folder under data/quiet2015 with dec4_<freq>.npz")
    args = ap.parse_args()
    src = REPO_ROOT / "data" / "quiet2015" / args.src
    out = REPO_ROOT / "figures" / "quiet2015" / "dec4_stokesI"
    out.mkdir(parents=True, exist_ok=True)
    for npz in sorted(src.glob("dec4_*.npz"), key=lambda p: float(p.stem.split("_")[1])):
        z = np.load(npz)
        cube = stokes_i(z)
        if len(cube) < 2:
            print(f"skip {npz.name}: {len(cube)} frame")
            continue
        freq = npz.stem.split("_", 1)[1]
        frames = [frame(z, cube[k], k) for k in range(len(cube))]
        frames[0].save(out / f"dec4_I_{freq}.png")
        pal = [f.quantize(colors=256, method=Image.Quantize.MEDIANCUT) for f in frames]
        gif = out / f"dec4_I_{freq}.gif"
        pal[0].save(gif, save_all=True, append_images=pal[1:], duration=400, loop=0, optimize=True)
        print(f"{gif.name}: {len(frames)} frames, {gif.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
