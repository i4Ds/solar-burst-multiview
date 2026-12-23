"""3 Dec 2015 pair 93-94: pipeline run (flags reset) vs the test that keeps the archive flags.

R3: scan-mean Stokes I contours on AIA 193 A, both runs, both channels, plus their difference.
R4: cross-hand phase per channel solved on Cen A, both runs.
Inputs: iquv npz files (from ~/qs/iquv_mean.py) and xphase_93-94.json (from ~/qs/xphase_dump.py)
in the folder given as argv[1]; AIA 193 from data/sharma2022/20151203_EUV.
"""
import json
import sys
from pathlib import Path

import astropy.units as u
import matplotlib
import numpy as np
import sunpy.map

matplotlib.use("Agg")
import matplotlib.pyplot as plt

src = Path(sys.argv[1])
root = Path(__file__).resolve().parents[1]
out = root / "figures/quiet2015/dec3_rerun"
plt.rcParams.update({"svg.fonttype": "none", "font.size": 9})

RESET, KEEP = "#2a6fdb", "#d1495b"  # blue: pipeline run, red: flags kept
R_SUN = 973.1

aia = sunpy.map.Map(sys.argv[2] if len(sys.argv) > 2 else root / "data/sharma2022/20151203_EUV/aia.lev1.193A_2015-12-03T03_40_29.84Z.image_lev1.fits")
aia = aia.resample([1024, 1024] * u.pix).rotate()
ny, nx = aia.data.shape
c0 = aia.pixel_to_world(0 * u.pix, 0 * u.pix)
c1 = aia.pixel_to_world((nx - 1) * u.pix, (ny - 1) * u.pix)
aia_ext = [c0.Tx.to_value(u.arcsec), c1.Tx.to_value(u.arcsec), c0.Ty.to_value(u.arcsec), c1.Ty.to_value(u.arcsec)]
aia_img = np.log10(np.clip(aia.data / aia.exposure_time.to_value(u.s), 10, None))

summary = {}
fig, axes = plt.subplots(2, 3, figsize=(10, 6.9), constrained_layout=True)
for row, mhz in enumerate(("119.03", "120.31")):
    d = {r: np.load(src / f"{r}_{mhz}_iquv.npz") for r in ("reset", "noreset")}
    x, y = d["reset"]["x"], d["reset"]["y"]
    ext = [x[0], x[-1], y[0], y[-1]]
    X, Y = np.meshgrid(x, y)
    R = np.hypot(X, Y)
    for r in d:
        I = d[r]["I"]
        rms = np.nanstd(I[R > 2 * R_SUN])
        summary[f"{r}_{mhz}"] = {
            "peak_Jy_beam": round(float(np.nanmax(I)), 1),
            "sum_in_1.3Rsun": round(float(np.nansum(I[R < 1.3 * R_SUN])), 0),
            "dynamic_range_scan_mean": round(float(np.nanmax(I) / rms), 0),
            **{f"abs{S}_over_I": round(float(np.nansum(np.abs(d[r][S][R < 1.3 * R_SUN])) / np.nansum(np.abs(I[R < 1.3 * R_SUN]))), 4) for S in "QUV"},
        }
    pk = float(np.nanmax(d["reset"]["I"]))
    for col, (r, colr, name) in enumerate((("reset", RESET, "flags reset (pipeline run)"), ("noreset", KEEP, "flags kept (test)"))):
        ax = axes[row, col]
        ax.imshow(aia_img, origin="lower", extent=aia_ext, cmap="gray", vmin=1.5, vmax=3.6)
        ax.contour(d[r]["I"], levels=pk * np.array([0.2, 0.4, 0.6, 0.8]), extent=ext, colors=colr, linewidths=1.0)
        ax.add_patch(plt.Circle((0, 0), R_SUN, fill=False, color="w", lw=0.6, ls=":"))
        s = summary[f"{r}_{mhz}"]
        ax.set_title(f"{mhz} MHz, {name}\npeak {s['peak_Jy_beam']:.0f} Jy/beam, dynamic range {s['dynamic_range_scan_mean']:.0f}", fontsize=9)
    ax = axes[row, 2]
    diff = (d["noreset"]["I"] - d["reset"]["I"]) / pk * 100
    im = ax.imshow(diff, origin="lower", extent=ext, cmap="RdBu_r", vmin=-8, vmax=8, rasterized=True)
    ax.contour(d["reset"]["I"], levels=[pk * 0.2], extent=ext, colors="k", linewidths=0.6)
    ax.set_title(f"{mhz} MHz, flags kept minus reset\n(% of the reset peak; black: 20 % contour)", fontsize=9)
    fig.colorbar(im, ax=ax, shrink=0.8, label="%")
for ax in axes.flat:
    ax.set_xlim(-2000, 2000); ax.set_ylim(-2000, 2000); ax.set_aspect("equal")
    ax.set_xlabel("Solar X (arcsec)"); ax.set_ylabel("Solar Y (arcsec)")
fig.suptitle("3 Dec 2015, pair 93-94, mean of 28 frames of 10 s: Stokes I contours (20/40/60/80 % of the reset peak) on AIA 193 Å 03:40 UT", fontsize=10)
fig.savefig(out / "R3_noreset_maps.svg"); fig.savefig(Path(sys.argv[1]) / "R3.jpg", dpi=80, pil_kwargs={"quality": 80})

