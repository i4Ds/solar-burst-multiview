"""Checks of solarburst.residual on synthetic light curves and a tiny MS.

    python tests/test_residual.py
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import numpy as np

from solarburst import residual as R


def synthetic(nt=600, n=50, seed=1):
    rng = np.random.default_rng(seed)
    t = np.arange(nt) * 0.5
    slow = 100.0 + 10.0 * np.sin(2 * np.pi * t / 120.0)[:, None] * np.ones((1, n))
    noise = rng.normal(0, 1.0, (nt, n))
    bursts = np.zeros((nt, n))
    bursts[200, 3] = 30.0            # 0.5 s burst
    bursts[300:304, 7] = 20.0        # 2 s burst
    x = (slow + noise + bursts).astype(np.float32)
    x[100:110, 10] = np.nan          # flagged stretch
    return x, bursts, noise


def test_slow_removed_bursts_kept():
    x, bursts, noise = synthetic()
    w = R._window_samples(15.0, 0.5)
    assert w == 31
    r = R.residual_real(x, w, clip_sigma=5.0)
    # slow part gone: residual rms close to the injected noise away from bursts
    quiet = np.ones_like(r, dtype=bool)
    quiet[195:310] = False
    assert abs(np.nanstd(r[quiet]) - 1.0) < 0.1, np.nanstd(r[quiet])
    # bursts kept at nearly full height
    assert r[200, 3] > 27, r[200, 3]
    assert np.all(r[300:304, 7] > 17), r[300:304, 7]
    # flags stay flags
    assert np.all(np.isnan(r[100:110, 10]))


def test_numpy_equals_bottleneck():
    if R._bn is None:
        print("bottleneck not installed: skipped")
        return
    x, _, _ = synthetic(nt=400, n=20)
    a = R.centred_nanmedian(x, 31, 8, use_bottleneck=True)
    b = R.centred_nanmedian(x, 31, 8, use_bottleneck=False)
    assert np.allclose(a, b, equal_nan=True, atol=1e-4)


def test_ms_roundtrip():
    """Grid round trip through casacore on a minimal MS."""
    try:
        from casacore.tables import default_ms, table
    except ImportError:
        print("casacore not installed: skipped")
        return
    tmp = Path(tempfile.mkdtemp())
    try:
        ms = str(tmp / "t.ms")
        nt, nant, nchan, npol = 120, 4, 3, 4
        pairs = [(i, j) for i in range(nant) for j in range(i + 1, nant)]
        nrow = nt * len(pairs)
        t = default_ms(ms)
        t.close()
        from casacore.tables import makearrcoldesc
        t = table(ms, readonly=False, ack=False)
        t.addcols(makearrcoldesc("DATA", 0j, valuetype="complex", ndim=2, shape=[nchan, npol]))
        t.addcols(makearrcoldesc("CORRECTED_DATA", 0j, valuetype="complex", ndim=2, shape=[nchan, npol]))
        t.addrows(nrow)
        times = np.repeat(4.9e9 + 0.5 * np.arange(nt), len(pairs))
        a1 = np.tile([p[0] for p in pairs], nt)
        a2 = np.tile([p[1] for p in pairs], nt)
        rng = np.random.default_rng(0)
        d = (50 + rng.normal(0, 1, (nrow, nchan, npol)) + 1j * (5 + rng.normal(0, 1, (nrow, nchan, npol)))).astype(np.complex64)
        spike_row = 60 * len(pairs) + 2
        d[spike_row, 1, 0] += 40 + 40j
        t.putcol("TIME", times)
        t.putcol("ANTENNA1", a1)
        t.putcol("ANTENNA2", a2)
        t.putcol("CORRECTED_DATA", d)
        t.putcol("FLAG", np.zeros((nrow, nchan, npol), dtype=bool))
        t.close()
        info = R.residual_ms(ms, chan_chunk=2, log=lambda *a: None)
        assert info["window_samples"] == 31 and info["ntimes"] == nt
        t = table(ms, ack=False)
        r = t.getcol("RESIDUAL_DATA")
        t.close()
        assert abs(r[spike_row, 1, 0].real - 40) < 4 and abs(r[spike_row, 1, 0].imag - 40) < 4
        others = np.delete(r.reshape(nrow, -1), spike_row, axis=0)
        assert abs(np.std(others.real) - 1) < 0.15 and abs(np.mean(others.real)) < 0.1
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")
