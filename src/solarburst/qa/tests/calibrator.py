"""B3. The calibrator: its flags, bandpass, cross-hand phase and image.

The calibrator source is whatever the calibrator observation's metafits names;
its position and size come from configs/qa/calibrators.yaml.
"""
from __future__ import annotations

import numpy as np

from solarburst.qa.core import FAIL, INFO, PASS, SKIP, WARN, Result, Skip, check
from solarburst.qa.measure import (local_outliers, ms_amplitude_spectrum, ms_channel_flags, read_caltable,
                                   read_map)


def _need_calibrator(run):
    if not run.cal_obsid:
        raise Skip("no calibrator in this run (self-calibration only)")


@check("C01", "Calibrator identified", step="B3.3", kind="calibration")
def calibrator_known(run, lim):
    """What: the calibrator's name in its metafits is found in
    configs/qa/calibrators.yaml.

    Why: the calibrator tests need the source's position and size. A calibrator
    that is not in the list is never compared against anything, so this is
    reported first.

    Passes when: the name or one of its aliases matches an entry.

    Walkthrough: B3.3 (the sky model of the calibrator)."""
    _need_calibrator(run)
    c = run.calibrator
    return Result(PASS if c else WARN, f"calibrator {run.cal_obsid}", run.cal_name,
                  "an entry of calibrators.yaml", "",
                  f"entry {c['key']}" if c else "not in calibrators.yaml: add it (position, extent)")


@check("C02", "Calibrator flags kept in the bandpass", step="B3.4", kind="software", fix="F11")
def calibrator_flags_kept(run, lim):
    """What: every fine channel that is flagged in the calibrator data given to
    P-AIRCARS must be flagged in the calibrator bandpass of every solving
    round (the round tables in the work folder).

    Why: P-AIRCARS as released removed the existing flags before the second
    bandpass round, including flags set on purpose (interference) and broken
    tiles. The bandpass of those channels was then computed from the
    interference and, after polarisation self-calibration, made 98.56 MHz 27 %
    brighter than its neighbour 97.28 MHz on 4 December 2015. This test finds
    that bug, or any later one that loses flags, without imaging anything.
    The final table in out/ cannot be used: P-AIRCARS fills its flagged
    channels from their neighbours, so it has no flags left.

    Passes when: in each round, each bandpass channel that falls inside a
    flagged input fine channel has at least calibrator.channel_flagged_fraction
    of its solutions flagged.

    Walkthrough: B3.4 (bandpass; the lost flags), B9."""
    _need_calibrator(run)
    if not run.cal_input_ms:
        raise Skip("calibrator input MS not found")
    thr = lim["calibrator"]["channel_flagged_fraction"]
    flag_in, f_in = ms_channel_flags(run.cal_input_ms[0])
    width = float(np.median(np.diff(f_in))) if len(f_in) > 1 else 0.0
    flagged_in = f_in[flag_in >= thr]
    out = []
    for ch in run.channels:
        rounds = run.cal_bandpass_rounds(ch)
        if not rounds:
            out.append(Result(SKIP, f"ch {ch}", None, "", "", "no round tables in the work folder"))
            continue
        for bp in rounds:
            rname = bp.stem.split("_t_")[-1].split("_", 2)[-1]          # e.g. "round_2"
            _, fl, _, f_bp = read_caltable(bp)
            check = [j for j, f in enumerate(f_bp) if np.any(np.abs(flagged_in - f) <= width / 2)]
            if not check:
                out.append(Result(INFO, f"ch {ch} {rname}", 0, "", "", "no flagged input channel here"))
                continue
            lost = [(f_bp[j] / 1e6, float(fl[:, j, :].mean())) for j in check if fl[:, j, :].mean() < thr]
            out.append(Result(FAIL if lost else PASS, f"ch {ch} {rname}", len(lost), "0 channels lost", "channels",
                              ("flags lost at " + ", ".join(f"{f:.3f} MHz ({s:.0%} flagged)" for f, s in lost))
                              if lost else f"{len(check)} flagged channel(s) kept"))
    return out