xp = json.load(open(src / "xphase_93-94.json"))
fig, ax = plt.subplots(figsize=(7, 3.4), constrained_layout=True)
for r, colr, name in (("qs2", RESET, "flags reset (pipeline run)"), ("noreset", KEEP, "flags kept (test)")):
    for ch in (93, 94):
        k = xp[f"{r}_{ch}"]
        ax.plot(k["freq"], k["phase"], "-o", color=colr, lw=2, ms=6, label=name if ch == 93 else None)
    if r == "noreset":
        for ch in (93, 94):
            k = xp.get(f"cenaonly_{ch}")
            if k:
                ax.plot(k["freq"], k["phase"], "s", mfc="none", mec="k", ms=10, mew=1,
                        label="only Cen A flags kept (identical)" if ch == 93 else None)
ax.axvline(119.675, color="0.6", lw=0.8, ls="--")
ax.text(118.7, -3, "coarse channel 93", color="0.35"); ax.text(119.95, -3, "coarse channel 94", color="0.35")
ax.set_xlabel("Frequency (MHz)"); ax.set_ylabel("Cross-hand phase (deg)")
ax.set_ylim(-65, 0); ax.grid(alpha=0.25)
ax.legend(loc="lower right", frameon=False)
ax.set_title("Cross-hand phase solved on Cen A (median over tiles), per averaged channel", fontsize=9)
fig.savefig(out / "R4_noreset_crossphase.svg"); fig.savefig(Path(sys.argv[1]) / "R4.png", dpi=80)

# R5: which flags cause the map changes: only Cen A kept vs reset, and both kept vs only Cen A kept (= the Sun's flags)
if (src / "cenaonly_119.03_iquv.npz").exists():
    CENA = "#6a4ce2"
    fig, axes = plt.subplots(2, 3, figsize=(10, 6.9), constrained_layout=True)
    for row, mhz in enumerate(("119.03", "120.31")):
        d = {r: np.load(src / f"{r}_{mhz}_iquv.npz") for r in ("reset", "noreset", "cenaonly")}
        x, y = d["reset"]["x"], d["reset"]["y"]
        ext = [x[0], x[-1], y[0], y[-1]]
        X, Y = np.meshgrid(x, y); R = np.hypot(X, Y)
        I = d["cenaonly"]["I"]; rms = np.nanstd(I[R > 2 * R_SUN])
        summary[f"cenaonly_{mhz}"] = {
            "peak_Jy_beam": round(float(np.nanmax(I)), 1),
            "sum_in_1.3Rsun": round(float(np.nansum(I[R < 1.3 * R_SUN])), 0),
            "dynamic_range_scan_mean": round(float(np.nanmax(I) / rms), 0),
            **{f"abs{S}_over_I": round(float(np.nansum(np.abs(d["cenaonly"][S][R < 1.3 * R_SUN])) / np.nansum(np.abs(I[R < 1.3 * R_SUN]))), 4) for S in "QUV"},
        }
        pk = float(np.nanmax(d["reset"]["I"]))
        ax = axes[row, 0]
        ax.imshow(aia_img, origin="lower", extent=aia_ext, cmap="gray", vmin=1.5, vmax=3.6)
        ax.contour(I, levels=pk * np.array([0.2, 0.4, 0.6, 0.8]), extent=ext, colors=CENA, linewidths=1.0)
        ax.add_patch(plt.Circle((0, 0), R_SUN, fill=False, color="w", lw=0.6, ls=":"))
        s_ = summary[f"cenaonly_{mhz}"]
        ax.set_title(f"{mhz} MHz, only Cen A flags kept\npeak {s_['peak_Jy_beam']:.0f} Jy/beam, dynamic range {s_['dynamic_range_scan_mean']:.0f}", fontsize=9)
        for col, (a, b, t) in enumerate((("cenaonly", "reset", "only Cen A flags kept minus reset\n(effect of the Cen A flags)"),
                                         ("noreset", "cenaonly", "both kept minus only Cen A kept\n(effect of the Sun's flags)")), start=1):
            ax = axes[row, col]
            diff = (d[a]["I"] - d[b]["I"]) / pk * 100
            im = ax.imshow(diff, origin="lower", extent=ext, cmap="RdBu_r", vmin=-8, vmax=8, rasterized=True)
            ax.contour(d["reset"]["I"], levels=[pk * 0.2], extent=ext, colors="k", linewidths=0.6)
            ax.set_title(f"{mhz} MHz, {t}", fontsize=9)
        fig.colorbar(im, ax=axes[row, 1:], shrink=0.8, label="% of the reset peak")
    for ax in axes.flat:
        ax.set_xlim(-2000, 2000); ax.set_ylim(-2000, 2000); ax.set_aspect("equal")
        ax.set_xlabel("Solar X (arcsec)"); ax.set_ylabel("Solar Y (arcsec)")
    fig.suptitle("3 Dec 2015, pair 93-94, mean of 28 frames of 10 s: which kept flags change the maps (AIA 193 Å 03:40 UT; black: 20 % contour)", fontsize=10)
    fig.savefig(out / "R5_cenaonly_maps.svg"); fig.savefig(src / "R5.jpg", dpi=80, pil_kwargs={"quality": 80})

(out / "data").mkdir(exist_ok=True)
json.dump({"maps": summary, "crossphase": xp}, open(out / "data/noreset_93-94.json", "w"), indent=1)
print(json.dumps(summary, indent=1))
