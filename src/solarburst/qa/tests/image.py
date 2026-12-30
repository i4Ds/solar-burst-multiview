"""B8. The final images: brightness, flux, dynamic range, polarisation, the two
channels of a pair, position, and the image files themselves.

The beam-corrected RA/Dec images (pbcor_images) are measured; the Sun's centre
and radius come from the ephemeris at the image time, so nothing depends on a
particular day.
"""
from __future__ import annotations

import re

import numpy as np

from solarburst.qa.core import ERROR, FAIL, INFO, PASS, WARN, Result, Skip, check
from solarburst.qa.measure import (quiet_flux_within, centroid_offset_rsun, correlation_on_disk, disk_flux_jy, dynamic_range,
                                   flux_within, read_map, sun_at, tb_kelvin)
from solarburst.qa.run import requested_times


def _time_key(p) -> str:
    m = re.search(r"time_([\d.]+)", p.name)
    return m.group(1) if m else p.name


def _frames(run, ch):
    """Beam-corrected images of a channel, one per time step."""
    imgs = run.pbcor_images(ch)
    if not imgs:
        raise Skip("no beam-corrected images")
    return imgs


def _burst_frames(frames, lim) -> dict:
    """Frames whose Stokes I peak is quiet_sun.burst_peak_factor times the median
    peak of the channel's frames or more: a short burst (1 Dec 2015, 160-161 MHz,
    03:51:24: a compact, circularly polarised source at the north-west limb for
    one 10 s frame). {path: peak / median}. Needs at least 5 frames."""
    if len(frames) < 5:
        return {}
    peaks = {p: float(np.nanmax(read_map(p).data)) for p in frames}
    med = float(np.median(list(peaks.values())))
    f = lim["quiet_sun"]["burst_peak_factor"]
    return {p: v / med for p, v in peaks.items() if med > 0 and v >= f * med}


def _burst_result(r: Result, ratio: float, what: str) -> Result:
    """A failed or warned test in a burst frame: a warning that names the burst."""
    if r.status == PASS:
        return r
    r.status = WARN
    r.message = (f"burst frame (peak {ratio:.2f} x the median frame): {what}; "
                 "not a calibration error" + (f"; {r.message}" if r.message else ""))
    return r


def _not_detected(m, lim, w, what):
    """Fix 1 (31 Dec 2026, André): when the quiet disk is lost in the noise (disk median
    of I below polarisation.disk_detect_min times the off-disk noise), else None:
    - INFO "not measurable" if a bright source is in the map (brightest point within
      quiet_sun.flux_radius_rsun at least polarisation.peak_min_snr times the noise):
      a noise storm hides the disk (18 Dec 2024 192-226 MHz; 26 Nov 2024, every channel,
      brightest point 100-4000 times the noise), so the disk level, flux and centroid
      follow the storm and the noise;
    - FAIL if there is no such source either: the map shows no Sun (18 Dec 2024
      239-289 MHz, brightest point 3-5 times the noise)."""
    from solarburst.qa.measure import disk_detection, disk_mask, off_disk_rms
    det = disk_detection(m, lim)
    k = lim["polarisation"]["disk_detect_min"]
    if det >= k:
        return None
    rms = off_disk_rms(m, lim)
    d = m.data[disk_mask(m, lim, lim["quiet_sun"]["flux_radius_rsun"])]
    d = d[np.isfinite(d)]
    snr = float(d.max() / rms) if d.size and rms > 0 else float("nan")
    smin = lim["polarisation"]["peak_min_snr"]
    detail = {"disk_over_noise": det, "peak_over_noise": snr}
    if snr >= smin:
        return Result(INFO, w, None, f"disk median of I ≥ {k:g} x the off-disk noise", "",
                      f"disk not detected (disk median of I = {det:.2f} x the off-disk noise) behind a bright "
                      f"source ({snr:.0f} x the noise); {what} not measurable", detail)
    return Result(FAIL, w, round(snr, 1), f"disk ≥ {k:g} or a source ≥ {smin:g} x the off-disk noise", "",
                  f"no Sun in the map: disk median {det:.2f} and brightest point {snr:.1f} x the off-disk noise",
                  detail)


def _where(ch, p, n):
    return f"ch {ch} {run_mhz(ch):.2f} MHz" + (f" {_time_key(p)}" if n > 1 else "")