@check("C03", "Interference in the calibrator data", step="B3.2", kind="calibration", fix="F11")
def calibrator_interference(run, lim):
    """What: the median Stokes I amplitude of the calibrator per fine channel,
    over baselines of calibrator.baseline_m, against the median of its
    neighbouring channels (calibrator.interference_window_channels).

    Why: narrow-band interference (FM radio near 98 MHz, for example) adds
    power in a few fine channels. If those channels are not flagged, the
    calibrator bandpass is computed from the interference.

    Passes when: no unflagged fine channel lies more than
    calibrator.interference_sigma robust sigma from its neighbours.

    Walkthrough: B3.2 (mark bad calibrator data), A8 (interference)."""
    _need_calibrator(run)
    if not run.cal_input_ms:
        raise Skip("calibrator input MS not found")
    c = lim["calibrator"]
    out = []
    for ms in run.cal_input_ms:
        amp, freq = ms_amplitude_spectrum(ms, tuple(c["baseline_m"]))
        z = local_outliers(amp, c["interference_window_channels"])
        z[~np.isfinite(amp)] = 0.0          # flagged channels are not tested
        worst = float(np.nanmax(z)) if z.size else 0.0
        bad = [f"{freq[i] / 1e6:.3f}" for i in np.argsort(-z) if z[i] > c["interference_sigma"]["warn"]][:8]
        r = Result.compare_max(worst, c["interference_sigma"]["warn"], c["interference_sigma"]["fail"],
                               ms.name, "sigma", message=("unflagged outliers at " + ", ".join(bad) + " MHz")
                               if bad else "")
        out.append(r)
    return out


@check("C04", "Bandpass solutions flagged", step="B3.4", kind="calibration")
def bandpass_flagged(run, lim):
    """What: the share of flagged solutions in the calibrator bandpass of each
    coarse channel, over the tiles that are not flagged altogether.

    Why: a bandpass with many flagged solutions leaves those tiles and channels
    uncalibrated on the Sun.

    Passes when: the share is at most calibrator.bandpass_flagged_fraction.

    Walkthrough: B3.4, B3.5."""
    _need_calibrator(run)
    c = lim["calibrator"]["bandpass_flagged_fraction"]
    out = []
    for ch in run.channels:
        bp = run.cal_bandpass(ch)
        if bp is None:
            continue
        _, fl, ant, _ = read_caltable(bp)
        alive = ~np.array([fl[ant == a].all() for a in ant])
        share = float(fl[alive].mean()) if alive.any() else 1.0
        out.append(Result.compare_max(share, c["warn"], c["fail"], f"ch {ch}", "", "{:.2f}"))
    return out


@check("C05", "Bandpass amplitude smooth across fine channels", step="B3.4", kind="calibration", fix="F11")
def bandpass_smooth(run, lim):
    """What: the median bandpass amplitude over tiles, per fine channel, against
    the median of its neighbouring channels, as a fraction.

    Why: the instrument's bandpass changes slowly across a coarse channel. A
    channel that stands out was solved from bad data (interference, a lost
    flag) and passes that error to the Sun.

    Passes when: no channel differs from its neighbours by more than
    calibrator.bandpass_step.

    Walkthrough: B3.4, B3.5 (Figure B3.4: the last channels of 98.56 MHz)."""
    _need_calibrator(run)
    c = lim["calibrator"]
    out = []
    for ch in run.channels:
        bp = run.cal_bandpass(ch)
        if bp is None:
            continue
        v, fl, _, freq = read_caltable(bp)
        a = np.where(fl, np.nan, np.abs(v))
        med = np.nanmedian(a[:, :, 0], axis=0)
        h = c["interference_window_channels"] // 2
        step = np.zeros(len(med))
        for i in range(len(med)):
            nb = [med[j] for j in range(max(0, i - h), min(len(med), i + h + 1)) if j != i and np.isfinite(med[j])]
            if nb and np.isfinite(med[i]):
                step[i] = abs(med[i] / np.median(nb) - 1)
        i = int(np.argmax(step))
        out.append(Result.compare_max(float(step[i]), c["bandpass_step"]["warn"], c["bandpass_step"]["fail"],
                                      f"ch {ch}", "", "{:.3f}", f"largest at {freq[i] / 1e6:.3f} MHz"))
    return out


