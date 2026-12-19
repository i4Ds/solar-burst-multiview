"""Checks of solarburst.bursts.detect on a synthetic Jy/beam cube.

    python tests/test_bursts.py
"""

from __future__ import annotations

import numpy as np

from solarburst.bursts import detect


def cube_with_bursts(peak=0.3):
    rng = np.random.default_rng(0)
    T, N, cell, bm = 300, 200, 25.0, 0.0525
    cube = rng.normal(0, 0.01, (T, N, N)).astype(np.float32)
    yy, xx = np.mgrid[0:N, 0:N]
    s = bm * 3600 / cell / 2.355

    def blob(y, x, a):
        return a * np.exp(-((yy - y) ** 2 + (xx - x) ** 2) / (2 * s**2))

    cube[50] += blob(100, 110, peak)
    cube[51] += blob(100, 110, peak)   # 1 s burst
    cube[120] += blob(80, 90, peak)    # 0.5 s burst
    cube[200, 30, 30] += 0.5           # one-pixel spike
    return cube, bm, cell


def test_rules():
    cube, bm, cell = cube_with_bursts()
    for rule in ("beam", "psf"):
        m = detect(cube, bmaj_deg=bm, bmin_deg=bm, cell_arcsec=cell, min_pix=rule, floor=1e-6)
        frames = sorted({e["frame"] for e in m.events})
        assert frames == [50, 51, 120], (rule, frames)
    # a 10σ burst fails the literal beam rule but passes the PSF rule
    cube, bm, cell = cube_with_bursts(peak=0.10)
    beam = detect(cube, bmaj_deg=bm, bmin_deg=bm, cell_arcsec=cell, min_pix="beam", floor=1e-6)
    psf = detect(cube, bmaj_deg=bm, bmin_deg=bm, cell_arcsec=cell, min_pix="psf", floor=1e-6)
    assert len(beam.events) == 0, beam.events
    assert sorted({e["frame"] for e in psf.events}) == [50, 51, 120], psf.events


if __name__ == "__main__":
    test_rules()
    print("test_rules ok")