def run_mhz(ch):
    return 1.28 * ch


@check("I01", "Quiet-Sun brightness temperature", step="B8.4", kind="calibration")
def peak_tb(run, lim):
    """What: the brightness temperature of the quiet Sun in each frame: the
    quiet_sun.tb_ref_percentile percentile of the positive Stokes I pixels
    within quiet_sun.tb_ref_radius_rsun of the Sun's centre (Rayleigh-Jeans,
    with the map's restoring beam). The brightest pixel is reported too, but not
    judged.

    Why: the quiet Sun at metre wavelengths is about 0.5-1.5 million K. A level
    far outside that range means a wrong flux scale (calibrator, attenuation)
    or a bad map. A burst or noise storm is a real solar source and can be much
    brighter (1 Dec 2015, 216 MHz, 03:49:44: 3.6 MK at the north-west limb); it
    covers a few beams, so the percentile does not follow it.

    Passes when: the level lies inside quiet_sun.tb_peak_K (warn and fail ranges).

    Not measurable (INFO) when the quiet disk is not detected behind a bright
    source; a map with neither disk nor source fails ("no Sun in the map"). In a burst
    frame (peak at least quiet_sun.burst_peak_factor times the channel's median
    frame) a level outside the range is a warning that names the burst: 26 Mar 2015,
    160.00 and 161.28 MHz failed only in the burst frames (31 Dec 2026, André).

    Walkthrough: A4 (units), B8.4 (make the image)."""
    from solarburst.qa.measure import disk_mask
    q = lim["quiet_sun"]
    c = q["tb_peak_K"]
    out = []
    for ch in run.channels:
        frames = _frames(run, ch)
        burst = _burst_frames(frames, lim)
        for p in frames:
            m = read_map(p)
            nd = _not_detected(m, lim, _where(ch, p, len(frames)), "quiet-Sun level")
            if nd:
                out.append(nd)
                continue
            d = np.nan_to_num(m.data)[disk_mask(m, lim, q["tb_ref_radius_rsun"])]
            pos = d[d > 0]
            if not pos.size:
                out.append(Result(ERROR, _where(ch, p, len(frames)), None, "", "MK", "no positive pixel on the disk"))
                continue
            t = tb_kelvin(float(np.percentile(pos, q["tb_ref_percentile"])), m)
            tpk = tb_kelvin(float(d.max()), m)
            r = Result.compare_range(t / 1e6, tuple(x / 1e6 for x in c["warn"]),
                                     tuple(x / 1e6 for x in c["fail"]), _where(ch, p, len(frames)), "MK",
                                     "{:.2f}", message=f"brightest pixel {tpk / 1e6:.2f} MK (not judged)")
            out.append(_burst_result(r, burst[p], "the burst raises the disk level") if p in burst else r)
    return out


@check("I02", "Total flux against a quiet-Sun disk", step="B8.5", kind="calibration")
def disk_flux(run, lim):
    """What: the flux density within quiet_sun.flux_radius_rsun of the Sun's
    centre, against a uniform disk of quiet_sun.disk_radius_rsun at the two
    temperatures of quiet_sun.disk_tb_K.

    Why: the peak can be right while the flux scale is wrong (or the reverse),
    for example if the attenuation of the calibrator scan was not corrected.

    Passes when: the measured flux lies between the two disk fluxes, widened
    by quiet_sun.flux_factor. Not measurable (INFO) when the quiet disk is not
    detected behind a bright source (18 Dec 2024 192-226 MHz, down to -21 700 kJy);
    a map with neither disk nor source fails ("no Sun in the map").

    Walkthrough: B3.6 (attenuation), B8.5 (primary beam)."""
    q = lim["quiet_sun"]
    out = []
    for ch in run.channels:
        frames = _frames(run, ch)
        for p in frames:
            m = read_map(p)
            nd = _not_detected(m, lim, _where(ch, p, len(frames)), "disk flux")
            if nd:
                out.append(nd)
                continue
            s = flux_within(m, lim, q["flux_radius_rsun"])
            _, _, rsun = sun_at(m.time, lim["site"], lim["sun"]["radius_km"])
            lo, hi = (disk_flux_jy(t, q["disk_radius_rsun"] * rsun, m.freq_hz) for t in q["disk_tb_K"])
            fw, ff = q["flux_factor"]["warn"], q["flux_factor"]["fail"]
            out.append(Result.compare_range(s / 1e3, (lo / fw / 1e3, hi * fw / 1e3), (lo / ff / 1e3, hi * ff / 1e3),
                                            _where(ch, p, len(frames)), "kJy", "{:.1f}",
                                            f"disk at {q['disk_tb_K'][0] / 1e6:g}-{q['disk_tb_K'][1] / 1e6:g} MK:"
                                            f" {lo / 1e3:.1f}-{hi / 1e3:.1f} kJy"))
    return out


