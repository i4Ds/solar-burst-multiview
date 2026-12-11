"""4 Dec 2015 pair 76-77: polarisation self-cal rounds. XX and YY short-baseline (10-100 m) amplitude of
DATA / MODEL_DATA / CORRECTED_DATA in each kept round MS, plus leakage per round and D-term amplitudes.
Run: srun -M calc-cpu -n 1 bash -c 'source ~/paircars/env.sh; python ~/mwa/ch77/polrounds.py' > ~/mwa/ch77/polrounds.log"""
import glob, os
import numpy as np
from casacore.tables import table
W = glob.glob("/scratch/andre_csillaghy/paircars/work/1133236216_ch76-77_keep/20151204/*_target")[0]
SC = "selfcal_1133236216_ch_{c}_t_20151204035005_20151204035405"
res = {}
def xxyy(ms, col):
    t = table(ms, ack=False)
    if col not in t.colnames():
        t.close(); return None
    a1 = t.getcol("ANTENNA1"); a2 = t.getcol("ANTENNA2"); uvw = t.getcol("UVW"); L = np.hypot(uvw[:, 0], uvw[:, 1])
    s = (a1 != a2) & (L > 10) & (L < 100)
    d = t.getcol(col)[s]; fl = t.getcol("FLAG")[s]; t.close()
    out = []
    for k in (0, 3):
        a = np.real(d[..., k]).astype(float); a[fl[..., k]] = np.nan
        out.append(np.nanmedian(a))
    return out
for c in (76, 77):
    for kind, sub, pre in (("int", "selfcal_int", "intselfcal_"), ("pol", "selfcal_pol", "polselfcal_intselfcal_")):
        stem = f"{W}/{SC.format(c=c)}_{sub}/{pre}{SC.format(c=c)}.ms"
        names = ["(live)"] + [f"round{i}" for i in range(1, 12)] + ["lastround"]
        for n in names:
            ms = stem if n == "(live)" else f"{stem}.{n}"
            if not os.path.exists(ms):
                continue
            row = [xxyy(ms, col) for col in ("DATA", "MODEL_DATA", "CORRECTED_DATA")]
            res[(c, kind, n)] = row
            f = lambda v: "   --   --" if v is None else f"{v[0]:8.0f} {v[1]:8.0f}"
            print(f"{c} {kind} {n:10s} DATA XX/YY {f(row[0])} | MODEL {f(row[1])} | CORR {f(row[2])}", flush=True)
    pdir = f"{W}/{SC.format(c=c)}_selfcal_pol"
    for f in sorted(glob.glob(f"{pdir}/*leakage.npy")):
        print(c, os.path.basename(f)[-22:], repr(np.load(f, allow_pickle=True)).replace("\n", " ")[:300])
