"""Raw |V| per 160 kHz channel on short baselines (where the Sun's total flux sits), Sun and Cen A, pair 76-77."""
import numpy as np
from casacore.tables import table
D = "/scratch/andre_csillaghy/paircars/data"
for name, ms in [("Sun", f"{D}/1133236216_ch76-77/1133236216_ch76-77.ms"), ("CenA", f"{D}/1133236576_ch76-77/1133236576_ch76-77.ms")]:
    t = table(ms, ack=False)
    sw = table(ms + "/SPECTRAL_WINDOW", ack=False); fr = sw.getcol("CHAN_FREQ")[0] / 1e6; sw.close()
    n = min(t.nrows(), 2_000_000)
    uvw = t.getcol("UVW", 0, n); a1 = t.getcol("ANTENNA1", 0, n); a2 = t.getcol("ANTENNA2", 0, n)
    L = np.hypot(uvw[:, 0], uvw[:, 1])
    d = t.getcol("DATA", 0, n); fl = t.getcol("FLAG", 0, n); t.close()
    a = np.abs(d[..., [0, 3]]).astype(float); a[fl[..., [0, 3]]] = np.nan; a = np.nanmean(a, -1)
    for lo, hi in ((10, 40), (40, 100), (100, 300), (300, 3000)):
        s = (a1 != a2) & (L > lo) & (L < hi)
        m = np.nanmedian(a[s], 0)
        print(f"{name:4s} {lo:4d}-{hi:4d} m ({s.sum():6d} rows): " + " ".join(f"{x:6.0f}" for x in m))
print("freqs (MHz):          " + " ".join(f"{x:6.2f}" for x in fr))
