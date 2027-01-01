"""Measurements shared by the tests. Each function does one thing and says how.

Conventions
- Frequencies in Hz inside the code, MHz in messages.
- Brightness temperatures in kelvin; messages show MK.
- Angles in degrees unless the name says otherwise.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

K_B = 1.380649e-23        # J/K
C = 299792458.0           # m/s
JY = 1e-26                # W m^-2 Hz^-1


# ------------------------------------------------------------------ the Sun
def sun_at(time, site: dict, radius_km: float):
    """Apparent (topocentric GCRS) RA/Dec of the Sun and its angular radius.

    GCRS, not ICRS: ICRS is centred on the solar-system barycentre, which puts
    the Sun several arcseconds off. Returns (ra_deg, dec_deg, radius_deg)."""
    import astropy.units as u
    from astropy.coordinates import EarthLocation, get_body
    loc = EarthLocation(lon=site["lon_deg"] * u.deg, lat=site["lat_deg"] * u.deg, height=site["height_m"] * u.m)
    s = get_body("sun", time, location=loc)
    r = np.degrees(np.arcsin(radius_km / s.distance.to(u.km).value))
    return float(s.ra.deg), float(s.dec.deg), float(r)


# ------------------------------------------------------------------- images
@dataclass
class Map:
    """One plane of a FITS image, with what the tests need to know about it."""
    path: Path
    data: np.ndarray          # 2-D, Jy/beam
    header: dict
    wcs: object               # celestial astropy WCS (None for helioprojective maps)
    freq_hz: float
    time: object              # astropy Time of DATE-OBS
    bmaj_deg: float
    bmin_deg: float
    pix_deg: float

    @property
    def beam_pixels(self) -> float:
        """Area of the restoring beam in pixels (Gaussian: pi bmaj bmin / 4 ln 2)."""
        return np.pi * self.bmaj_deg * self.bmin_deg / (4 * np.log(2)) / self.pix_deg ** 2

    @property
    def beam_sr(self) -> float:
        return np.pi * np.radians(self.bmaj_deg) * np.radians(self.bmin_deg) / (4 * np.log(2))


STOKES = {"I": 1, "Q": 2, "U": 3, "V": 4}


def read_map(path: Path, stokes: str = "I") -> Map:
    """Read one Stokes plane of a WSClean/P-AIRCARS FITS image."""
    from astropy.io import fits
    from astropy.time import Time
    from astropy.wcs import WCS
    with fits.open(path) as h:
        hd = h[0].header
        data = np.asarray(h[0].data, dtype=float)
    plane = 0
    for ax in range(1, hd["NAXIS"] + 1):
        if hd.get(f"CTYPE{ax}", "").upper() == "STOKES":
            v0, dv, p0 = hd[f"CRVAL{ax}"], hd.get(f"CDELT{ax}", 1), hd.get(f"CRPIX{ax}", 1)
            plane = int(round((STOKES[stokes] - v0) / dv + p0 - 1))
            if not 0 <= plane < hd[f"NAXIS{ax}"]:
                raise ValueError(f"{path.name} has no Stokes {stokes}")
    d = data.reshape(-1, data.shape[-2], data.shape[-1])
    d = d[plane] if d.shape[0] > 1 else d[0]
    freq = next((hd[f"CRVAL{a}"] for a in range(1, hd["NAXIS"] + 1)
                 if hd.get(f"CTYPE{a}", "").upper().startswith("FREQ")), hd.get("RESTFRQ", np.nan))
    try:
        wcs = WCS(hd).celestial if "RA" in hd.get("CTYPE1", "") else None
    except Exception:  # noqa: BLE001
        wcs = None
    return Map(Path(path), d, dict(hd), wcs, float(freq), Time(hd["DATE-OBS"]),
               float(hd["BMAJ"]), float(hd["BMIN"]), abs(float(hd["CDELT1"])))


def sun_pixels(m: Map, lim: dict):
    """Pixel position (x, y) of the Sun's centre in an RA/Dec map and its radius in pixels."""
    ra, dec, r = sun_at(m.time, lim["site"], lim["sun"]["radius_km"])
    x, y = m.wcs.world_to_pixel_values(ra, dec)
    return float(x), float(y), r / m.pix_deg