@check("I03", "Dynamic range", step="B8.4", kind="calibration")
def dyn_range(run, lim):
    """What: the Stokes I peak over the rms of the map outside
    dynamic_range.exclude_arcmin of the peak (as P-AIRCARS calc_solar_image_stat).

    Why: residual calibration errors spread the Sun's flux over the whole map.
    A dynamic range well below that of other channels at similar frequencies
    marks a badly calibrated channel (98.56 MHz had the lowest, 175, on
    4 December 2015 as released).

    Passes when: the value is at least the warn limit of its frequency band in
    dynamic_range.bands.

    Walkthrough: B5.3 (what happens in one round), B8.4."""
    dr = lim["dynamic_range"]
    out = []
    for ch in run.channels:
        band = next(b for b in dr["bands"] if b["f_min_MHz"] <= run_mhz(ch) < b["f_max_MHz"])
        frames = _frames(run, ch)
        for p in frames:
            v = dynamic_range(read_map(p), dr["exclude_arcmin"])
            out.append(Result.compare_min(v, band["warn_below"], band["fail_below"], _where(ch, p, len(frames)),
                                          "", "{:.0f}"))
    return out


@check("I04", "Polarisation leakage in the final maps", step="B8.4", kind="calibration")
def map_leakage(run, lim):
    """What: two results per frame.
    (1) "I to V": the median |V|/I over the solar disk (pixels within
    polarisation.leakage_disk_rsun of the centre whose Stokes I is above half
    the disk median).
    (2) "V to Q/U": where the Sun has a circularly polarised source (a noise
    storm or burst: pixels with |V| at least polarisation.source_v_fraction of
    the I peak), the angle atan(hypot(slope_Q, slope_U)) from the slopes of Q
    and U against V over those pixels. Without such a source, the median |Q|/I
    and |U|/I over the disk instead.

    Why: the tests look for instrumental effects, never solar ones. A
    calibration error leaks part of Stokes I into V wherever the Sun is bright,
    which raises the disk median; a polarised source covers a few beams and
    leaves it unchanged. Linear polarisation does not reach us at these
    frequencies (Faraday rotation in the corona removes it), so Q or U that
    follows V on a source is a copy of V made by a wrong cross-hand phase (fix
    F23). The angle is about that phase error and does not depend on how bright
    or polarised the source is. (Before 24 Dec 2026 Q and U were judged by
    their brightest pixel over the I peak, which grows with the source: 1 Dec
    2015 196-241 MHz failed at 10-14 %, all from a noise storm whose U followed
    its V at about 30 degrees.)

    Passes when: the disk medians are at most polarisation.leakage_fraction and
    the angle is at most polarisation.v_to_linear_deg.

    Not measurable: when the quiet disk is lost in the noise (disk median of I
    below polarisation.disk_detect_min times the off-disk rms), the disk
    medians are noise over almost zero and the slopes are unstable; the frame
    gets "info: disk not detected, leakage not measurable" and no value.
    (Since 30 Dec 2026, André: 26 Nov 2024 202-239 MHz failed with "I to V"
    0.48-357 from a disk at 0.09-0.22 times the noise. The fault there is
    |V| > I at the storm itself, which test I12 checks.)

    Walkthrough: A5 (polarisation), B7."""
    from solarburst.qa.measure import disk_detection, disk_leakage, v_to_linear_angle
    if "Q" not in str(run.option("--pol", "I")).upper():
        raise Skip("Stokes I run")
    pol = lim["polarisation"]
    c, ca = pol["leakage_fraction"], pol["v_to_linear_deg"]
    out = []
    for ch in run.channels:
        frames = _frames(run, ch)
        for p in frames:
            w = _where(ch, p, len(frames))
            mi = read_map(p, "I")
            det = disk_detection(mi, lim)
            if not det >= pol["disk_detect_min"]:
                out.append(Result(INFO, w, None, f"disk median of I ≥ {pol['disk_detect_min']:g} x the off-disk "
                                  "noise", "", f"disk not detected (disk median of I = {det:.2f} x the off-disk "
                                  "noise); leakage not measurable", {"disk_over_noise": det}))
                continue
            m = {s: read_map(p, s).data for s in "QUV"}
            res = {s: disk_leakage(mi, m[s], lim) for s in "QUV"}
            out.append(Result.compare_max(res["V"][0], c["warn"], c["fail"], w + " I to V", "", "{:.3f}",
                                          f"V disk median {res['V'][0]:.2%} (brightest pixel {res['V'][1]:.1%}, "
                                          "not judged)"))
            ang, n, sq, su = v_to_linear_angle(mi, m["Q"], m["U"], m["V"], lim)
            if ang == ang:
                out.append(Result.compare_max(ang, ca["warn"], ca["fail"], w + " V to Q/U", "deg", "{:.1f}",
                                              f"polarised source, {n} pixels: Q = {sq:+.2f} V, U = {su:+.2f} V"))
            else:
                k = max("QU", key=lambda s: res[s][0])
                out.append(Result.compare_max(res[k][0], c["warn"], c["fail"], w + " I to Q/U", "", "{:.3f}",
                                              f"no polarised source; disk median Q {res['Q'][0]:.2%}, "
                                              f"U {res['U'][0]:.2%}"))
    return out


