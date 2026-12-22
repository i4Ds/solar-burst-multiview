"""Copy a pair MS and divide its DATA by the Cen A bandpass (calibrator_1132966928_ch_<n>.bcal,
matched by frequency); channels without a solution are flagged.
Usage: python calcopy.py IN.ms OUT.ms CALDIR"""
import re, shutil, sys
import numpy as np
from casacore.tables import table

src, dst, caldir = sys.argv[1:4]
shutil.rmtree(dst, ignore_errors=True); shutil.copytree(src, dst, symlinks=True)
s = table(f"{dst}/SPECTRAL_WINDOW", ack=False); fr = s.getcol("CHAN_FREQ")[0]; s.close()
c0 = int(re.findall(r"_ch(\d+)-", src)[0]); nc = len(fr) // 2
G = None
for k in range(2):
    b = table(f"{caldir}/calibrator_1132966928_ch_{c0 + k}.bcal", ack=False)
    g = b.getcol("CPARAM"); gf = b.getcol("FLAG"); ant = b.getcol("ANTENNA1"); b.close()
    bs = table(f"{caldir}/calibrator_1132966928_ch_{c0 + k}.bcal/SPECTRAL_WINDOW", ack=False)
    bf = bs.getcol("CHAN_FREQ")[0]; bs.close()
    if G is None: G = np.full((ant.max() + 1, len(fr), 2), np.nan, complex)
    idx = [k * nc + int(np.argmin(np.abs(fr[k * nc:(k + 1) * nc] - x))) for x in bf]
    G[ant[:, None], np.array(idx)[None, :]] = np.where(gf, np.nan, g)
t = table(dst, readonly=False, ack=False)
step = 200000
for r0 in range(0, t.nrows(), step):
    n = min(step, t.nrows() - r0)
    a1 = t.getcol("ANTENNA1", r0, n); a2 = t.getcol("ANTENNA2", r0, n)
    d = t.getcol("DATA", r0, n); f = t.getcol("FLAG", r0, n)
    for p, (i, j) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
        d[..., p] /= G[a1][:, :, i] * np.conj(G[a2][:, :, j])
    bad = ~np.isfinite(d); f |= bad; d[bad] = 0
    t.putcol("DATA", d, r0, n); t.putcol("FLAG", f, r0, n)
t.close()
print("calibrated", dst)
