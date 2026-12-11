#!/usr/bin/env python3
"""4 December 2015, 98.56 MHz before and after flagging the interference in the Cen A scan.
Before: pair 76-77 from the full-scan Stokes I run (dec4_full16); after: rerun with the four
Cen A channels flagged (dec4_rfiflag). Peak T_B and flux within 2 R_sun per 10 s frame, and the
maps at 03:52:26.5 UT on one colour scale (jet 0-1.4 MK).

    python scripts/dec4_ch77_fixed.py  -> figures/quiet2015/dec4_aia24/dec4_ch77_fixed.png
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle

from solarburst.config import REPO_ROOT
from solarburst.maps import beam_solid_angle_sr

K, C, RS = 1.380649e-23, 299792458.0, 958.0
Q = REPO_ROOT / "data" / "quiet2015"


def series(path):
    z = np.load(path); nu = float(z["freq_mhz"]) * 1e6; e = z["extent"]
    out = []
    for k in range(len(z["times"])):
        d = z["data"][k, 0].astype(float); n = d.shape[0]; pix = (e[1] - e[0]) / n
        x = np.linspace(e[0] + pix / 2, e[1] - pix / 2, n); X, Y = np.meshgrid(x, x)
        bmaj, bmin, _ = z["beams"][k]
        tb = d * 1e-26 * C**2 / (2 * K * nu**2 * beam_solid_angle_sr(bmaj / 3600, bmin / 3600)) / 1e6
        s = np.nansum(d[np.hypot(X, Y) < 2 * RS]) / (np.pi * bmaj * bmin / (4 * np.log(2)) / pix**2) / 1e3
        out.append((np.nanmax(tb), s, tb))
    return out, e, list(z["times"])


rec = {(f, w): series(Q / w / f"dec4_{f}.npz") for f in ("97.28", "98.56") for w in ("dec4_full16", "dec4_rfiflag")}
fig, ax = plt.subplots(1, 6, figsize=(26, 4.6), constrained_layout=True, gridspec_kw=dict(width_ratios=[1.3, 1.3, 1, 1, 1, 1]))
sty = {("97.28", "dec4_full16"): ("tab:blue", "--"), ("97.28", "dec4_rfiflag"): ("tab:blue", "-"),
       ("98.56", "dec4_full16"): ("tab:red", "--"), ("98.56", "dec4_rfiflag"): ("tab:red", "-")}
for (f, w), (s, e, t) in rec.items():
    c, ls = sty[(f, w)]; lab = f"{f} MHz, " + ("before" if w == "dec4_full16" else "Cen A interference flagged")
    ax[0].plot([x[0] for x in s], color=c, ls=ls, label=lab); ax[1].plot([x[1] for x in s], color=c, ls=ls, label=lab)
ax[0].set_ylabel("peak T_B (MK)"); ax[1].set_ylabel("flux within 2 R☉ (kJy)")
for a in ax[:2]:
    a.set_xlabel("10 s frame from 03:50:06.5 UT"); a.grid(alpha=0.3)
ax[0].legend(fontsize=8)
k = rec[("98.56", "dec4_rfiflag")][2].index("2015-12-04T03:52:26.5")
for a, key, title in ((ax[2], ("97.28", "dec4_full16"), "97.28 MHz before"), (ax[3], ("98.56", "dec4_full16"), "98.56 MHz before"),
                      (ax[4], ("97.28", "dec4_rfiflag"), "97.28 MHz after"), (ax[5], ("98.56", "dec4_rfiflag"), "98.56 MHz after")):
    s, e, t = rec[key]; tb = s[k][2]
    a.imshow(tb, origin="lower", extent=e, cmap="jet", vmin=0, vmax=1.4)
    a.add_patch(Circle((0, 0), RS, fill=False, color="brown")); a.set_xlim(-2000, 2000); a.set_ylim(-2000, 2000)
    a.set_title(f"{title}: peak {s[k][0]:.2f} MK"); a.set_xticks([]); a.set_yticks([])
fig.suptitle("4 December 2015, P-AIRCARS Stokes I: 98.56 MHz before and after flagging the interference in the Cen A calibrator scan (maps at 03:52:26.5 UT, jet 0–1.4 MK)")
out = REPO_ROOT / "figures/quiet2015/dec4_aia24/dec4_ch77_fixed.png"; fig.savefig(out, dpi=80); print(out)
for (f, w), (s, e, t) in rec.items():
    pk = np.array([x[0] for x in s]); fl = np.array([x[1] for x in s])
    print(f"{f} {w:13s} peak median {np.median(pk):.3f} MK (at 03:52:26.5 {pk[k]:.3f}), flux median {np.median(fl):.1f} kJy")