@check("I12", "Circular polarisation not above intensity at the brightest point", step="B8.4",
       kind="calibration")
def peak_polarisation(run, lim):
    """What: per frame, V/I at the brightest Stokes I pixel on the Sun (within
    quiet_sun.flux_radius_rsun), where that pixel is at least
    polarisation.peak_min_snr times the off-disk rms.

    Why: |V| can never be larger than I. A larger value is a fault in the
    calibration or the software, whatever the Sun does: a fully polarised noise
    storm gives |V/I| = 1 at most. 26 Nov 2024: -1.1 to -2.4 at 202-239 MHz at a
    storm 80-230 times above the noise; the same on 10 of 11 days from 2024-2026
    above 180 MHz and on none of 8 days from 2014-2015 (cause not confirmed;
    docs/deepdive-storm-days.md). I04 cannot see it there, because the quiet disk
    is below the noise.

    Passes when: |V/I| is at most the warn limit of polarisation.peak_v_over_i
    (1.0); fails above its fail limit (1.05). A frame whose brightest point is
    below polarisation.peak_min_snr times the noise is not judged (info).

    Walkthrough: A5 (polarisation), B7."""
    from solarburst.qa.measure import peak_v_over_i
    if "V" not in str(run.option("--pol", "I")).upper():
        raise Skip("no Stokes V in this run")
    pol = lim["polarisation"]
    c = pol["peak_v_over_i"]
    out = []
    for ch in run.channels:
        frames = _frames(run, ch)
        for p in frames:
            w = _where(ch, p, len(frames))
            vi, snr = peak_v_over_i(read_map(p, "I"), read_map(p, "V").data, lim)
            if not snr >= pol["peak_min_snr"]:
                out.append(Result(INFO, w, None, f"brightest point ≥ {pol['peak_min_snr']:g} x the noise", "",
                                  f"brightest point only {snr:.1f} x the off-disk noise; not judged",
                                  {"snr": snr, "v_over_i": vi}))
                continue
            r = Result.compare_max(abs(vi), c["warn"], c["fail"], w, "", "{:.2f}",
                                   f"V/I = {vi:+.2f} at the brightest point ({snr:.0f} x the off-disk noise)",
                                   {"snr": snr, "v_over_i": vi})
            if r.status == FAIL:
                r.message = "polarisation broken (|V| > I): " + r.message
            out.append(r)
    return out


def _pair_maps(run, a, b):
    fa = {_time_key(p): p for p in run.pbcor_images(a)}
    fb = {_time_key(p): p for p in run.pbcor_images(b)}
    return [(k, fa[k], fb[k]) for k in sorted(fa) if k in fb]