def disk_mask(m: Map, lim: dict, radius_rsun: float) -> np.ndarray:
    x0, y0, rpix = sun_pixels(m, lim)
    yy, xx = np.indices(m.data.shape)
    return (xx - x0) ** 2 + (yy - y0) ** 2 <= (radius_rsun * rpix) ** 2


def flux_within(m: Map, lim: dict, radius_rsun: float) -> float:
    """Flux density (Jy) within `radius_rsun` of the Sun's centre: the sum of the
    map (Jy/beam) over those pixels divided by the beam area in pixels."""
    d = np.nan_to_num(m.data)
    return float(d[disk_mask(m, lim, radius_rsun)].sum() / m.beam_pixels)


def disk_level(m: Map, lim: dict) -> float:
    """The disk level of a map (Jy/beam): within the flux radius, the
    quiet_sun.centroid_ref_percentile percentile of the positive pixels."""
    msk = disk_mask(m, lim, lim["quiet_sun"]["flux_radius_rsun"])
    d = np.nan_to_num(m.data)
    pos = d[msk & (d > 0)]
    return float(np.percentile(pos, lim["quiet_sun"]["centroid_ref_percentile"])) if pos.size else float(d.max())


def quiet_flux_within(m: Map, lim: dict, radius_rsun: float) -> float:
    """Flux density (Jy) within `radius_rsun`, with the map clipped at its disk
    level (disk_level) first. A compact bright source (noise storm, burst; a few
    beams) is cut to the disk level and adds almost nothing, so the value follows
    the quiet Sun; a scale error on the whole channel changes it fully."""
    d = np.clip(np.nan_to_num(m.data), None, disk_level(m, lim))
    return float(d[disk_mask(m, lim, radius_rsun)].sum() / m.beam_pixels)


def tb_kelvin(jy_per_beam: float, m: Map) -> float:
    """Rayleigh-Jeans brightness temperature of a value in Jy/beam:
    T = S c^2 / (2 k f^2 Omega_beam)."""
    return jy_per_beam * JY * C ** 2 / (2 * K_B * m.freq_hz ** 2 * m.beam_sr)


def disk_flux_jy(tb_k: float, radius_deg: float, freq_hz: float) -> float:
    """Flux density of a uniform disk of brightness temperature tb_k (Rayleigh-Jeans)."""
    omega = np.pi * np.radians(radius_deg) ** 2
    return 2 * K_B * tb_k * freq_hz ** 2 / C ** 2 * omega / JY


def dynamic_range(m: Map, exclude_arcmin: float) -> float:
    """Peak over the rms of the pixels farther than `exclude_arcmin` from the peak
    (the definition of P-AIRCARS calc_solar_image_stat)."""
    d = np.nan_to_num(m.data)
    py, px = np.unravel_index(np.argmax(d), d.shape)
    yy, xx = np.indices(d.shape)
    far = np.hypot(xx - px, yy - py) * m.pix_deg * 60 > exclude_arcmin
    rms = np.sqrt(np.mean(d[far] ** 2)) if far.any() else np.nan
    return float(d.max() / rms)


def centroid_offset_rsun(m: Map, lim: dict, level: float = 0.5) -> float:
    """Distance of the centroid of the disk emission from the Sun's centre, in
    solar radii. Within the flux radius, the map is clipped at its
    quiet_sun.centroid_ref_percentile percentile (the disk level), and the
    centroid is taken over the pixels above `level` x that level, weighted with
    the clipped map. A compact bright source (a noise storm or burst, a few beams
    wide) is clipped to the disk level, so it cannot pull the centroid; a
    calibration error moves the whole disk and still shows. (Before 22 Dec 2026:
    above `level` x the peak, unclipped; 1 Dec 2015 197-218 MHz then gave 0.9 R_sun
    from a noise storm at the north-west limb.)"""
    x0, y0, rpix = sun_pixels(m, lim)
    msk = disk_mask(m, lim, lim["quiet_sun"]["flux_radius_rsun"])
    d = np.nan_to_num(m.data) * msk
    pos = d[msk & (d > 0)]
    ref = float(np.percentile(pos, lim["quiet_sun"]["centroid_ref_percentile"])) if pos.size else float(d.max())
    w_all = np.clip(d, 0, ref)
    sel = d >= level * ref
    yy, xx = np.indices(d.shape)
    w = w_all[sel]
    return float(np.hypot((xx[sel] * w).sum() / w.sum() - x0, (yy[sel] * w).sum() / w.sum() - y0) / rpix)


