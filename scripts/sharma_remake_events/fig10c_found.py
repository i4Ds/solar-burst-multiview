"""Paper Fig. 10C (§6.3) vs our remake at the places and times the blind search (search.py) found.
Top: 240 MHz burst train, north-west limb cell. Middle: the 145->108 MHz drift burst. Bottom:
periodicity test (Rayleigh, burst times vs random times) for the paper's and our burst times.
    python fig10c_found.py POOLED.npz PAPER_FIG10C.png OUT.png
"""
import sys
import numpy as np, matplotlib; matplotlib.use("agg"); import matplotlib.pyplot as plt
from scipy.ndimage import maximum_filter

z = dict(np.load(sys.argv[1])); MHZ = [int(m) for m in z["mhz"]]
if len(z["tb_197"]) == 2960:  # scan 5 missing at 197 MHz
    z["tb_197"] = np.insert(z["tb_197"], 2368, np.nan * np.ones((592, 40, 40), np.float32), axis=0)
k = list((np.arange(40) * 5 - 97.5) * 50)
pap_img = plt.imread(sys.argv[2])
def cellnorm(m, y, x):
    tb = z[f"tb_{m}"][:, k.index(y), k.index(x)]
    med = np.nanmedian(tb); mad = 1.4826 * np.nanmedian(np.abs(tb - med)); return tb, med, mad
PER = np.arange(6, 50.5, 0.5); rng = np.random.default_rng(1)
def zc(tt):
    zz = np.abs(np.exp(2j * np.pi * tt[None, :] / PER[:, None]).sum(1)) ** 2 / len(tt); zz[np.ptp(tt) < 3 * PER] = 0; return zz
def null99(n, win=150):
    return np.quantile([zc(np.sort(rng.choice(win * 2, n, replace=False)) * 0.5).max() for _ in range(3000)], 0.99)
PAP = np.array([1521, 1534, 1545.5, 1550, 1560, 1562, 1568.5, 1570, 1576, 1579, 1591, 1603, 1604.5, 1621, 1633.5, 1637])

fig = plt.figure(figsize=(15, 13)); gs = fig.add_gridspec(3, 2, width_ratios=[1.35, 1])
# --- train
tb, med, mad = cellnorm(240, 625.0, 875.0); t = np.arange(len(tb)) * 0.5; w = (t >= 1500) & (t <= 1650)
s = np.nan_to_num((tb - med) / mad, nan=-9)
ours = np.nonzero((s == maximum_filter(s, 3)) & (s > 6) & w)[0] * 0.5
a = fig.add_subplot(gs[0, 0])
a.plot(t[w], (tb[w] - med) / 1e3, ".-", ms=3, lw=.7, label='our remake, 240 MHz, cell (875", 625")')
a.plot(ours, (tb[(ours * 2).astype(int)] - med) / 1e3, "o", mfc="none", color="C1", label="our bursts (>6σ of this cell)")
for i, p in enumerate(PAP): a.axvline(p, color="r", lw=.6, alpha=.5, label="paper's burst times (Fig. 10C)" if i == 0 else None)
a.set_xlim(1500, 1650); a.set_xlabel("Time (s), six scans joined as in the paper"); a.set_ylabel("T_B above median (kK)")
a.legend(fontsize=8, loc="upper left"); a.set_title("Quasi-periodic train: same burst times as the paper, peak 7 kK (paper 20 kK)")
b = fig.add_subplot(gs[0, 1]); b.imshow(pap_img[45:325]); b.set_axis_off(); b.set_title("Sharma et al. 2022, Fig. 10C (top)")
# --- drift
w2 = (t >= 481) & (t <= 488)
ds = np.array([cellnorm(m, 375.0, -125.0)[0][w2] for m in MHZ]) / 1e3
a = fig.add_subplot(gs[1, 0])
im = a.imshow(ds, origin="lower", aspect="auto", cmap="jet", extent=[481 - .25, 488 + .25, -.5, len(MHZ) - .5])
a.set_yticks(range(len(MHZ))); a.set_yticklabels(MHZ); a.set_ylabel("Frequency (MHz)"); a.set_xlabel("Time (s), six scans joined")
a.set_title('Drift burst, our remake, cell (−125", 375"): 145→108 MHz in 1 s, 61 kK at 120 MHz\n(4.5 s earlier than the paper\'s time axis)')
fig.colorbar(im, ax=a, label="T_B (kK)")
b = fig.add_subplot(gs[1, 1]); b.imshow(pap_img[310:600]); b.set_axis_off(); b.set_title("Sharma et al. 2022, Fig. 10C (bottom)")
# --- periodicity
a = fig.add_subplot(gs[2, 0])
for tt, lab, c in ((PAP - 1500, f"paper's burst times (n={len(PAP)})", "r"), (ours - 1500, f"our burst times (n={len(ours)})", "C0")):
    a.plot(PER, zc(tt), color=c, label=lab); a.axhline(null99(len(tt)), color=c, ls=":", lw=1)
a.set_xlabel("Trial period (s)"); a.set_ylabel("Rayleigh power Z"); a.legend(fontsize=8)
a.set_title("Is the train periodic? Dotted: 99% level for the same number of random times in 150 s.\nNeither set crosses it; best period 14.5 s, not 20 s")
fig.tight_layout(); fig.savefig(sys.argv[3], dpi=75)
print("ours", ours)
