"""Impulsive part of the visibilities: V_i(t) = V(t) - running median (paper §4.1).

Sharma et al. 2022 (ApJ 937, 99), §4.1: per baseline and frequency, a running
median over 15 s is subtracted from the real and imaginary light curves
separately, after outliers beyond 5σ are removed from the light curve.

Here the 5σ clip is two-pass: a first running median gives a residual whose
MAD sets σ for that light curve; samples beyond ``clip_sigma`` σ are left out
of the second running median. They are still in the output residual (they are
the bursts). Flagged samples are left out of both medians. A sample whose
window has fewer than ``min_count`` valid samples gets no background and is
flagged in the output.

This module needs only numpy and python-casacore so it runs in the P-AIRCARS
environment on calculon. ``bottleneck`` is used when installed (fast,
NaN-aware moving median); otherwise a chunked numpy version gives the same
numbers more slowly.

    python -m solarburst.residual MS --in-column CORRECTED_DATA \\
        --out-column RESIDUAL_DATA --window 15 --clip 5
"""

from __future__ import annotations

import argparse
import sys
import time as _time

import numpy as np
from numpy.typing import NDArray

try:  # optional
    import bottleneck as _bn
except ImportError:  # pragma: no cover - depends on the environment
    _bn = None


# --------------------------------------------------------------------------
# Core: moving median along axis 0 of a 2-D float array with NaN = missing
# --------------------------------------------------------------------------


def _window_samples(window_s: float, cadence_s: float) -> int:
    w = max(1, int(round(window_s / cadence_s)))
    return w + 1 if w % 2 == 0 else w


