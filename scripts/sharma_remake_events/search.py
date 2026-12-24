"""Blind search of our remake for the two kinds of events in the paper's Fig. 10C (§6.3):
drifting bursts (seen in >=3 bands, peak time changing with frequency) and quasi-periodic
burst trains (one band, one place, regular spacing). Input: extract.py output.
    python search.py POOLED.npz OUT.json
"""
import json, sys
import numpy as np
from scipy.ndimage import maximum_filter

z = dict(np.load(sys.argv[1])); MHZ = [int(m) for m in z["mhz"]]; rs = float(z["rsun"])
NT = len(z["tb_240"])
if len(z["tb_197"]) == 2960:  # scan 5 missing at 197 MHz
    z["tb_197"] = np.insert(z["tb_197"], 2368, np.nan * np.ones((592, 40, 40), np.float32), axis=0)
    z["sig_197"] = np.insert(z["sig_197"], 2368, np.nan * np.ones(592, np.float32))
k = (np.arange(40) * 5 - 97.5) * 50; X, Y = np.meshgrid(k, k); near = np.hypot(X, Y) < 1.4 * rs
scan = np.arange(NT) // 592
snr = {}
for m in MHZ:
    # per-cell normalisation: (T_B - median over time) / robust scatter over time.
    # The disc is noisier than the sky (self-noise), so σ_map alone over-counts on the disc.
    tb = z[f"tb_{m}"]
    med = np.nanmedian(tb, axis=0); mad = 1.4826 * np.nanmedian(np.abs(tb - med), axis=0)
    s = (tb - med) / mad
    s[:, ~near] = np.nan
    snr[m] = s
# fraction of the Sun above 5σ per frame: flags frame-wide glitches
glitch = {m: np.nanmean(snr[m][:, near] > 5, axis=1) for m in MHZ}

def peaks(m, thr):
    s = np.nan_to_num(snr[m], nan=-1)
    mx = maximum_filter(s, size=(3, 3, 3), mode="constant", cval=-1)
    t, y, x = np.nonzero((s == mx) & (s > thr))
    return [(m, int(a), int(b), int(c), float(s[a, b, c])) for a, b, c in zip(t, y, x)]

# ---------- drifting bursts
ev = [p for m in MHZ for p in peaks(m, 8)]
par = list(range(len(ev)))
def find(i):
    while par[i] != i: par[i] = par[par[i]]; i = par[i]
    return i
by = {}
for i, e in enumerate(ev): by.setdefault(e[0], []).append(i)
for bi, m in enumerate(MHZ):
    for m2 in MHZ[bi + 1: bi + 3]:  # neighbour band or one skipped
        for i in by.get(m, []):
            for j in by.get(m2, []):
                a, b = ev[i], ev[j]
                if abs(a[1] - b[1]) <= 3 and abs(a[2] - b[2]) <= 2 and abs(a[3] - b[3]) <= 2 and scan[a[1]] == scan[b[1]]:
                    par[find(i)] = find(j)
groups = {}
for i in range(len(ev)): groups.setdefault(find(i), []).append(ev[i])
drift = []
for g in groups.values():
    bands = sorted({e[0] for e in g})
    if len(bands) < 3: continue
    best = {m: max((e for e in g if e[0] == m), key=lambda e: e[4]) for m in bands}
    f = np.array(bands, float); t = np.array([best[m][1] * 0.5 for m in bands]); w = np.array([best[m][4] for m in bands])
    slope = np.polyfit(t, f, 1, w=np.sqrt(w))[0] if np.ptp(t) > 0 else 0.0
    gl = max(glitch[m][best[m][1]] for m in bands)
    drift.append(dict(t0=float(t.min()), t1=float(t.max()), bands=bands, times=t.tolist(), snr=[round(v, 1) for v in w],
                      x=float(X[best[bands[0]][2], best[bands[0]][3]]), y=float(Y[best[bands[0]][2], best[bands[0]][3]]),
                      drift_MHz_s=round(float(slope), 1) if np.ptp(t) > 0 else None, glitch_frac=round(float(gl), 3)))
drift.sort(key=lambda d: d["t0"])

# ---------- quasi-periodic trains: Rayleigh periodicity test on burst times, per band and cell
WIN, STEP = 300, 50            # frames: 150 s windows
PER = np.arange(6, 50.5, 0.5)  # trial periods, s
rng = np.random.default_rng(1)
def zmax(tt):
    ph = 2j * np.pi * tt[None, :] / PER[:, None]
    zz = np.abs(np.exp(ph).sum(1)) ** 2 / len(tt)
    ok = (np.ptp(tt) >= 3 * PER)  # at least three cycles covered
    zz[~ok] = 0
    i = int(np.argmax(zz)); return zz[i], PER[i]
null = {}
def pval(n, zobs):
    if n not in null:
        sims = []
        for _ in range(2000):
            tt = np.sort(rng.choice(WIN, n, replace=False)) * 0.5
            sims.append(zmax(tt)[0])
        null[n] = np.array(sims)
    return float((null[n] >= zobs).mean() + 1 / len(null[n]))
qpp = []
for m in MHZ:
    pk = peaks(m, 6)
    cells = {}
    for (_, t, y, x, s) in pk:
        if glitch[m][t] < 0.05: cells.setdefault((y, x), []).append((t, s))
    for (y, x), lst in cells.items():
        tt = np.array(sorted(t for t, _ in lst))
        for sc in np.unique(scan[tt]):
            for w0 in range(sc * 592, sc * 592 + 592 - WIN + 1, STEP):
                sel = tt[(tt >= w0) & (tt < w0 + WIN)]
                if len(sel) < 6: continue
                zo, P = zmax((sel - w0) * 0.5)
                qpp.append(dict(mhz=m, x=float(X[y, x]), y=float(Y[y, x]), t0=w0 * 0.5, t1=(w0 + WIN) * 0.5,
                                n=int(len(sel)), period_s=float(P), Z=round(float(zo), 2), p=pval(len(sel), zo)))
qpp.sort(key=lambda q: q["p"])
json.dump(dict(drift=drift, qpp=qpp), open(sys.argv[2], "w"), indent=1)
print("drift groups (>=3 bands):", len(drift))
for d in drift: print(d)
print("qpp windows:", len(qpp), " p<0.01:", sum(q["p"] < 0.01 for q in qpp))
for q in qpp[:25]: print(q)
