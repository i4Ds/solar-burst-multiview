"""Raw signal levels per coarse channel, two MSs side by side: median auto (XX,YY)
and median |cross| (XX+YY)/2 over unflagged data. Usage: python raw_levels.py DIR_A GLOB_A DIR_B GLOB_B"""
import glob, re, sys
import numpy as np
from casacore.tables import table

def levels(ms):
    s = table(f"{ms}/SPECTRAL_WINDOW", ack=False); fr = s.getcol("CHAN_FREQ")[0]; s.close()
    t = table(ms, ack=False)
    a = t.query("ANTENNA1 == ANTENNA2", columns="DATA,FLAG")
    da = np.abs(a.getcol("DATA")); fa = a.getcol("FLAG"); a.close()
    tms = sorted(set(t.getcol("TIME")))
    sub = t.query(f"ANTENNA1 != ANTENNA2 && TIME in [{','.join(repr(x) for x in tms[::max(1, len(tms)//10)])}]",
                  columns="DATA,FLAG")
    dc = np.abs(sub.getcol("DATA")); fc = sub.getcol("FLAG"); sub.close(); t.close()
    nc = len(fr) // 2; out = []
    for k in range(2):
        sl = slice(k * nc, (k + 1) * nc)
        au = np.where(fa[:, sl, :][..., [0, 3]], np.nan, da[:, sl, :][..., [0, 3]])
        cr = np.where(fc[:, sl, :][..., [0, 3]], np.nan, dc[:, sl, :][..., [0, 3]])
        out.append((fr[sl].mean() / 1e6, np.nanmedian(au), np.nanmedian(cr)))
    return out

A = sorted(glob.glob(sys.argv[1]), key=lambda s: int(re.findall(r"_ch(\d+)-", s)[0]))
B = {int(re.findall(r"_ch(\d+)-", s)[0]): s for s in glob.glob(sys.argv[2])}
print("  MHz    auto_A     auto_B   A/B  |  cross_A   cross_B   A/B")
for ms in A:
    c = int(re.findall(r"_ch(\d+)-", ms)[0])
    la = levels(ms); lb = levels(B[c]) if c in B else [(np.nan,) * 3] * 2
    for (f, aa, ca), (_, ab, cb) in zip(la, lb):
        print(f"{f:7.2f} {aa:10.4g} {ab:10.4g} {aa/ab:6.2f} | {ca:9.4g} {cb:9.4g} {ca/cb:6.2f}")
