#!/usr/bin/env python3
"""4 December 2015: all 24 coarse channels side by side, Stokes I, 28 frames of 10 s
(03:50:06.5–03:54:46.5 UT), one GIF. Colour table of dec4_paircars_aia.png: Rayleigh–Jeans T_B
with each frame's beam, jet 0–1.4 MK, blank below 12 % of the frame peak, 50 / 80 % contours,
circle at 1 R_sun.

    python scripts/dec4_I24_movie.py            # run with the Cen A hand flags kept (run24_kf.sh)
    python scripts/dec4_I24_movie.py --cleared  # the earlier run (flags cleared)
Input:  data/quiet2015/dec4_kf/ (24 channels, full-Stokes run24_kf.sh, packed by iquv_crop.py), or with
        --cleared dec4_iquv/ (8) + dec4_full16/ (16); plane 0 is Stokes I.
Output: figures/quiet2015/dec4_stokesI/dec4_I24_kf.gif, or dec4_I24.gif with --cleared (+ first frame as .png)
"""
from __future__ import annotations

import io
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle
from PIL import Image

from solarburst.config import REPO_ROOT
from solarburst.maps import beam_solid_angle_sr

RSUN = 958.0
CUT_FRAC = 0.12
VMAX_MK = 1.4
FOV = 2000.0
K_B, C = 1.380649e-23, 299792458.0
DATA = REPO_ROOT / "data" / "quiet2015"
OUT = REPO_ROOT / "figures" / "quiet2015" / "dec4_stokesI"
CLEARED = "--cleared" in sys.argv
SUBS = ("dec4_iquv", "dec4_full16") if CLEARED else ("dec4_kf",)
NAME = "dec4_I24" if CLEARED else "dec4_I24_kf"


def load() -> list[dict]:
    recs = []
    for sub in SUBS:
        for f in (DATA / sub).glob("dec4_*.npz"):
            z = np.load(f)
            nu = float(z["freq_mhz"]) * 1e6
            tb = []
            for k in range(len(z["times"])):
                bmaj, bmin = (float(x) for x in z["beams"][k][:2])
                om = beam_solid_angle_sr(bmaj / 3600.0, bmin / 3600.0)
                tb.append(z["data"][k, 0].astype(np.float64) * 1e-26 * C**2 / (2 * K_B * nu**2 * om) / 1e6)
            recs.append({"f": nu / 1e6, "tb": tb, "ext": np.asarray(z["extent"]),
                         "times": [str(t) for t in z["times"]]})
    recs.sort(key=lambda r: r["f"])
    return recs


def frame(recs, k: int) -> Image.Image:
    fig, axes = plt.subplots(4, 6, figsize=(18, 12.6), constrained_layout=True)
    im = None
    for ax, r in zip(axes.flat, recs):
        tb = r["tb"][k]
        peak = float(np.nanmax(tb))
        im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower", extent=r["ext"],
                       cmap="jet", vmin=0.0, vmax=VMAX_MK, interpolation="nearest")
        ax.contour(tb, levels=[0.5 * peak, 0.8 * peak], extent=r["ext"], origin="lower",
                   colors="black", linewidths=0.6)
        ax.add_patch(Circle((0, 0), RSUN, fill=False, color="brown", lw=0.9))
        ax.set_xlim(-FOV, FOV)
        ax.set_ylim(-FOV, FOV)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(f"{r['f']:.2f} MHz", fontsize=11)
        ax.text(0.03, 0.96, f"{peak:.2f} MK", transform=ax.transAxes, va="top", fontsize=9,
                color="white", bbox=dict(fc="0.35", ec="none", pad=1.2))
    fig.colorbar(im, ax=axes, fraction=0.015, pad=0.01, label="Stokes I brightness temperature (MK)")
    t = recs[0]["times"][k].replace("T", " ")
    fig.suptitle(f"{t} UT  P-AIRCARS Stokes I, 10 s, 24 coarse channels "
                 f"(±{FOV:.0f}″, circle 1 R☉)", fontsize=14)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=60)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def main() -> int:
    recs = load()
    assert len(recs) == 24, len(recs)
    n = len(recs[0]["times"])
    for r in recs:
        assert len(r["times"]) == n, (r["f"], len(r["times"]))
        dt = [abs((np.datetime64(a) - np.datetime64(b)) / np.timedelta64(1, "s"))
              for a, b in zip(r["times"], recs[0]["times"])]
        assert max(dt) < 1.0, (r["f"], max(dt))
    frames = [frame(recs, k) for k in range(n)]
    OUT.mkdir(parents=True, exist_ok=True)
    frames[0].save(OUT / f"{NAME}.png")
    pal = [f.quantize(colors=256, method=Image.Quantize.MEDIANCUT) for f in frames]
    gif = OUT / f"{NAME}.gif"
    pal[0].save(gif, save_all=True, append_images=pal[1:], duration=500, loop=0, optimize=True)
    print(f"{gif}: {n} frames, {gif.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