def disk_leakage(mi: Map, mq: np.ndarray, lim: dict) -> tuple[float, float]:
    """(median |S| / I over the pixels on the solar disk, brightest |S| over the
    Stokes I peak). The median is taken within
    polarisation.leakage_disk_rsun of the centre, I above half the disk median),
    and the brightest |S| over the Stokes I peak, for one Stokes plane S given as
    an array on the same grid. Leakage from a calibration error copies a
    fraction of I into S everywhere I is bright, so the disk median shows it; a
    polarised source on the Sun (a noise storm) covers a few beams and leaves the
    median unchanged."""
    msk = disk_mask(mi, lim, lim["polarisation"]["leakage_disk_rsun"])
    i = np.nan_to_num(mi.data)
    s = np.abs(np.nan_to_num(mq))
    on = msk & (i > 0)
    if not on.any():
        return float("nan"), float("nan")
    on &= i >= 0.5 * float(np.median(i[on]))
    peak_msk = disk_mask(mi, lim, lim["quiet_sun"]["flux_radius_rsun"])
    return float(np.median(s[on] / i[on])), float(s[peak_msk].max() / i[peak_msk].max())


def v_to_linear_angle(mi: Map, mq: np.ndarray, mu: np.ndarray, mv: np.ndarray, lim: dict):
    """Leakage of circular into linear polarisation at a polarised source on the
    Sun, as an angle. Over the pixels within quiet_sun.flux_radius_rsun whose |V|
    is at least polarisation.source_v_fraction of the Stokes I peak, the
    least-squares slopes of Q and U against V; the angle is atan(hypot(slope_Q,
    slope_U)) in degrees, about the cross-hand phase error. It does not depend on
    how bright or how polarised the source is. Returns (angle, number of pixels,
    slope_Q, slope_U); angle is nan when there are fewer than
    polarisation.source_min_pixels such pixels (no polarised source)."""
    pol = lim["polarisation"]
    msk = disk_mask(mi, lim, lim["quiet_sun"]["flux_radius_rsun"])
    i = np.nan_to_num(mi.data)
    ipk = float(i[msk].max()) if msk.any() else 0.0
    v, q, u = (np.nan_to_num(x) for x in (mv, mq, mu))
    sel = msk & (np.abs(v) >= pol["source_v_fraction"] * ipk)
    n = int(sel.sum())
    if ipk <= 0 or n < pol["source_min_pixels"]:
        return float("nan"), n, float("nan"), float("nan")
    vv = float((v[sel] ** 2).sum())
    sq = float((q[sel] * v[sel]).sum()) / vv
    su = float((u[sel] * v[sel]).sum()) / vv
    return float(np.degrees(np.arctan(np.hypot(sq, su)))), n, sq, su


def resample_onto(b: Map, a: Map) -> np.ndarray:
    """Map b sampled at the sky positions of a's pixels (bilinear), so two maps
    on different grids can be compared pixel by pixel."""
    from scipy.ndimage import map_coordinates
    yy, xx = np.indices(a.data.shape)
    ra, dec = a.wcs.pixel_to_world_values(xx, yy)
    bx, by = b.wcs.world_to_pixel_values(ra, dec)
    return map_coordinates(np.nan_to_num(b.data), [by, bx], order=1, cval=np.nan)


def correlation_on_disk(a: Map, b: Map, lim: dict, clip: bool = True) -> float:
    """Pearson correlation of two maps over the flux radius, b resampled onto a's
    grid. With clip, each map is first clipped at its disk level (disk_level), so a
    compact source (noise storm, burst) does not decide the value."""
    msk = disk_mask(a, lim, lim["quiet_sun"]["flux_radius_rsun"])
    bb = resample_onto(b, a)
    aa = np.nan_to_num(a.data)
    if clip:
        aa = np.clip(aa, None, disk_level(a, lim))
        bb = np.clip(bb, None, disk_level(b, lim))
    ok = msk & np.isfinite(bb)
    return float(np.corrcoef(aa[ok], bb[ok])[0, 1])


