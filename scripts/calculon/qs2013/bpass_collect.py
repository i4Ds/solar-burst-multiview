"""Collect P-AIRCARS calibrator bandpass tables (one per calibrator obsid and coarse channel)
into one npz, for the 2013 calibrator test (docs/qs-2013-calibrators.md).

Run on calculon inside the P-AIRCARS env (needs python-casacore):
    find /scratch/$USER/paircars/out /scratch/$USER/qs -maxdepth 7 \
        -path '*calibrators/caltables/*' -name '*.bcal' > ~/bcal_list.txt
    python bpass_collect.py ~/bcal_list.txt ~/qs2013_bpass.npz

Per table: the complex gain per tile and polarisation, averaged over the fine channels
(flagged channels left out), and the phase slope across the coarse channel (deg/MHz).
Where one obsid/channel has several tables (reruns), the newest file is used.
"""
import os
import re
import sys

import numpy as np
from casacore.tables import table

paths = [p.strip() for p in open(sys.argv[1]) if p.strip().endswith(".bcal")]
pick = {}
for p in paths:
    m = re.search(r"calibrator_(\d{10})_ch_(\d+)\.bcal$", p)
    if not m or "/old" in p:
        continue
    key = (int(m.group(1)), int(m.group(2)))
    if key not in pick or os.path.getmtime(p) > os.path.getmtime(pick[key]):
        pick[key] = p

out = {}
for (obs, ch), p in sorted(pick.items()):
    try:
        t = table(p, ack=False)
        g = t.getcol("CPARAM")          # (nant, nchan, npol)
        f = t.getcol("FLAG")
        ant = t.getcol("ANTENNA1")
        freq = table(t.getkeyword("SPECTRAL_WINDOW"), ack=False).getcol("CHAN_FREQ")[0] / 1e6
        t.close()
    except Exception as e:  # noqa: BLE001
        print("skip", p, e)
        continue
    na = int(ant.max()) + 1
    mean = np.full((na, 2), np.nan + 0j)
    slope = np.full((na, 2), np.nan)
    nf = np.zeros((na, 2), int)
    for i, a in enumerate(ant):
        for pol in range(2):
            ok = ~f[i, :, pol] & np.isfinite(g[i, :, pol]) & (np.abs(g[i, :, pol]) > 0)
            nf[a, pol] = ok.sum()
            if ok.sum() == 0:
                continue
            gi = g[i, ok, pol]
            mean[a, pol] = gi.mean()
            if ok.sum() >= 3:
                ph = np.unwrap(np.angle(gi / mean[a, pol]))
                slope[a, pol] = np.degrees(np.polyfit(freq[ok], ph, 1)[0])
    out[f"{obs}_{ch}"] = dict(mean=mean, slope=slope, nok=nf, nchan=g.shape[1], path=p)
    print(obs, ch, g.shape[1], os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(p))))))

np.savez(sys.argv[2], **{k: np.array(v, dtype=object) for k, v in out.items()})
print(len(out), "tables")
