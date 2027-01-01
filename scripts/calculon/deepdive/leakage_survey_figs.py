"""Figures of the leakage table survey. Run in the folder with survey.json, gains.npz and maps/ (see leakage_survey.py,
leakage_gains_dump.py): python leakage_survey_figs.py <outdir>. The factor of a table is the median over baselines."""
import datetime, glob, re, sys
import numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from astropy.io import fits
import leakage_survey_pairs as P
from leakage_survey_matrix import mueller, G
plt.rcParams.update({"svg.fonttype": "none", "font.size": 10})
OUT = sys.argv[1]; made = "figure made " + datetime.date.today().strftime("%-d %b %Y")
MM = {k: mueller(G[k], how="median") for k in G.files if k.startswith("qs2_1") and "|" in k}
P.T = lambda r, c: MM.get(f"{r['tag']}|{c}")
L = list(P.pairs(r"qs2_\d{10}"))
DAY = {"1089174016": "12 Jul 2014", "1093148224": "27 Aug 2014", "1094959208": "17 Sep 2014", "1097380880": "15 Oct 2014", "1111376776": "26 Mar 2015",
       "1132976944": "1 Dec 2015", "1133149192": "3 Dec 2015", "1133581016": "8 Dec 2015"}
L = [p for p in L if p["obs"] in DAY]
fac = lambda M: np.nan if M is None else M[0, 0]
def save(fig, n): fig.savefig(f"{OUT}/{n}.png", dpi=110); fig.savefig(f"{OUT}/{n}.svg"); plt.close(fig)

# 1 overview
ch = sorted({int(x) for p in L for x in (p["a"], p["b"])}); days = list(DAY)
F = np.full((8, len(ch)), np.nan); V = F.copy()
for p in L:
    for c, M in ((p["a"], p["Ma"]), (p["b"], p["Mb"])):
        if M is not None: F[days.index(p["obs"]), ch.index(int(c))] = M[0, 0]; V[days.index(p["obs"]), ch.index(int(c))] = abs(100 * M[3, 0] / M[0, 0])
fig, ax = plt.subplots(2, 1, figsize=(16, 8.6), layout="constrained")
for a, Z, kw, lab, fmt, t in ((ax[0], F, dict(cmap="RdBu_r", norm=LogNorm(1 / 4, 4)), "brightness after / before the table", "{:.2f}", "How much the leakage table changes the brightness (1 = not at all)"),
                              (ax[1], V, dict(cmap="Reds", vmin=0, vmax=25), "percent of the brightness", "{:.0f}", "How much circular polarisation the table adds or removes, in percent of the brightness (0 = nothing)")):
    a.set_facecolor(".85"); im = a.imshow(Z, aspect="auto", **kw); cb = fig.colorbar(im, ax=a, label=lab)
    if a is ax[0]: cb.set_ticks([.25, .5, 1, 2, 4], labels=["1/4", "1/2", "1", "2", "4"]); cb.minorticks_off()
    for i in range(8):
        for j in range(len(ch)):
            z = Z[i, j]; strong = (z > 2.2 or z < .45) if a is ax[0] else z > 14
            a.text(j, i, "none" if np.isnan(z) else fmt.format(z), ha="center", va="center", fontsize=8.5, color=".5" if np.isnan(z) else "w" if strong else "k")
    a.set_yticks(range(8), DAY.values()); a.set_xticks(range(len(ch)), [f"{c*1.28:.0f}" for c in ch]); a.set_title(t); a.set_xlabel("frequency (MHz)")
    for j in range(1, len(ch), 2): a.axvline(j + .5, color="w", lw=2)
fig.suptitle(f"Leakage tables of the eight processed quiet-Sun days ({made}; grey: channel has no table)"); save(fig, "overview")