def centred_nanmedian(x: NDArray, width: int, min_count: int, *, use_bottleneck: bool | None = None) -> NDArray:
    """Centred moving median along axis 0, ignoring NaN.

    ``x`` is ``(T, N)``. Window ``width`` is odd. Where fewer than
    ``min_count`` finite samples fall in the window the result is NaN. At the
    two ends the window is truncated, not mirrored.
    """
    if width % 2 == 0:
        raise ValueError("width must be odd")
    h = width // 2
    x = np.asarray(x, dtype=np.float32)
    t, n = x.shape
    use_bn = (_bn is not None) if use_bottleneck is None else use_bottleneck
    if use_bn and _bn is None:
        raise RuntimeError("bottleneck requested but not installed")
    if use_bn:
        pad = np.full((h, n), np.nan, dtype=np.float32)
        out = _bn.move_median(np.concatenate([x, pad], axis=0), window=width, min_count=min_count, axis=0)
        return np.asarray(out[h:], dtype=np.float32)

    from numpy.lib.stride_tricks import sliding_window_view

    pad = np.full((h, n), np.nan, dtype=np.float32)
    xp = np.concatenate([pad, x, pad], axis=0)
    out = np.empty((t, n), dtype=np.float32)
    # keep each temporary below ~256 MB
    step = max(1, int(64e6 // max(1, t * width)))
    import warnings

    for j in range(0, n, step):
        view = sliding_window_view(xp[:, j : j + step], width, axis=0)  # (T, step, width)
        cnt = np.isfinite(view).sum(axis=-1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(view, axis=-1)
        med[cnt < min_count] = np.nan
        out[:, j : j + step] = med
    return out


def residual_real(
    x: NDArray,
    width: int,
    *,
    clip_sigma: float | None = 5.0,
    min_count: int | None = None,
    use_bottleneck: bool | None = None,
) -> NDArray:
    """``x - background`` for real light curves ``x`` of shape ``(T, N)``.

    NaN in ``x`` marks flagged samples; they stay NaN in the output.
    """
    x = np.asarray(x, dtype=np.float32)
    if min_count is None:
        min_count = width // 4 + 1
    bg = centred_nanmedian(x, width, min_count, use_bottleneck=use_bottleneck)
    if clip_sigma is not None:
        r = x - bg
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(r, axis=0)
            sig = 1.4826 * np.nanmedian(np.abs(r - med), axis=0)
        out_lier = np.abs(r - med) > clip_sigma * sig
        out_lier &= np.isfinite(sig) & (sig > 0)
        if out_lier.any():
            xc = np.where(out_lier, np.nan, x)
            bg2 = centred_nanmedian(xc, width, min_count, use_bottleneck=use_bottleneck)
            # a window emptied by the clip keeps the first-pass background
            bg = np.where(np.isfinite(bg2), bg2, bg)
    return x - bg


def residual_complex(
    v: NDArray,
    width: int,
    *,
    clip_sigma: float | None = 5.0,
    min_count: int | None = None,
    use_bottleneck: bool | None = None,
) -> NDArray:
    """Re and Im treated independently, as in the paper. ``v`` is ``(T, ...)``."""
    shape = v.shape
    flat = v.reshape(shape[0], -1)
    re = residual_real(flat.real, width, clip_sigma=clip_sigma, min_count=min_count, use_bottleneck=use_bottleneck)
    im = residual_real(flat.imag, width, clip_sigma=clip_sigma, min_count=min_count, use_bottleneck=use_bottleneck)
    return (re + 1j * im).astype(np.complex64).reshape(shape)


# --------------------------------------------------------------------------
# Rows of a measurement set <-> (time, baseline) grid
# --------------------------------------------------------------------------


def row_grid(time: NDArray, antenna1: NDArray, antenna2: NDArray) -> tuple[NDArray, NDArray, int, int, float]:
    """Time and baseline index per row, grid size, and cadence in seconds."""
    times, ti = np.unique(np.round(np.asarray(time, dtype=np.float64), 3), return_inverse=True)
    key = antenna1.astype(np.int64) * 65536 + antenna2.astype(np.int64)
    _, bi = np.unique(key, return_inverse=True)
    if times.size > 1:
        cadence = float(np.median(np.diff(times)))
    else:
        cadence = 1.0
    nt, nb = times.size, int(bi.max()) + 1
    if np.unique(ti.astype(np.int64) * nb + bi).size != ti.size:
        raise ValueError("more than one row per (time, baseline); split by field/spw first")
    return ti, bi, nt, nb, cadence


def residual_rows(
    data: NDArray,
    flag: NDArray,
    ti: NDArray,
    bi: NDArray,
    nt: int,
    nb: int,
    width: int,
    *,
    clip_sigma: float | None = 5.0,
    min_count: int | None = None,
    use_bottleneck: bool | None = None,
) -> tuple[NDArray, NDArray]:
    """Residual for MS rows ``data`` ``(nrow, nchan, npol)``; returns (residual, flag)."""
    nrow, nchan, npol = data.shape
    grid = np.full((nt, nb, nchan, npol), np.nan + 1j * np.nan, dtype=np.complex64)
    vals = np.where(flag, np.nan + 1j * np.nan, data).astype(np.complex64)
    grid[ti, bi] = vals
    res = residual_complex(grid, width, clip_sigma=clip_sigma, min_count=min_count, use_bottleneck=use_bottleneck)
    out = res[ti, bi]
    bad = ~np.isfinite(out.real) | ~np.isfinite(out.imag)
    out[bad] = 0
    return out, flag | bad


def residual_ms(
    ms: str,
    *,
    in_column: str = "CORRECTED_DATA",
    out_column: str = "RESIDUAL_DATA",
    window_s: float = 15.0,
    clip_sigma: float | None = 5.0,
    chan_chunk: int = 8,
    update_flags: bool = True,
    use_bottleneck: bool | None = None,
    log=print,
) -> dict:
    """Write ``out_column`` = running-median residual of ``in_column`` into ``ms``.

    The measurement set is changed in place: work on a copy. FLAG is OR-ed with
    samples that got no background when ``update_flags`` is true.
    """
    from casacore.tables import makearrcoldesc, table

    t = table(ms, readonly=False, ack=False)
    try:
        ti, bi, nt, nb, cadence = row_grid(t.getcol("TIME"), t.getcol("ANTENNA1"), t.getcol("ANTENNA2"))
        width = _window_samples(window_s, cadence)
        shape = t.getcell(in_column, 0).shape
        nchan, npol = shape
        if out_column not in t.colnames():
            cd = makearrcoldesc(
                out_column, 0j, valuetype="complex", ndim=2, shape=list(shape),
                datamanagertype="StandardStMan", datamanagergroup=out_column,
                comment=f"{in_column} minus {window_s:g} s running median",
            )
            t.addcols(cd)
        log(f"{ms}: {nt} times x {nb} baselines, cadence {cadence:.3f} s, window {width} samples, {nchan} chan, {npol} pol")
        nflag_new = 0
        for c0 in range(0, nchan, chan_chunk):
            c1 = min(nchan, c0 + chan_chunk)
            t0 = _time.time()
            blc, trc = [c0, 0], [c1 - 1, npol - 1]
            data = t.getcolslice(in_column, blc, trc)
            flag = t.getcolslice("FLAG", blc, trc)
            out, newflag = residual_rows(
                data, flag, ti, bi, nt, nb, width, clip_sigma=clip_sigma, use_bottleneck=use_bottleneck
            )
            t.putcolslice(out_column, out.astype(np.complex64), blc, trc)
            if update_flags:
                nflag_new += int((newflag & ~flag).sum())
                t.putcolslice("FLAG", newflag, blc, trc)
            log(f"  channels {c0}-{c1 - 1}: {_time.time() - t0:.1f} s")
        t.putcolkeyword(out_column, "SOLARBURST", {
            "in_column": in_column, "window_s": window_s, "window_samples": width,
            "clip_sigma": -1.0 if clip_sigma is None else float(clip_sigma),
        })
        return {"ntimes": nt, "nbaselines": nb, "cadence_s": cadence, "window_samples": width, "new_flags": nflag_new}
    finally:
        t.close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("ms")
    p.add_argument("--in-column", default="CORRECTED_DATA")
    p.add_argument("--out-column", default="RESIDUAL_DATA")
    p.add_argument("--window", type=float, default=15.0, help="running-median window in seconds")
    p.add_argument("--clip", type=float, default=5.0, help="outlier clip in sigma; <=0 for none")
    p.add_argument("--chan-chunk", type=int, default=8)
    p.add_argument("--no-flag-update", action="store_true")
    a = p.parse_args(argv)
    info = residual_ms(
        a.ms, in_column=a.in_column, out_column=a.out_column, window_s=a.window,
        clip_sigma=a.clip if a.clip > 0 else None, chan_chunk=a.chan_chunk,
        update_flags=not a.no_flag_update,
    )
    print(info, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