def _pair_bursts(run, a, b, lim) -> dict:
    """Fix 3 (31 Dec 2026, André): frames where either channel of the pair is a burst
    frame (_burst_frames). {time key: (channel, peak / median)}."""
    out = {}
    for ch in (a, b):
        for p, r in _burst_frames(run.pbcor_images(ch), lim).items():
            k = _time_key(p)
            if r > out.get(k, (None, 0.0))[1]:
                out[k] = (ch, r)
    return out


@check("I05", "Flux ratio of the two channels of a pair", step="B9", kind="calibration", fix="F11")
def pair_ratio(run, lim):
    """What: the flux of the higher channel of a pair over the lower one, within
    the flux radius, in the final beam-corrected maps, each map clipped at its
    disk level first (quiet_flux_within).

    Why: the two channels are 1.28 MHz apart. The quiet-Sun spectrum cannot
    change much over that, so their ratio is known in advance from the
    frequencies alone: (f_high / f_low) ** alpha with alpha in
    pair.spectral_index. A ratio outside that range is a calibration error in
    one of the two channels. This is how the lost calibrator flags were found
    (ratio 1.27 on 4 December 2015, 0.99 after the fix).

    Passes when: the ratio lies in the expected range widened by
    pair.ratio_tolerance. The clipping keeps solar sources out of the verdict:
    a noise storm or burst is a few beams wide and is cut to the disk level, and
    its spectrum can change over 1.28 MHz while the quiet Sun's cannot. A scale
    error on a whole channel still shows in full. (Before 29 Dec 2026 the maps
    were not clipped: 27 Aug 2014 196 MHz failed in its burst map, 04:19:55; a
    burst-frame warning then hid the instrumental 0.87 at 217 MHz in 11 of 28
    maps, because the noise storm there varies by more than the burst limit.)

    In a frame where either channel has a burst (peak at least
    quiet_sun.burst_peak_factor times that channel's median frame) a ratio outside
    the range is a warning that names the burst (31 Dec 2026, André: 26 Mar 2015,
    160-161 MHz, the bursts differ between the two channels). The other frames
    are judged as before, so a constant scale error still fails (0.80 there).

    Walkthrough: B9."""
    p = lim["pair"]
    if not run.pairs:
        raise Skip("no pair of neighbouring coarse channels")
    out = []
    for a, b in run.pairs:
        x = run_mhz(b) / run_mhz(a)
        lo, hi = sorted(x ** s for s in p["spectral_index"])
        tw, tf = p["ratio_tolerance"]["warn"], p["ratio_tolerance"]["fail"]
        maps = _pair_maps(run, a, b)
        bursts = _pair_bursts(run, a, b, lim)
        fr = lim["quiet_sun"]["flux_radius_rsun"]
        for k, pa, pb in maps:
            ma, mb = read_map(pa), read_map(pb)
            r = quiet_flux_within(mb, lim, fr) / quiet_flux_within(ma, lim, fr)
            raw = flux_within(mb, lim, fr) / flux_within(ma, lim, fr)
            res = Result.compare_range(r, (lo - tw, hi + tw), (lo - tf, hi + tf),
                                       f"pair {a}-{b}" + (f" {k}" if len(maps) > 1 else ""), "", "{:.3f}",
                                       f"expected {lo:.3f}-{hi:.3f} from the frequencies; "
                                       f"unclipped (with compact sources) {raw:.3f}, not judged")
            if k in bursts:
                res = _burst_result(res, bursts[k][1], f"burst at {run_mhz(bursts[k][0]):.2f} MHz")
            out.append(res)
    return out


@check("I06", "Same picture in the two channels of a pair", step="B9", kind="calibration")
def pair_correlation(run, lim):
    """What: the correlation of the two beam-corrected maps of a pair over the
    flux radius.

    Why: 1.28 MHz apart, the Sun looks the same. A low correlation means one
    channel shows a different picture (a calibration error that moves or
    distorts emission), even if the fluxes agree.

    Passes when: the correlation is at least pair.correlation. Each map is
    clipped at its disk level first, so a noise storm or burst (which can look
    different 1.28 MHz apart) does not decide the value. In a frame where either
    channel has a burst a low correlation is a warning that names the burst, as
    in I05 (26 Mar 2015, 160-161 MHz: lowest at the burst frames).

    Walkthrough: B9."""
    c = lim["pair"]["correlation"]
    if not run.pairs:
        raise Skip("no pair of neighbouring coarse channels")
    out = []
    for a, b in run.pairs:
        maps = _pair_maps(run, a, b)
        bursts = _pair_bursts(run, a, b, lim)
        for k, pa, pb in maps:
            v = correlation_on_disk(read_map(pa), read_map(pb), lim)
            res = Result.compare_min(v, c["warn"], c["fail"],
                                     f"pair {a}-{b}" + (f" {k}" if len(maps) > 1 else ""), "", "{:.3f}")
            if k in bursts:
                res = _burst_result(res, bursts[k][1], f"burst at {run_mhz(bursts[k][0]):.2f} MHz")
            out.append(res)
    return out


