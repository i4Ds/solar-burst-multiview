"""Rapthor (3C444, 4-5 Dec 2026) against the current P-AIRCARS pipeline (Cen A, 22-23 Dec 2026),
3 December 2015 03:39-03:44 UT, all 24 coarse channels: maps, flux, peak, noise outside the Sun.

    python scripts/pipelines/rapthor_vs_paircars.py OUTDIR

Data: data/quiet2015/rapthor/1133149192_ch<cc>_raw24 and data/quiet2015/pcnew_1133149192 (the
pipeline's qs2_1133149192_ch<pair>_qs.npz)."""
import sys, warnings
from pathlib import Path
import numpy as np
warnings.simplefilter("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
import rapthor as rp
OUT = sys.argv[1]; R = 973.0
CH = [62,63,69,70,76,77,84,85,93,94,103,104,113,114,125,126,139,140,153,154,169,170,187,188]
def noise(tb, ext):
    ny, nx = tb.shape
    x = ext[0] + (np.arange(nx)+.5)*(ext[1]-ext[0])/nx; y = ext[2] + (np.arange(ny)+.5)*(ext[3]-ext[2])/ny
    X, Y = np.meshgrid(x, y); r = np.hypot(X, Y)
    return float(np.nanstd(tb[(r > 2050) & (abs(X) < 2000) & (abs(Y) < 2000)]))
res = {}
for c in CH:
    lo = c if c in CH[0::2] else c-1
    z = np.load(f"{rp.DATA}/pcnew_1133149192/qs2_1133149192_ch{lo}-{lo+1}_qs.npz")
    i = c - lo; f = float(z["freqs"][i]); b = z["beams"][i]; d = np.asarray(z["data"][:, i], float)
    ext = np.asarray(z["extent"], float)
    pc = rp.rj_mk(np.nanmean(d, 0), f*1e6, b[0], b[1])
    fr = [rp.disc_flux_jy(rp.rj_mk(x, f*1e6, b[0], b[1]), ext, f*1e6)/1e3 for x in d]
    r = rp.load_rapthor(f"1133149192_ch{c}_raw24", 3); rt = r["tb"]; re = np.asarray(r["extent"], float)
    res[c] = dict(f=f, pc=pc, ext=ext, rt=rt, rext=re, nframes=len(d),
      pflux=rp.disc_flux_jy(pc, ext, f*1e6)/1e3, rflux=rp.disc_flux_jy(rt, re, f*1e6)/1e3,
      ppk=np.nanmax(pc), rpk=np.nanmax(rt), pdr=np.nanmax(pc)/noise(pc, ext), rdr=np.nanmax(rt)/noise(rt, re),
      pbeam=b[0], rbeam=r["beam"][0], fstd=np.std(fr)/np.mean(fr)*100)
    q = res[c]; print(f"{c:4d} {f:7.2f}  P-AIRCARS {q['ppk']:.2f} MK {q['pflux']:6.1f} kJy DR {q['pdr']:5.0f} beam {q['pbeam']:.0f} | rapthor {q['rpk']:.2f} MK {q['rflux']:6.1f} kJy DR {q['rdr']:5.0f} beam {q['rbeam']:.0f} | ratio {q['rflux']/q['pflux']:.2f} | frame scatter {q['fstd']:.1f} %")
# maps
show = [70, 84, 94, 114, 126, 154, 170, 188]; vm = 1.1
fig, ax = plt.subplots(2, len(show), figsize=(20, 6), constrained_layout=True)
for j, c in enumerate(show):
    q = res[c]
    for i, (t, e, n) in enumerate(((q["pc"], q["ext"], f"P-AIRCARS\n{q['ppk']:.2f} MK, {q['pflux']:.0f} kJy"), (q["rt"], q["rext"], f"rapthor\n{q['rpk']:.2f} MK, {q['rflux']:.0f} kJy"))):
        a = ax[i, j]; im = a.imshow(t, origin="lower", extent=e, cmap="jet", vmin=0, vmax=vm)
        a.contour(t, levels=[.12*np.nanmax(t)], origin="lower", extent=e, colors="w", linewidths=.8)
        a.contour(t, levels=[.8*np.nanmax(t)], origin="lower", extent=e, colors="k", linewidths=1)
        a.add_patch(Circle((0,0), R, fill=False, color="w", ls="--", lw=.9)); a.set_xlim(-2000,2000); a.set_ylim(-2000,2000)
        a.set_xticks([]); a.set_yticks([]); a.text(.03,.97,n,transform=a.transAxes,va="top",color="w",fontsize=11)
        if i == 0: a.set_title(f"{q['f']:.1f} MHz (ch {c})", fontsize=12)
fig.colorbar(im, ax=ax, label="brightness temperature (MK)", shrink=.8)
fig.suptitle("3 December 2015, 03:39–03:44 UT, mean of the scan. Top: our current P-AIRCARS pipeline (Cen A). Bottom: rapthor (3C444). "
             "Dashed: visible Sun; white 12 %, black 80 % of peak. Made 1 Jan 2027", fontsize=12)
fig.savefig(OUT+"/C1_maps_vs_paircars.png", dpi=110)
f = [res[c]["f"] for c in CH]
fig, ax = plt.subplots(1, 3, figsize=(17, 4.8), constrained_layout=True)
for a, k, t, lg in ((ax[0], "flux", "flux within 2 R☉ (kJy)", 0), (ax[1], "pk", "peak brightness temperature (MK)", 0), (ax[2], "dr", "peak / noise outside the Sun", 1)):
    a.plot(f, [res[c]["p"+k] for c in CH], "o-", color="tab:blue", label="P-AIRCARS, current (Cen A)")
    a.plot(f, [res[c]["r"+k] for c in CH], "s-", color="tab:red", label="rapthor, round 3 (3C444)")
    a.set_xlabel("frequency (MHz)"); a.set_title(t); a.grid(alpha=.3); a.legend()
    a.set_yscale("log") if lg else a.set_ylim(0)
fig.suptitle("Same scan, same 24 channels, measured the same way. 3 December 2015. Made 1 Jan 2027")
fig.savefig(OUT+"/C2_spectra_vs_paircars.png", dpi=110)
