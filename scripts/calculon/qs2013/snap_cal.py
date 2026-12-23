"""Quick pre-self-calibration check for the 2013 calibrator test (docs/qs-2013-calibrators.md).

Cuts T seconds from the middle of a Sun pair MS and divides DATA by a P-AIRCARS calibrator
bandpass (two .bcal tables, one per coarse channel, matched by frequency). CASE=none copies
the data unchanged. Channels without a solution are flagged.
    python snap_cal.py SUN.ms OUT.ms SECONDS [BCAL_LO BCAL_HI]
"""
import shutil
import sys

import numpy as np
from casacore.tables import table, taql

src, dst, secs = sys.argv[1], sys.argv[2], float(sys.argv[3])
bcals = sys.argv[4:6]
shutil.rmtree(dst, ignore_errors=True)
t = table(src, ack=False)
tm = np.unique(t.getcol("TIME"))
mid = tm[len(tm) // 2]
sel = taql(f"SELECT FROM $t WHERE TIME >= {mid - secs / 2} AND TIME < {mid + secs / 2}")
sel.copy(dst, deep=True)
sel.close(); t.close()
if bcals:
    s = table(f"{dst}/SPECTRAL_WINDOW", ack=False); fr = s.getcol("CHAN_FREQ")[0]; s.close()
    G = np.full((128, len(fr), 2), np.nan, complex)
    for p in bcals:
        b = table(p, ack=False)
        g = b.getcol("CPARAM"); gf = b.getcol("FLAG"); ant = b.getcol("ANTENNA1"); b.close()
        bs = table(f"{p}/SPECTRAL_WINDOW", ack=False); bf = bs.getcol("CHAN_FREQ")[0]; bs.close()
        df = np.abs(fr[None, :] - bf[:, None])           # (nbcal, nms)
        for k, j in enumerate(df.argmin(1)):
            if df[k, j] < 0.6 * abs(bf[1] - bf[0] if len(bf) > 1 else 40e3):
                G[ant, j] = np.where(gf[:, k], np.nan, g[:, k])
    # MS channels between two solution channels (40 kHz MS, 160 kHz table) take the nearest one
    for a in range(128):
        for pol in range(2):
            ok = np.isfinite(G[a, :, pol])
            if ok.any() and not ok.all():
                idx = np.flatnonzero(ok)
                near = idx[np.abs(np.arange(len(fr))[:, None] - idx[None, :]).argmin(1)]
                far = np.abs(fr - fr[near]) > 100e3
                G[a, :, pol] = np.where(far, np.nan, G[a, near, pol])
    # In row blocks: a full scan pair is ~4 GB of DATA, and complex128 copies of it ran out
    # of memory in an 8 GB job (array 427439, tasks 0-8).
    t = table(dst, readonly=False, ack=False)
    G = G.astype(np.complex64); nflag = 0; ntot = 0
    for r0 in range(0, t.nrows(), 100_000):
        n = min(100_000, t.nrows() - r0)
        a1 = t.getcol("ANTENNA1", r0, n); a2 = t.getcol("ANTENNA2", r0, n)
        d = t.getcol("DATA", r0, n); f = t.getcol("FLAG", r0, n)
        for p, (i, j) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
            d[..., p] /= G[a1][:, :, i] * np.conj(G[a2][:, :, j])
        bad = ~np.isfinite(d); f |= bad; d[bad] = 0
        t.putcol("DATA", d, r0, n); t.putcol("FLAG", f, r0, n)
        nflag += f.sum(); ntot += f.size
    t.close()
    print("calibrated", dst, "flagged", round(nflag / ntot, 3))
else:
    print("copied", dst)
