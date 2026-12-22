"""6σ burst detection on Sharma residual T_B cubes (paper §4.3).

For each pixel the light-curve scale ``σ`` is a MAD estimate so the bursts
themselves do not inflate the threshold. A sample is a detection when it
exceeds both 6σ (time) and 5 σ_map (off-Sun rms of that frame) and belongs
to a connected island of at least ``min_pix`` pixels. Burst *counts* are
the number of non-contiguous runs along time, then scaled by the inverse
beam area so a change in PSF across 108–240 MHz does not look like a
change in burst rate (Figure 7(A)).
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import label

from solarburst.maps import pixels_per_beam


def mad_std(a: NDArray, axis: int = 0) -> NDArray:
    med = np.nanmedian(a, axis=axis, keepdims=True)
    return np.squeeze(1.4826 * np.nanmedian(np.abs(a - med), axis=axis, keepdims=True), axis=axis)


def _radius_arcsec(ny: int, nx: int, cell_arcsec: float) -> NDArray:
    yy, xx = np.mgrid[0:ny, 0:nx]
    sx = (xx - (nx - 1) / 2.0) * cell_arcsec
    sy = (yy - (ny - 1) / 2.0) * cell_arcsec
    return np.hypot(sx, sy)


def _n_runs(det: NDArray) -> NDArray:
    """Rising-edge count along time. ``det`` is ``(T, Y, X)`` bool."""
    t = det.astype(np.int8)
    pad = np.zeros((1,) + t.shape[1:], dtype=np.int8)
    return (np.diff(np.concatenate([pad, t], axis=0), axis=0) == 1).sum(axis=0)


def _filter_islands(det: NDArray, min_pix: int) -> NDArray:
    if min_pix <= 1:
        return det
    kept = np.zeros_like(det)
    for i in range(det.shape[0]):
        if not det[i].any():
            continue
        lab, n = label(det[i])
        if n == 0:
            continue
        sizes = np.bincount(lab.ravel())
        keep = np.where((sizes >= min_pix) & (np.arange(sizes.size) != 0))[0]
        if keep.size:
            kept[i] = np.isin(lab, keep)
    return kept


def _filter_psf(det: NDArray, data: NDArray, thr: NDArray, npix_beam: float, frac: float = 0.5) -> NDArray:
    """Keep islands at least ``frac`` of the area a point source would have.

    A Gaussian beam of peak P is above a threshold T over ``npix_beam * ln(P/T)``
    pixels (``npix_beam`` = beam area 2πσxσy in pixels). An island much smaller
    than that is narrower than the PSF (paper §4.3, criterion 3).
    """
    kept = np.zeros_like(det)
    for i in range(det.shape[0]):
        if not det[i].any():
            continue
        lab, n = label(det[i])
        for k in range(1, n + 1):
            m = lab == k
            vals = np.where(m, data[i], -np.inf)
            j = np.unravel_index(int(np.argmax(vals)), vals.shape)
            expected = npix_beam * np.log(max(data[i][j] / thr[i][j], 1.0))
            if m.sum() >= max(1.0, frac * expected):
                kept[i] |= m
    return kept


def run_lengths(det: NDArray) -> NDArray:
    """Histogram of run lengths along time: ``out[k]`` = number of runs of k frames.

    Paper §4.4: a burst's duration is the number of contiguous time slices
    above threshold at a pixel.
    """
    t = det.astype(np.int8)
    pad = np.zeros((1,) + t.shape[1:], dtype=np.int8)
    d = np.diff(np.concatenate([pad, t, pad], axis=0), axis=0).reshape(t.shape[0] + 1, -1)
    lengths: list[NDArray] = []
    for j in np.flatnonzero((d == 1).any(axis=0)):
        starts = np.flatnonzero(d[:, j] == 1)
        ends = np.flatnonzero(d[:, j] == -1)
        lengths.append(ends - starts)
    if not lengths:
        return np.zeros(1, dtype=np.int64)
    return np.bincount(np.concatenate(lengths))


def island_catalogue(
    data: NDArray, det: NDArray, sig_map: NDArray, frame_index: NDArray, cell_arcsec: float
) -> list[dict]:
    """One row per island per frame: peak position (arcsec from centre), peak, size."""
    ny, nx = data.shape[1:]
    rows: list[dict] = []
    for i in range(det.shape[0]):
        if not det[i].any():
            continue
        lab, n = label(det[i])
        for k in range(1, n + 1):
            m = lab == k
            vals = np.where(m, data[i], -np.inf)
            y, x = np.unravel_index(int(np.argmax(vals)), vals.shape)
            rows.append({
                "frame": int(frame_index[i]),
                "x_arcsec": float((x - (nx - 1) / 2.0) * cell_arcsec),
                "y_arcsec": float((y - (ny - 1) / 2.0) * cell_arcsec),
                "peak": float(data[i, y, x]),
                "peak_snr_map": float(data[i, y, x] / sig_map[i]),
                "npix": int(m.sum()),
            })
    return rows


@dataclass
class BurstMaps:
    counts: NDArray
    rms: NDArray
    quiet_mean: NDArray
    burst_mean: NDArray
    radio_mask: NDArray
    sigma_map: float
    npix_beam: float
    n_frames: int
    n_detected: int
    min_pix: int = 3
    durations: NDArray | None = None
    events: list[dict] | None = None
    frame_index: NDArray | None = None
    burst_rms: NDArray | None = None


def detect(
    cube: NDArray,
    *,
    bmaj_deg: float,
    bmin_deg: float,
    cell_arcsec: float = 25.0,
    nsigma_time: float = 6.0,
    nsigma_map: float = 5.0,
    min_pix: int | str = 3,
    offsun_arcsec: float = 1800.0,
    noise_clip: float = 5.0,
    ref_npix_beam: float | None = None,
    floor: float = 1.0,
    jump_mad: float | None = None,
) -> BurstMaps:
    """Return count / rms / mean maps from a residual cube (K, or Jy/beam).

    ``min_pix="beam"`` keeps only islands at least one beam in area;
    ``min_pix="psf"`` keeps islands at least half the area a point source of
    the same peak would have above the same threshold (both readings of paper
    §4.3, criterion 3); an integer keeps islands of at least that many pixels.
    ``floor`` is in the cube's unit: frames whose peak |value| is below it are
    empty, and it is the smallest per-pixel σ (1 K for Sharma's cubes; use a
    small value such as 1e-6 for Jy/beam).

    Frame cut (paper §4.2, "~8% showed abrupt jumps"): frames whose off-Sun σ
    exceeds ``noise_clip`` × median are dropped; with ``jump_mad`` set, also
    frames above median + ``jump_mad`` × MAD of the off-Sun σ.
    ``burst_rms`` is the temporal rms of the detected samples only (Fig. 7B
    caption: "1σ temporal variation map of the 6σ and above features").
    """
    good = np.nanmax(np.abs(cube), axis=(1, 2)) > floor
    frame_index = np.flatnonzero(good)
    data = np.asarray(cube[good], dtype=np.float32)
    if data.size == 0:
        raise ValueError("residual cube has no non-zero frames")
    ny, nx = data.shape[1], data.shape[2]
    radius = _radius_arcsec(ny, nx, cell_arcsec)
    off = radius > offsun_arcsec

    def _frame_sigma(frame: NDArray) -> float:
        pix = frame[off]
        med = np.nanmedian(pix)
        return float(1.4826 * np.nanmedian(np.abs(pix - med)))

    sig_map = np.array([_frame_sigma(fr) for fr in data])
    keep = sig_map < (np.nanmedian(sig_map) * noise_clip)
    if jump_mad is not None:
        med = np.nanmedian(sig_map)
        mad = 1.4826 * np.nanmedian(np.abs(sig_map - med))
        keep &= sig_map < med + jump_mad * mad
    data = data[keep]
    sig_map = sig_map[keep]
    frame_index = frame_index[keep]
    npix_b = pixels_per_beam(bmaj_deg, bmin_deg, cell_arcsec)
    psf_rule = min_pix == "psf"
    if min_pix == "beam":
        min_pix = int(np.ceil(npix_b))
    min_pix = 1 if psf_rule else int(min_pix)
    sig_pix = mad_std(data, axis=0)
    sig_pix = np.where(sig_pix < floor, floor, sig_pix)

    det = (
        (data > (nsigma_time * sig_pix)[None, :, :])
        & (data > (nsigma_map * sig_map)[:, None, None])
        & (data > 0)
    )
    if psf_rule:
        thr = np.maximum((nsigma_time * sig_pix)[None, :, :], (nsigma_map * sig_map)[:, None, None])
        det = _filter_psf(det, data, thr, npix_b)
    else:
        det = _filter_islands(det, min_pix)
    raw = _n_runs(det).astype(np.float64)
    scale = (ref_npix_beam / npix_b) if ref_npix_beam else 1.0
    counts = raw * scale

    rms = np.nanstd(data, axis=0)
    quiet = np.where(~det, data, np.nan)
    burst = np.where(det, data, np.nan)
    with np.errstate(all="ignore"):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            quiet_mean = np.nanmean(quiet, axis=0)
            burst_mean = np.nanmean(burst, axis=0)
            burst_rms = np.nanstd(burst, axis=0)
    quiet_mean = np.where(np.isfinite(quiet_mean), quiet_mean, 0.0)
    burst_mean = np.where(np.isfinite(burst_mean), burst_mean, 0.0)

    sigma = float(np.nanmedian(sig_map))
    radio_mask = radius < 1600.0
    return BurstMaps(
        counts=counts,
        rms=rms,
        quiet_mean=quiet_mean,
        burst_mean=burst_mean,
        radio_mask=radio_mask,
        sigma_map=sigma,
        npix_beam=npix_b,
        n_frames=int(data.shape[0]),
        n_detected=int(det.sum()),
        min_pix=min_pix,
        durations=run_lengths(det),
        events=island_catalogue(data, det, sig_map, frame_index, cell_arcsec),
        frame_index=frame_index,
        burst_rms=np.where(np.isfinite(burst_rms), burst_rms, 0.0),
    )
