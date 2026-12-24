"""Which tiles the P-AIRCARS self-calibration kept, per run (final selfcal_*_ch_<ch>.gcal).

A tile counts as thrown out when all its solutions in the final gain table are flagged.
Positions in metres east/north of the array centre (ITRF -> local ENU at the MWA).

    python selfcal_tiles.py <channel> <run tag> [<run tag> ...] > tiles.csv
"""
import glob
import os
import sys

import numpy as np
from casacore.tables import table

ch = sys.argv[1]
O = f"/scratch/{os.environ['USER']}/paircars/out"
lat, lon = np.radians(-26.703319), np.radians(116.67081)
print("run,ant,name,east_m,north_m,flagged")
for t in sys.argv[2:]:
    f = sorted(glob.glob(f"{O}/{t}/*/*_target/caltables/selfcal_*_ch_{ch}.gcal"))[0]
    b = table(f, ack=False)
    fl, a = b.getcol("FLAG"), b.getcol("ANTENNA1")
    b.close()
    an = table(f + "/ANTENNA", ack=False)
    pos, names = an.getcol("POSITION"), an.getcol("NAME")
    an.close()
    d = pos - pos.mean(0)
    e = -np.sin(lon) * d[:, 0] + np.cos(lon) * d[:, 1]
    n = -np.sin(lat) * np.cos(lon) * d[:, 0] - np.sin(lat) * np.sin(lon) * d[:, 1] + np.cos(lat) * d[:, 2]
    bad = set(a[fl.reshape(len(a), -1).all(1)])
    for i in range(len(pos)):
        print(f"{t},{i},{names[i]},{e[i]:.1f},{n[i]:.1f},{int(i in bad)}")