# 2 table ratio against map ratio
fig, ax = plt.subplots(1, 2, figsize=(14, 6), layout="constrained"); act = ("1093148224", "1094959208", "1097380880", "1111376776")
both = [p for p in L if p["Ma"] is not None and p["Mb"] is not None]; t = np.array([fac(p["Mb"]) / fac(p["Ma"]) for p in both]); m = np.array([p["ratio"] for p in both])
mk = np.array([p["obs"] in act for p in both])
for a, lim in zip(ax, ((.3, 4), (.85, 1.15))):
    a.plot(lim, lim, color=".6", lw=1, label="the table explains all of it"); a.plot(t[~mk], m[~mk], "o", color="tab:blue", label="12 Jul, 1, 3, 8 Dec: brightest source at most 16 % polarised"); a.plot(t[mk], m[mk], "s", color="tab:red", label="27 Aug, 17 Sep, 15 Oct, 26 Mar: up to 20-80 % polarised")
    a.set_xlim(lim); a.set_ylim(lim); a.axhspan(.95, 1.07, color=".93", zorder=0); a.set_xlabel("upper / lower channel, from the two tables alone"); a.set_ylabel("upper / lower channel, quiet disk in the finished maps")
    a.set_aspect("equal")
ax[0].set_xscale("log"); ax[0].set_yscale("log"); 
for a in (ax[0].xaxis, ax[0].yaxis): a.set_major_locator(matplotlib.ticker.FixedLocator([.5, 1, 2, 3])); a.set_major_formatter("{x:g}"); a.set_minor_formatter("")
i160 = [k for k, p in enumerate(both) if p["obs"] == "1094959208" and p["a"] == "125"][0]
for p, x, y in zip(both, t, m):
    if abs(np.log(y)) > .3: ax[0].annotate(f"{DAY[p['obs']][:-5]}, {float(p['a'])*1.28:.0f} MHz", (x, y), xytext=(-8, 0) if y > 1 and x not in (t[i160],) else (8, 0), ha="right" if y > 1 and x not in (t[i160],) else "left", va="center", textcoords="offset points", fontsize=8.5)
fig.legend(*ax[0].get_legend_handles_labels(), loc="outside lower center", ncol=3, fontsize=9.5); ax[0].set_title(f"All {len(both)} channel pairs with two tables"); ax[1].set_title("The centre, enlarged (grey: quiet-Sun range 0.95-1.07)")
fig.suptitle(f"Brightness difference between neighbouring channels: mostly made by the leakage tables ({made})"); save(fig, "ratio_table_vs_maps")

# 3 spectra
fig, ax = plt.subplots(2, 4, figsize=(17, 8), layout="constrained", sharex=True)
for a, o in zip(ax.flat, DAY):
    x, y, z = [], [], []
    for p in L:
        if p["obs"] != o: continue
        for c, M in ((p["a"], p["Ma"]), (p["b"], p["Mb"])):
            s = P.series(p["r"], c, "quiet")
            if s is not None and len(s): x.append(int(c) * 1.28); y.append(np.nanmedian(s) / 1e3); z.append(y[-1] / (1 if M is None else M[0, 0]))
    i = np.argsort(x); x, y, z = (np.array(k)[i] for k in (x, y, z))
    a.plot(x, y, "s-", color="tab:red", ms=5, lw=1, label="as now"); a.plot(x, z, "o-", color="tab:blue", ms=4, lw=1, label="divided by the table's factor")
    a.set_yscale("log"); a.set_title(DAY[o]); a.set_ylim(5, 900); a.set_xlabel("MHz"); a.set_ylabel("quiet disk (kJy)")
ax[0, 0].legend(fontsize=9); fig.suptitle(f"Brightness of the quiet disk over frequency: most of the jumps come from the leakage tables ({made}; calculated from the tables, not re-imaged)"); save(fig, "spectra")

# 4, 5 maps
def load(f):
    with fits.open(f) as h: d = np.squeeze(h[0].data).astype(float); h = h[0].header
    u = 3600. if h.get("CUNIT1", "").strip() == "deg" else 1.; r = h.get("RSUN_OBS", 960.); n = d.shape
    x = ((np.arange(n[2]) - h["CRPIX1"] + 1) * h["CDELT1"] + h["CRVAL1"]) * u / r; y = ((np.arange(n[1]) - h["CRPIX2"] + 1) * h["CDELT2"] + h["CRVAL2"]) * u / r
    b = h["BMAJ"] * h["BMIN"] * (3600 ** 2 if h["BMAJ"] < 5 else 1); return d, x, y, b, h["DATE-OBS"]
