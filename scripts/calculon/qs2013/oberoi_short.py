"""Solar flux density from the shortest baselines (Oberoi, Sharma & Rogers 2017, Solar Phys 292:75).

P-AIRCARS already computes this (paircars.utils.ds_utils.calc_dynamic_spectrum), but its
get_short_baselines takes the first 3 baselines in row order shorter than about 100 m (on 1 Dec
2015: Tile011-012/013/014, 55-71 m), where the Sun is partly resolved, while the paper works with
baselines of about 10 wavelengths. Here the same P-AIRCARS code runs with its baseline choice
replaced at run time by the NMAX shortest baselines between unflagged tiles, or the NMAX
baselines closest to a given length in wavelengths. No P-AIRCARS file is
changed.

    python oberoi_short.py <target ms> <metafits> <outdir> [nmax] [baseline length in wavelengths]
"""
import json
import os
import sys

import numpy as np
import paircars.utils.ds_utils as du

ms, metafits, outdir = sys.argv[1:4]
nmax = int(sys.argv[4]) if len(sys.argv) > 4 else 6
# optional 5th argument: baseline length in wavelengths to aim at (the paper: about 10);
# without it the shortest baselines are taken
target_wl = float(sys.argv[5]) if len(sys.argv) > 5 else None
os.makedirs(outdir, exist_ok=True)


def shortest_baselines(msname, max_uv=100.0, nmax_ignored=3, **kw):
    from casatools import table

    tb = table()
    tb.open(msname)
    uvw = tb.getcol("UVW")
    a1 = tb.getcol("ANTENNA1")
    a2 = tb.getcol("ANTENNA2")
    flag = tb.getcol("FLAG")  # (pol, chan, row)
    tb.close()
    tb.open(msname + "/ANTENNA")
    names = tb.getcol("NAME")
    tb.close()
    fr = flag.mean(axis=(0, 1))
    L = np.hypot(uvw[0], uvw[1])
    stats = {}
    for i, j, l, f in zip(a1, a2, L, fr):
        if i == j:
            continue
        s = stats.setdefault((int(i), int(j)), [[], []])
        s[0].append(l)
        s[1].append(f)
    rows = sorted((np.median(v[0]), k, np.mean(v[1])) for k, v in stats.items())
    if target_wl is not None:
        tb.open(msname + "/SPECTRAL_WINDOW")
        lam = 299792458.0 / float(np.mean(tb.getcol("CHAN_FREQ")))
        tb.close()
        rows = sorted(rows, key=lambda r: abs(r[0] - target_wl * lam))
    chosen = [(l, k, f) for l, k, f in rows if f < 0.1][:nmax]
    info = [dict(baseline=[names[k[0]], names[k[1]]], ant=list(k), length_m=round(float(l), 2),
                 flagged=round(float(f), 3)) for l, k, f in chosen]
    json.dump(info, open(f"{outdir}/baselines.json", "w"), indent=1)
    print("baselines:", info, flush=True)
    return [list(k) for _, k, _ in chosen]


du.get_short_baselines = shortest_baselines
print(du.calc_dynamic_spectrum(ms, metafits, outdir, n_threads=int(os.environ.get("SLURM_CPUS_PER_TASK", 2))))
print("OBEROI_OK")