def centroid_pixels(m: Map, lim: dict, level: float = 0.5) -> tuple[float, float]:
    """Pixel position (x, y) of the centroid of the emission above level x peak,
    within the flux radius of the Sun."""
    d = np.nan_to_num(m.data) * disk_mask(m, lim, lim["quiet_sun"]["flux_radius_rsun"])
    sel = d >= level * d.max()
    yy, xx = np.indices(d.shape)
    w = d[sel]
    return float((xx[sel] * w).sum() / w.sum()), float((yy[sel] * w).sum() / w.sum())


# ------------------------------------------------------------------- tables
def read_caltable(path: Path, col: str = "CPARAM"):
    """Solutions of a CASA calibration table: (values, flags, antenna, channel frequencies)
    with values shaped (row, channel, correlation)."""
    from casacore.tables import table
    with table(str(path), ack=False) as t:
        v = t.getcol(col)
        f = t.getcol("FLAG")
        ant = t.getcol("ANTENNA1")
    with table(str(path) + "/SPECTRAL_WINDOW", ack=False) as s:
        freq = s.getcol("CHAN_FREQ")[0]
    return v, f, ant, freq


_S2C = np.array([[1, 1, 0, 0], [0, 0, 1, 1j], [0, 0, 1, -1j], [1, -1, 0, 0]])   # (I,Q,U,V) -> (XX,XY,YX,YY)


def leakage_effect(gains: np.ndarray) -> tuple[float, float] | None:
    """(brightness factor, change of V/I) that applying leakage gains causes.

    gains: (channel, antenna, 4) complex, NaN where flagged. The corrected data are
    D_p^-1 V D_q^-H; as a 4x4 matrix on (I, Q, U, V) that is one matrix per baseline.
    Returned: its I->I term, and its I->V term over I->I. The median over the baselines,
    not the mean: a few tiles with almost no gain dominate a mean (27 Aug 2014, 216.31 MHz:
    1.51 by the mean, 0.97 by the median, 0.90 measured in the maps). None when no channel
    has enough tiles."""
    out = []
    for a in gains:
        d = a.reshape(-1, 2, 2)
        ok = np.isfinite(a).all(-1) & (np.abs(np.linalg.det(np.nan_to_num(d))) > 1e-3)
        j = np.zeros_like(d)
        j[ok] = np.linalg.inv(d[ok])
        p, q = np.triu_indices(len(d), 1)
        s = ok[p] & ok[q]
        p, q = p[s], q[s]
        if len(p) < 20:
            continue
        k = np.einsum("pij,pkl->pikjl", j[p], j[q].conj()).reshape(-1, 4, 4)
        m = np.einsum("ij,pjk,kl->pil", np.linalg.inv(_S2C), k, _S2C).real
        out.append(np.median(m, 0))
    if not out:
        return None
    m = np.mean(out, 0)
    return float(m[0, 0]), float(m[3, 0] / m[0, 0])


def read_leakage_table(path: Path) -> np.ndarray | None:
    """Gains of a QuartiCal leakage table (.dcal), mean over the solution intervals:
    (channel, antenna, 4), NaN where flagged. None when the table holds no gains."""
    import warnings

    import zarr
    parts = sorted(Path(path).glob("D/D_*/gains"))
    if not parts:
        return None
    a = np.concatenate([zarr.open(str(g), mode="r")[...][:, :, :, 0] for g in parts], 1)
    f = np.concatenate([zarr.open(str(g.parent / "gain_flags"), mode="r")[...][..., 0] for g in parts], 1)
    a[f.astype(bool)] = np.nan
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)     # a tile flagged throughout
        return np.nanmean(a, 0)


def ms_channel_flags(ms: Path, nmax: int = 2_000_000):
    """Flagged fraction per fine channel of an MS, and the channel frequencies."""
    from casacore.tables import table
    with table(str(ms), ack=False) as t:
        n = min(t.nrows(), nmax)
        fl = t.getcol("FLAG", 0, n)
    with table(str(ms) + "/SPECTRAL_WINDOW", ack=False) as s:
        freq = s.getcol("CHAN_FREQ")[0]
    return fl.mean(axis=(0, 2)), freq


