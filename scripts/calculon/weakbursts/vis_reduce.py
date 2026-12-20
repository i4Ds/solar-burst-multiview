#!/usr/bin/env python3
"""Reduce a measurement set to Stokes I per (time, baseline), averaged over channels.

For the visibility-level burst check (scripts/weakbursts_vis_check.py): no
imager, no deconvolution, no background subtraction. Writes an npz with
vis (nt, nb) complex64, nvalid (nt, nb), u, v, w (nb or nt×nb, wavelengths at the
mean frequency), times, phase centre.

    python vis_reduce.py MS OUT.npz [--column DATA]
"""

from __future__ import annotations

import argparse

import numpy as np
from casacore.tables import table

C = 299792458.0


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("ms")
    p.add_argument("out")
    p.add_argument("--column", default="DATA")
    a = p.parse_args()
    t = table(a.ms, ack=False)
    freq = table(f"{a.ms}/SPECTRAL_WINDOW", ack=False).getcol("CHAN_FREQ")[0]
    pc = table(f"{a.ms}/FIELD", ack=False).getcol("PHASE_DIR").ravel()
    nu0 = float(freq.mean())
    time = t.getcol("TIME")
    a1, a2 = t.getcol("ANTENNA1"), t.getcol("ANTENNA2")
    keep = a1 != a2
    ut = np.unique(time)
    bl = a1.astype(np.int64) * 1000 + a2
    ub = np.unique(bl[keep])
    ti = np.searchsorted(ut, time)
    bi = np.searchsorted(ub, bl)
    nt, nb = len(ut), len(ub)
    vis = np.zeros((nt, nb), np.complex64)
    nval = np.zeros((nt, nb), np.int16)
    uvw = np.zeros((nt, nb, 3), np.float32)
    step = 200_000
    for r0 in range(0, t.nrows(), step):
        n = min(step, t.nrows() - r0)
        d = t.getcol(a.column, r0, n)  # (n, nchan, npol)
        f = t.getcol("FLAG", r0, n)
        uv = t.getcol("UVW", r0, n)
        k = keep[r0 : r0 + n]
        I = 0.5 * (d[..., 0] + d[..., 3])
        good = ~(f[..., 0] | f[..., 3])
        s = np.where(good, I, 0).sum(axis=1)
        c = good.sum(axis=1)
        ii, jj = ti[r0 : r0 + n][k], bi[r0 : r0 + n][k]
        vis[ii, jj] = np.where(c[k] > 0, s[k] / np.maximum(c[k], 1), 0)
        nval[ii, jj] = c[k]
        uvw[ii, jj] = uv[k] * nu0 / C
        print(r0, flush=True)
    np.savez_compressed(a.out, vis=vis, nvalid=nval, uvw=uvw, time=ut, nu0=nu0, phase_dir=pc, baselines=ub,
                        column=a.column, ms=a.ms)
    print("done", nt, nb, nu0, np.degrees(pc), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