@check("I07", "Emission centred on the Sun", step="B8.6", kind="calibration", fix="F9")
def centroid(run, lim):
    """What: the distance between the centroid of the disk emission and the
    Sun's centre from the ephemeris, in solar radii.

    Why: a phase error in the calibration shifts the whole map. Bright regions
    can pull the centroid off-centre a little, but a large offset means the
    position is wrong.

    The map is clipped at the disk level first
    (quiet_sun.centroid_ref_percentile), so a compact bright source such as a
    noise storm does not pull the centroid.

    Passes when: the offset is at most quiet_sun.centroid_offset_rsun. In a
    burst frame (peak at least quiet_sun.burst_peak_factor times the channel's
    median frame) a larger offset is a warning: the burst pulls the centroid
    for that frame only, while a calibration error moves every frame. Not
    measurable (INFO) when the quiet disk is not detected behind a bright source;
    a map with neither disk nor source fails ("no Sun in the map").

    Walkthrough: B5.2 (position of the Sun), B8.6 (solar coordinates)."""
    c = lim["quiet_sun"]["centroid_offset_rsun"]
    out = []
    for ch in run.channels:
        frames = _frames(run, ch)
        burst = _burst_frames(frames, lim)
        for p in frames:
            m = read_map(p)
            nd = _not_detected(m, lim, _where(ch, p, len(frames)), "centroid")
            if nd:
                out.append(nd)
                continue
            v = centroid_offset_rsun(m, lim)
            r = Result.compare_max(v, c["warn"], c["fail"], _where(ch, p, len(frames)), "R_sun", "{:.2f}")
            out.append(_burst_result(r, burst[p], "the burst pulls the centroid") if p in burst else r)
    return out


@check("I08", "Image time after the settling seconds of the scan", step="B8.4", kind="software")
def image_time(run, lim):
    """What: the start time of each final image (DATE-OBS) against the start of the
    Sun data plus data.quack_s, and against the end of the --timerange given to
    P-AIRCARS.

    Why: the first seconds of a scan are not usable while the instrument settles
    (18 Dec 2024, 88 MHz: the first integration 10 times too high, steady after
    3 s), and P-AIRCARS drops data.quack_s there. An image that starts earlier
    holds those seconds. An image label off in time also places the map at the
    wrong time against other instruments (walkthrough: 03:52:26.5 in the header,
    03:52:25.5 in the logged command).

    Passes when: every image starts at or after the data start plus data.quack_s,
    and no later than the requested end. DATE-OBS is the centre of the image's
    first time bin (8 Dec 2015: 03:36:46.5 for the bin 03:36:45.5-47.5), so the
    image starts images.time_bin_max_s / 2 earlier at most (P-AIRCARS averages
    the Sun data over at most 2 s). The data start is the first integration
    of the Sun data (its centre minus half an integration), or the observation
    start in the metafits (DATE-OBS) when the data are no longer kept. Before
    31 Dec 2026 (André) the start was judged against the requested start, with
    images.time_before_start_s of allowance: P-AIRCARS cuts the imaging data 2 s
    before the requested start, so frame 1 of every 2024-2026 day (04:00:03.4 for
    04:00:04) failed, although it starts after the settling seconds
    (docs/deepdive-storm-days.md, part 2 step 4).

    Walkthrough: B2.4, B8.4, open questions."""
    from astropy import units as u
    from astropy.time import Time
    req = requested_times(run)
    q = lim["data"]["quack_s"]
    if run.sun_input_ms:
        from solarburst.qa.run import ms_times
        t = ms_times(run.sun_input_ms[0])
        dt = float(np.median(np.diff(t))) if len(t) > 1 else 0.0
        t0, src = Time((t[0] - dt / 2) / 86400, format="mjd"), "first integration"
    elif run.option("--target_metafits") and run.sun_metafits.exists():
        from astropy.io import fits
        t0, src = Time(fits.getheader(run.sun_metafits)["DATE-OBS"]), "observation start (metafits)"
    else:
        raise Skip("no Sun data and no metafits")
    first = t0 + q * u.s
    half = lim["images"]["time_bin_max_s"] / 2 * u.s
    slack = 1e-3 * u.s       # astropy time arithmetic is not exact
    out = []
    for ch in run.channels:
        for p in run.images(ch) or run.pbcor_images(ch):   # older runs keep only pbcor
            t = read_map(p).time
            ok = t - half >= first - slack and (req is None or t <= req[1] + slack)
            out.append(Result(PASS if ok else FAIL, f"ch {ch} {p.name}", t.isot[11:22],
                              f"start ≥ {first.isot[11:21]} ({src} {t0.isot[11:21]} + {q:g} s; "
                              f"start = time - {half.value:g} s)"
                              + (f" to {req[1].isot[11:19]}" if req is not None else "")))
    return out


