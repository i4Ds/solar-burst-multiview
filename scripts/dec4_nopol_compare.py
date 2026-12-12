#!/usr/bin/env python3
"""4 December 2015, 10 s frame at the AIA time (03:52:26.5 UT), per coarse channel: P-AIRCARS with the
polarisation self-cal (data/quiet2015/dec4_aia24, full Stokes, run24.sh) against without it
(data/quiet2015/dec4_aia24_nopol, Stokes I, run24_nopol.sh). Stokes I peak T_B and flux within 2 R_sun.

    python scripts/dec4_nopol_compare.py -> figures/quiet2015/dec4_aia24/dec4_nopol_compare.png (+ .tsv)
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
OUT = REPO_ROOT / "figures/quiet2015/dec4_aia24"


def frame(path):
    z = np.load(path); nu = float(z["freq_mhz"]) * 1e6; e = z["extent"]
    d = z["data"][0, 0].astype(float); n = d.shape[0]; pix = (e[1] - e[0]) / n
    x = np.linspace(e[0] + pix / 2, e[1] - pix / 2, n); X, Y = np.meshgrid(x, x)
    bmaj, bmin, _ = z["beams"][0]
    tb = d * 1e-26 * C**2 / (2 * K * nu**2 * beam_solid_angle_sr(bmaj / 3600, bmin / 3600)) / 1e6
    flux = np.nansum(d[np.hypot(X, Y) < 2 * RS]) / (np.pi * bmaj * bmin / (4 * np.log(2)) / pix**2) / 1e3
    return dict(f=nu / 1e6, peak=np.nanmax(tb), flux=flux, tb=tb, e=e)


new = {p.stem.split("_")[1]: frame(p) for p in sorted((Q / "dec4_aia24_nopol").glob("dec4_*.npz"))}
old = {p.stem.split("_")[1]: frame(p) for p in sorted((Q / "dec4_aia24").glob("dec4_*.npz"))}
keys = sorted(old, key=float)
with open(OUT / "dec4_nopol_compare.tsv", "w") as fh:
    fh.write("# freq_MHz  peak_MK_polcal  peak_MK_nopol  flux_kJy_polcal  flux_kJy_nopol  flux_ratio_polcal/nopol\n")
    for k in keys:
        o, n = old[k], new.get(k)
        fh.write(f"{k}\t{o['peak']:.3f}\t{n['peak'] if n else np.nan:.3f}\t{o['flux']:.2f}\t{n['flux'] if n else np.nan:.2f}\t"
                 f"{o['flux'] / n['flux'] if n else np.nan:.3f}\n")

fig = plt.figure(figsize=(22, 11), constrained_layout=True)
gs = fig.add_gridspec(3, 8, height_ratios=[1.15, 1, 1])
f_o = np.array([old[k]["f"] for k in keys])
kn = [k for k in keys if k in new]
f_n = np.array([new[k]["f"] for k in kn])
a = fig.add_subplot(gs[0, 0:3])
a.plot(f_o, [old[k]["flux"] for k in keys], "o--", color="0.5", label="with polarisation self-cal (gallery)")
a.plot(f_n, [new[k]["flux"] for k in kn], "o-", color="tab:red", label="without (Cen A scale)")
a.set_xlabel("MHz"); a.set_ylabel("Stokes I flux within 2 R$_\\odot$ (kJy)"); a.legend(); a.set_title("a) flux")
a = fig.add_subplot(gs[0, 3:6])
a.plot(f_o, [old[k]["peak"] for k in keys], "o--", color="0.5", label="with polarisation self-cal")
a.plot(f_n, [new[k]["peak"] for k in kn], "o-", color="tab:red", label="without")
a.set_xlabel("MHz"); a.set_ylabel("peak T$_B$ (MK)"); a.legend(); a.set_title("b) peak brightness temperature")
a = fig.add_subplot(gs[0, 6:8])
a.plot(f_n, [old[k]["flux"] / new[k]["flux"] for k in kn], "ko-", label="flux")
a.plot(f_n, [old[k]["peak"] / new[k]["peak"] for k in kn], "s--", color="tab:purple", label="peak")
a.axhline(1, color="0.4", lw=0.8)
a.set_xlabel("MHz"); a.set_ylabel("with / without"); a.legend(); a.set_title("c) effect of the polarisation self-cal")
missing = [k for k in keys if k not in new]
if missing:
    a.text(0.02, 0.02, "not yet rerun: " + ", ".join(missing) + " MHz", transform=a.transAxes, fontsize=8)
# maps without polcal, one colour scale
for i, k in enumerate(kn[:16]):
    a = fig.add_subplot(gs[1 + i // 8, i % 8])
    m = new[k]; e = np.array(m["e"]) / RS
    t = np.where(m["tb"] >= 0.12 * m["tb"].max(), m["tb"], np.nan)
    a.imshow(t, origin="lower", extent=e, cmap="jet", vmin=0, vmax=1.4)
    a.contour(m["tb"], [0.5 * m["tb"].max(), 0.8 * m["tb"].max()], colors="k", linewidths=0.6, origin="lower", extent=e)
    for r in (1, 2):
        a.add_patch(Circle((0, 0), r, fill=False, color="k", lw=0.5, ls=":"))
    a.set_xlim(-2.5, 2.5); a.set_ylim(-2.5, 2.5); a.set_xticks([]); a.set_yticks([])
    a.set_title(f"{k} MHz  {m['peak']:.2f} MK", fontsize=9)
fig.suptitle("4 Dec 2015 03:52:26.5 UT, 10 s: P-AIRCARS Stokes I with and without polarisation self-cal "
             "(maps: without, jet 0-1.4 MK, first 16 channels)")
fig.savefig(OUT / "dec4_nopol_compare.png", dpi=80)
print((OUT / "dec4_nopol_compare.tsv").read_text())