def ms_amplitude_spectrum(ms: Path, baseline_m: tuple, nmax: int = 2_000_000):
    """Median Stokes I amplitude ((XX+YY)/2) per fine channel over baselines whose
    length lies in `baseline_m`, unflagged data only."""
    from casacore.tables import table
    with table(str(ms), ack=False) as t:
        n = min(t.nrows(), nmax)
        uvw = t.getcol("UVW", 0, n)
        d = t.getcol("DATA", 0, n)
        fl = t.getcol("FLAG", 0, n)
    with table(str(ms) + "/SPECTRAL_WINDOW", ack=False) as s:
        freq = s.getcol("CHAN_FREQ")[0]
    blen = np.hypot(uvw[:, 0], uvw[:, 1])
    sel = (blen >= baseline_m[0]) & (blen <= baseline_m[1])
    i = 0.5 * (d[sel, :, 0] + d[sel, :, -1])
    bad = fl[sel, :, 0] | fl[sel, :, -1]
    a = np.where(bad, np.nan, np.abs(i))
    return np.nanmedian(a, axis=0), freq


def robust_sigma(x: np.ndarray) -> float:
    x = x[np.isfinite(x)]
    return float(1.4826 * np.median(np.abs(x - np.median(x)))) if x.size else float("nan")


def local_outliers(y: np.ndarray, window: int) -> np.ndarray:
    """How far each value lies from the median of its neighbours (itself excluded),
    in robust sigma of those differences."""
    n = len(y)
    ref = np.full(n, np.nan)
    h = window // 2
    for i in range(n):
        nb = [y[j] for j in range(max(0, i - h), min(n, i + h + 1)) if j != i and np.isfinite(y[j])]
        ref[i] = np.median(nb) if nb else np.nan
    diff = y - ref
    s = robust_sigma(diff)
    return np.abs(diff) / s if s and s == s else np.zeros(n)


def metafits_flagged_tiles(path: Path) -> list[str]:
    """Names of the tiles flagged in a metafits (TILEDATA Flag column)."""
    from astropy.io import fits
    with fits.open(path) as h:
        td = h["TILEDATA"].data
        names = td["TileName"]
        flag = td["Flag"]
    return sorted({str(n) for n, f in zip(names, flag) if f})


def off_disk_rms(m: Map, lim: dict) -> float:
    """rms of the map in the ring polarisation.noise_ring_rsun = [inner, outer]
    solar radii around the Sun's centre (Jy/beam). Far enough from the disk to
    hold no solar emission at these frequencies, close enough to be inside every
    map. nan when the ring is outside the map."""
    x0, y0, rpix = sun_pixels(m, lim)
    a, b = lim["polarisation"]["noise_ring_rsun"]
    yy, xx = np.indices(m.data.shape)
    r = np.hypot(xx - x0, yy - y0) / rpix
    d = m.data[(r >= a) & (r <= b)]
    d = d[np.isfinite(d)]
    return float(np.sqrt(np.mean(d ** 2))) if d.size else float("nan")


def disk_detection(m: Map, lim: dict) -> float:
    """The quiet disk against the noise: the median of Stokes I within
    polarisation.leakage_disk_rsun over off_disk_rms. Below
    polarisation.disk_detect_min the disk is lost in the noise (26 Nov 2024,
    202-289 MHz: 0.01-0.22, 41-49 % of the disk pixels negative)."""
    msk = disk_mask(m, lim, lim["polarisation"]["leakage_disk_rsun"])
    d = m.data[msk]
    d = d[np.isfinite(d)]
    rms = off_disk_rms(m, lim)
    return float(np.median(d) / rms) if d.size and rms > 0 else float("nan")


def peak_v_over_i(mi: Map, mv: np.ndarray, lim: dict) -> tuple[float, float]:
    """(V/I, I/noise) at the brightest Stokes I pixel within
    quiet_sun.flux_radius_rsun. noise is off_disk_rms."""
    msk = disk_mask(mi, lim, lim["quiet_sun"]["flux_radius_rsun"])
    i = np.where(msk, np.nan_to_num(mi.data, nan=-np.inf), -np.inf)
    k = np.unravel_index(np.argmax(i), i.shape)
    rms = off_disk_rms(mi, lim)
    return float(mv[k] / mi.data[k]), float(mi.data[k] / rms) if rms > 0 else float("nan")