@check("I13", "Image frames of 10 s", step="B8.4", kind="software")
def frame_step(run, lim):
    """What: the step between the start times (DATE-OBS) of consecutive final images
    of each channel, against images.frame_step_s.

    Why: the recipe asks P-AIRCARS for 10 s images, and the movies, bursts and
    activity are read in those frames. On the 2024-2026 days P-AIRCARS made 13
    frames of 12-14 s over the 167 s scan, not 16 of 10 s (31 Dec 2026, André:
    "do 10s images only").

    Passes when: every step lies within images.frame_step_s plus or minus one
    integration of the Sun data (data.integration_s). Steps of 9.9-10.1 s pass
    (8 Dec 2015); 12-14 s fail (18 Dec 2024).

    Walkthrough: B8.4 (make the image)."""
    want = float(lim["images"]["frame_step_s"])
    tol = float(lim["data"]["integration_s"]) + 1e-3
    out = []
    for ch in run.channels:
        imgs = run.images(ch) or run.pbcor_images(ch)
        ts = sorted({read_map(p).time.unix for p in imgs})
        if len(ts) < 2:
            continue
        d = np.diff(ts)
        bad = d[np.abs(d - want) > tol]
        worst = float(d[np.argmax(np.abs(d - want))])
        out.append(Result(PASS if not bad.size else FAIL, f"ch {ch} {run_mhz(ch):.2f} MHz", round(worst, 2),
                          f"{want:g} ± {tol:.1f} s", "s",
                          f"{len(ts)} frames; steps {d.min():.1f}-{d.max():.1f} s"
                          + (f"; {bad.size} of {d.size} outside" if bad.size else "")))
    if not out:
        raise Skip("fewer than two images per channel")
    return out


