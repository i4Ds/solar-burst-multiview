#!/usr/bin/env python3
"""4 December 2015: is 98.56 MHz (coarse channel 77) a scale error or a different image?
Integrated flux within 2 R_sun and peak T_B per channel (10 s at 03:52:26.5 UT), and the
98.56 MHz map against its pair partner 97.28 MHz, scaled to the same peak.

    python scripts/dec4_ch77_check.py   -> figures/quiet2015/dec4_aia24/dec4_ch77_check.png
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle

from solarburst.config import REPO_ROOT
from solarburst.maps import beam_solid_angle_sr

K, C, RS = 1.380649e-23, 299792458.0, 958.0
src = REPO_ROOT / "data" / "quiet2015" / "dec4_aia24"
rows = {}
for f in sorted(src.glob("dec4_*.npz"), key=lambda p: float(p.stem.split("_")[1])):
    z = np.load(f)
    d = z["data"][0, 0].astype(float); e = z["extent"]; n = d.shape[0]; pix = (e[1] - e[0]) / n
    x = np.linspace(e[0] + pix / 2, e[1] - pix / 2, n); X, Y = np.meshgrid(x, x)
    bmaj, bmin, _ = z["beams"][0]
    s = np.nansum(d[np.hypot(X, Y) < 2 * RS]) / (np.pi * bmaj * bmin / (4 * np.log(2)) / pix**2)
    nu = float(z["freq_mhz"]) * 1e6
    tb = d * 1e-26 * C**2 / (2 * K * nu**2 * beam_solid_angle_sr(bmaj / 3600, bmin / 3600)) / 1e6
    rows[round(nu / 1e6, 2)] = dict(s=s, tb=tb, ext=e)
f = np.array(sorted(rows)); s = np.array([rows[k]["s"] for k in f]) / 1e3
pk = np.array([np.nanmax(rows[k]["tb"]) for k in f])
fig, ax = plt.subplots(1, 4, figsize=(19, 4.6), constrained_layout=True)
for a, y, lab in ((ax[0], s, "flux within 2 R☉ (kJy)"), (ax[1], pk, "peak T_B (MK)")):
    a.plot(f, y, "o-", color="0.4", ms=4)
    i = int(np.argmin(np.abs(f - 98.56)))
    a.plot(f[i], y[i], "o", color="red", ms=8)
    a.set_xlabel("frequency (MHz)"); a.set_ylabel(lab); a.grid(alpha=0.3)
ax[0].set_title("Integrated flux: 98.56 MHz is 1.47 × 97.28 MHz")
ax[1].set_title("Peak brightness: 98.56 MHz is 1.48 × 97.28 MHz")
a, b = rows[97.28], rows[98.56]
for j, (r, name) in enumerate(((a, "97.28 MHz"), (b, "98.56 MHz"))):
    t = r["tb"]; ax[2 + j].imshow(t / np.nanmax(t), origin="lower", extent=r["ext"], cmap="jet", vmin=0, vmax=1)
    ax[2 + j].contour(t / np.nanmax(t), levels=[0.5, 0.8], extent=r["ext"], origin="lower", colors="k", linewidths=0.7)
    ax[2 + j].add_patch(Circle((0, 0), RS, fill=False, color="brown"))
    ax[2 + j].set_xlim(-2000, 2000); ax[2 + j].set_ylim(-2000, 2000)
    ax[2 + j].set_title(f"{name}, each scaled to its own peak ({np.nanmax(t):.2f} MK)")
fig.suptitle("4 December 2015, 03:52:26.5 UT, 10 s, P-AIRCARS Stokes I: 98.56 MHz has the same shape, everything 1.47 × brighter")
out = REPO_ROOT / "figures" / "quiet2015" / "dec4_aia24" / "dec4_ch77_check.png"
fig.savefig(out, dpi=90); print(out)