@check("C06", "Cross-hand phase smooth across fine channels", step="B3.5", kind="calibration")
def crossphase_smooth(run, lim):
    """What: the phase between the X and Y feeds solved on the calibrator, per
    fine channel; the largest change between neighbouring channels.

    Why: the cross-hand phase is set by the instrument and varies smoothly with
    frequency. A jump means a bad solution, which then turns Stokes I into Q,
    U or V on the Sun.

    Passes when: no step exceeds calibrator.crossphase_step_deg, and no
    channel's solutions are all flagged.

    Walkthrough: B3.5 (the phase between the X and Y feeds)."""
    _need_calibrator(run)
    if "Q" not in str(run.option("--pol", "I")).upper() and not run.flag("--do_polcal"):
        raise Skip("Stokes I run: no polarisation calibration")
    c = lim["calibrator"]["crossphase_step_deg"]
    out = []
    for ch in run.channels:
        kc = run.cal_crossphase(ch)
        if kc is None:
            out.append(Result(WARN, f"ch {ch}", None, "", "", "no cross-hand phase table"))
            continue
        try:
            v, fl, _, freq = read_caltable(kc, "CPARAM")
            ph = np.where(fl, np.nan, np.degrees(np.angle(v)))
        except RuntimeError:
            v, fl, _, freq = read_caltable(kc, "FPARAM")
            ph = np.where(fl, np.nan, v)
        p = np.nanmedian(ph[:, :, 0], axis=0)
        dead = int(np.sum(~np.isfinite(p)))
        d = np.abs((np.diff(p) + 180) % 360 - 180)
        worst = float(np.nanmax(d)) if np.isfinite(d).any() else float("nan")
        r = Result.compare_max(worst, c["warn"], c["fail"], f"ch {ch}", "deg", "{:.1f}",
                               f"phase {np.nanmin(p):.0f} to {np.nanmax(p):.0f} deg; {dead} channel(s) without a solution")
        if dead:
            r.status = FAIL if r.status != FAIL else r.status
        out.append(r)
    return out


@check("C07", "Calibrator imaged with its own solutions", step="B3.7", kind="calibration", fix="F9")
def calibrator_image(run, lim):
    """What: the calibrator imaged with the bandpass P-AIRCARS solved from it:
    where its brightest pixel lies, and the peak over the rms of the map.

    Why: if the bandpass is right, the calibrator appears where the catalogue
    puts it, and the map is clean. A wrong sky model moved Cen A by 256″ (and
    the Sun with it) on 1 December 2015. The image is centred on the
    catalogue position, not on the metafits delay centre, which can lie
    degrees away.

    Passes when: the brightest pixel lies within
    calibrator.peak_offset_extent x the source's extent_arcsec of its position,
    and peak/rms is at least calibrator.peak_to_rms.

    Needs: images in <out>/<date>/calibrators/selfcheck/*.fits (made by the
    calibrator self-check stage). Skipped when there are none.

    Walkthrough: B3.7 (check: an image of the calibrator)."""
    _need_calibrator(run)
    from astropy.coordinates import SkyCoord
    import astropy.units as u
    imgs = sorted((run.out_date_dir / "calibrators" / "selfcheck").glob("*.fits"))
    if not imgs:
        raise Skip("no calibrator self-check images")
    if not run.calibrator:
        raise Skip("calibrator not in calibrators.yaml (see C01)")
    c = lim["calibrator"]
    pos = SkyCoord(run.calibrator["position"], unit=(u.hourangle, u.deg))
    ext = float(run.calibrator["extent_arcsec"])
    out = []
    for p in imgs:
        m = read_map(p)
        d = np.nan_to_num(m.data)
        py, px = np.unravel_index(np.argmax(d), d.shape)
        ra, dec = m.wcs.pixel_to_world_values(px, py)
        off = SkyCoord(ra * u.deg, dec * u.deg).separation(pos).arcsec
        rms = float(np.sqrt(np.mean(d[d < 0.1 * d.max()] ** 2)))
        r1 = Result.compare_max(off / ext, c["peak_offset_extent"]["warn"], c["peak_offset_extent"]["fail"],
                                p.name, "x extent", "{:.2f}", f"peak {off:.0f}″ from {run.calibrator['key']}")
        r2 = Result.compare_min(d.max() / rms, c["peak_to_rms"]["warn"], c["peak_to_rms"]["fail"],
                                p.name, "peak/rms", "{:.0f}")
        out += [r1, r2]
    return out