def _cutout_size(want: tuple[int, int], cdelt_deg: float, rsun: float) -> tuple[int, int]:
    """Map size after P-AIRCARS cutout_image (same integer steps as its code)."""
    if rsun <= 0:
        return want
    half = int((rsun * 2 * 16.0 / 60.0 / cdelt_deg) / 2)
    hx = min(half, want[0] // 2)
    hy = min(hx, want[1] // 2)
    return (2 * hx, 2 * hy)


@check("I09", "Image size as requested", step="B8.4", kind="software")
def image_size(run, lim):
    """What: the pixel size of each final image against the -size given to
    WSClean in the imaging log of that channel.

    Why: the walkthrough found a final image with 290 pixels across where 294
    were asked for. A different grid changes the pixel scale assumed later
    (flux sums, helioprojective maps).

    P-AIRCARS then cuts every final map to 2 x cutout_rsun solar radii
    (16 arcmin each) around the centre (`cutout_image` in image_utils.py),
    so a map larger than that is expected to come out smaller: 26 Mar 2015,
    133.12 MHz, 376 pixels at 52.7 arcsec asked, 364 kept.

    Passes when: NAXIS1 and NAXIS2 equal the requested size, or the
    P-AIRCARS cutout of it (software.cutout_rsun).

    Walkthrough: B8.4, open questions."""
    rsun = float(lim["software"].get("cutout_rsun", 10.0))
    out = []
    for ch in run.channels:
        log = run.logs / f"imaging_{run.sun_obsid}_ch_{ch}.log"
        if not log.exists():
            continue
        m = re.findall(r"wsclean .*?-size (\d+) (\d+)", log.read_text(errors="replace"))
        if not m:
            continue
        want = tuple(int(x) for x in m[-1])
        for p in run.images(ch) or run.pbcor_images(ch):   # same grid after beam correction
            h = read_map(p).header
            got = (int(h["NAXIS1"]), int(h["NAXIS2"]))
            exp = _cutout_size(want, abs(float(h["CDELT1"])), rsun)
            out.append(Result(PASS if got in (want, exp) else FAIL, f"ch {ch} {p.name}", f"{got[0]}×{got[1]}",
                              f"{want[0]}×{want[1]}" + (f" (cutout {exp[0]}×{exp[1]})" if exp != want else "")))
    return out


@check("I10", "Beam-corrected map aligned with the map", step="B8.5", kind="software")
def pbcor_aligned(run, lim):
    """What: the centroid of the Sun (emission above half the peak) in each map
    and in its primary-beam corrected version, both with the same grid header;
    the difference in pixels.

    Why: correcting for the primary beam divides by a pattern that hardly
    changes across the Sun; it must not move anything. The walkthrough found
    the beam-corrected maps shifted by one pixel. A shift with an unchanged
    header misplaces the Sun by the pixel size (about an arcminute).

    Passes when: the two grids have the same reference pixel and position, and
    the centroids differ by at most software.pixel_shift pixels.

    Walkthrough: B8.5 (correct for the primary beam), open questions."""
    from solarburst.qa.measure import centroid_pixels
    tol = lim["software"]["pixel_shift"]
    out = []
    for ch in run.channels:
        im = {_time_key(p): p for p in run.images(ch)}
        for p in run.pbcor_images(ch):
            k = _time_key(p)
            if k not in im:
                continue
            a, b = read_map(im[k]), read_map(p)
            where = f"ch {ch}" + (f" {k}" if len(im) > 1 else "")
            same = all(abs(((a.header[key] - b.header[key]) + 180) % 360 - 180) < 1e-4
                       for key in ("CRPIX1", "CRPIX2", "CRVAL1", "CRVAL2"))
            if not same or a.data.shape != b.data.shape:
                out.append(Result(WARN, where, "", "same grid", "", "different grid headers: compared on the sky by I07"))
                continue
            (xa, ya), (xb, yb) = centroid_pixels(a, lim), centroid_pixels(b, lim)
            d = float(np.hypot(xb - xa, yb - ya))
            out.append(Result(PASS if d <= tol else FAIL, where, round(d, 2), f"≤ {tol}", "pixels",
                              f"shift x {xb - xa:+.2f}, y {yb - ya:+.2f} pixels"))
    if not out and not any(run.images(ch) for ch in run.channels):
        raise Skip("the run kept no maps before beam correction (older P-AIRCARS)")
    return out


@check("I11", "Solar radius in the solar-coordinate maps", step="B8.6", kind="software")
def rsun_header(run, lim):
    """What: the solar radius written in the helioprojective map headers
    (RSUN_OBS, arcsec) against the ephemeris at the map time.

    Why: the Sun's angular radius changes by 3 % over a year. Code that assumes
    a fixed value (958″ instead of 973″ on 4 December 2015) misplaces the limb
    and every radius-based measurement.

    Passes when: the two agree within software.rsun_fraction.

    Walkthrough: B8.6 (convert to solar coordinates), open questions."""
    out = []
    for ch in run.channels:
        for p in run.hpc_images(ch):
            h = read_map(p).header
            if "RSUN_OBS" not in h:
                out.append(Result(WARN, f"ch {ch} {p.name}", None, "", "", "no RSUN_OBS in the header"))
                continue
            from astropy.time import Time
            _, _, r = sun_at(Time(h["DATE-OBS"]), lim["site"], lim["sun"]["radius_km"])
            v = float(h["RSUN_OBS"]) / (r * 3600) - 1
            out.append(Result.compare_max(abs(v), lim["software"]["rsun_fraction"], lim["software"]["rsun_fraction"],
                                          f"ch {ch}", "", "{:.4f}",
                                          f"header {float(h['RSUN_OBS']):.1f}″, ephemeris {r * 3600:.1f}″"))
    return out