def tk(d, b, f): return d * 1.222e6 / ((f / 1e3) ** 2 * b) / 1e6
def deco(a, txt, c):
    a.add_patch(plt.Circle((0, 0), 1, fill=False, color=c, lw=.8, ls=":")); a.text(.03, .03, txt, color=c, transform=a.transAxes, fontsize=9.5); a.set_xlim(-2, 2); a.set_ylim(-2, 2); a.set_xticks([]); a.set_yticks([])
W = [("1111376776", "76-77"), ("1111376776", "84-85"), ("1094959208", "125-126"), ("1097380880", "187-188")]
fig, ax = plt.subplots(2, 8, figsize=(21, 6.2), layout="constrained"); j = 0
for o, pr in W:
    for c in pr.split("-"):
        f = [g for g in glob.glob(f"maps/qs2_{o}_ch{pr}_*.fits") if abs(float(re.search(r"_([\d.]+)\.fits", g)[1]) - int(c) * 1.28) < .3][0]
        d, x, y, b, t0 = load(f); k = MM[f"qs2_{o}_ch{pr}|{c}"][0, 0]; T = tk(d[0], b, int(c) * 1.28); disk = np.hypot(*np.meshgrid(x, y)) < .8
        for i, s in enumerate((1, 1 / k)):
            im = ax[i, j].imshow(T * s, origin="lower", extent=[x[0], x[-1], y[0], y[-1]], cmap="jet", vmin=0, vmax=1.6); deco(ax[i, j], f"disk {np.nanmedian(T[disk])*s:.2f} MK", "w")
        ax[0, j].set_title(f"{DAY[o]}, {t0[11:16]} UT\n{int(c)*1.28:.2f} MHz, table x {k:.1f}", fontsize=10.5); j += 1
ax[0, 0].set_ylabel("finished map, as now"); ax[1, 0].set_ylabel("divided by the\ntable's factor"); fig.colorbar(im, ax=ax, label="million K")
fig.suptitle(f"The pairs with the largest brightness change by the leakage table ({made}; lower row calculated, not re-imaged)"); save(fig, "maps_brightness")

fig, ax = plt.subplots(2, 6, figsize=(17, 6.4), layout="constrained"); j = 0
for pr in ("139-140", "153-154", "187-188"):
    for c in pr.split("-"):
        f = [g for g in glob.glob(f"maps/qs2_1093148224_ch{pr}_*.fits") if abs(float(re.search(r"_([\d.]+)\.fits", g)[1]) - int(c) * 1.28) < .3][0]
        d, x, y, b, t0 = load(f); M = MM[f"qs2_1093148224_ch{pr}|{c}"]; T = tk(d[0], b, int(c) * 1.28); rad = np.hypot(*np.meshgrid(x, y)); e = [x[0], x[-1], y[0], y[-1]]
        q = np.where((T > .1) & (rad < 2), 100 * d[3] / d[0], np.nan); pk = np.unravel_index(np.nanargmax(np.where(rad < 2, T, -9)), T.shape)
        i0 = ax[0, j].imshow(T, origin="lower", extent=e, cmap="jet", vmin=0, vmax=1.6); deco(ax[0, j], f"noise storm {T[pk]:.0f} MK", "w")
        i1 = ax[1, j].imshow(q, origin="lower", extent=e, cmap="RdBu_r", vmin=-40, vmax=40); deco(ax[1, j], f"noise storm {q[pk]:+.0f} %", "k")
        ax[0, j].set_title(f"{int(c)*1.28:.2f} MHz\ntable shifts V/I by {-100*M[3,0]/M[0,0]:+.0f} points", fontsize=10.5); j += 1
ax[0, 0].set_ylabel("brightness"); ax[1, 0].set_ylabel("circular polarisation V / I"); fig.colorbar(i0, ax=ax[0], label="million K"); fig.colorbar(i1, ax=ax[1], label="percent")
fig.suptitle(f"27 August 2014, {t0[11:16]} UT, finished maps: where the table shifts V/I by 12 points or more, the noise storm loses its polarisation ({made})"); save(fig, "maps_polarisation")
