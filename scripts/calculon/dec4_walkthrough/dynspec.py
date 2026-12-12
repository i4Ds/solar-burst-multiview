"""4 Dec 2015, coarse channels 76-77: raw dynamic spectra (time x fine channel) of the Sun and Cen A.
Median over cross-correlation baselines of |XX| and |YY|, flagged visibilities ignored. Writes dynspec_76-77.npz."""
import numpy as np
from casacore.tables import table
D = "/scratch/andre_csillaghy/paircars/data"
out = {}
for name, ms in [("sun", f"{D}/1133236216_ch76-77/1133236216_ch76-77.ms"),
                 ("cena", f"{D}/1133236576_ch76-77/1133236576_ch76-77.ms")]:
    t = table(ms, ack=False)
    sw = table(ms + "/SPECTRAL_WINDOW", ack=False); fr = sw.getcol("CHAN_FREQ")[0] / 1e6; sw.close()
    times, rows = [], []
    for sub in t.iter("TIME", sort=True):
        a1, a2 = sub.getcol("ANTENNA1"), sub.getcol("ANTENNA2"); x = a1 != a2
        d = sub.getcol("DATA")[x][..., [0, 3]]; f = sub.getcol("FLAG")[x][..., [0, 3]]
        a = np.abs(d).astype(float); a[f] = np.nan
        times.append(sub.getcell("TIME", 0)); rows.append(np.nanmedian(a, axis=(0, 2)))
    t.close()
    out[name + "_t"] = np.array(times); out[name + "_f"] = fr; out[name + "_amp"] = np.array(rows)
    print(name, out[name + "_amp"].shape, flush=True)
np.savez("/scratch/andre_csillaghy/paircars/walkthrough/dynspec_76-77.npz", **out)
print("DYN_OK")
