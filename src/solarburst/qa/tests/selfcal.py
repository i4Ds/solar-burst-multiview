"""B5-B7. Self-calibration on the Sun: intensity rounds, then polarisation rounds."""
from __future__ import annotations

import numpy as np

from solarburst.qa.core import FAIL, PASS, SKIP, Result, Skip, check
from solarburst.qa.measure import flux_within, read_map


def _polarised(run) -> bool:
    return "Q" in str(run.option("--pol", "I")).upper()


@check("S01", "Self-calibration finished", step="B5", kind="software")
def selfcal_finished(run, lim):
    """What: the marker files P-AIRCARS writes when the intensity (and, for full
    Stokes, the polarisation) self-calibration of a channel succeeded.

    Why: when self-calibration fails, P-AIRCARS goes on and images with the
    calibrator solutions only, and the run still ends "Successful". The map then
    looks plausible but is not self-calibrated.

    Passes when: every channel has its intensity marker, and its polarisation
    marker when the run asked for Stokes Q, U, V. A rerun that reused the
    self-calibration tables of an earlier attempt (P-AIRCARS logs "Self-
    calibration solutions exist") passes when those tables are in the products
    (27 Aug 2014, 79-99 MHz, imaged again after the calc_uvtaper patch).
    When the quiet disk was not detected, P-AIRCARS does not apply a
    polarisation solution (it would not be reliable): a channel with the
    "skipped" marker (patched P-AIRCARS) or, in older runs, the "disk not
    detected" warning in its log passes, with a note (18 Dec 2024: applying the
    solution anyway raised the flux of 88 MHz by a factor 5.5).

    Walkthrough: B5 (intensity self-calibration), B7 (polarisation)."""
    out = []
    reused = _selfcal_reused(run)
    for ch in run.channels:
        stem = f"selfcal_{run.sun_obsid}_ch_{ch}_t_"
        need = [".intselfcal_succeed_" + stem] + ([".polselfcal_succeed_intselfcal_" + stem] if _polarised(run) else [])
        missing = [n.strip("._").split("_")[0] for n in need if not run.work_glob(n + "*")]
        how = _pol_skipped(run, stem) if "polselfcal" in missing else None
        if how:
            missing.remove("polselfcal")
            if not missing:
                out.append(Result(PASS, f"ch {ch}", True, "all markers present", "",
                                  "polarisation self-calibration skipped: quiet disk not detected, "
                                  f"no polarisation solution applied ({how})"))
                continue
        exts = ["gcal"] + (["leakage"] if _polarised(run) else [])
        if missing and reused and all(run.selfcal_table(ch, e) for e in exts):
            out.append(Result(PASS, f"ch {ch}", True, "all markers present", "",
                              "this attempt reused the self-calibration tables of an earlier one (its markers "
                              "were deleted with its work folder): " + ", ".join(exts) + " present"))
            continue
        out.append(Result(FAIL if missing else PASS, f"ch {ch}", not missing, "all markers present", "",
                          ("missing: " + ", ".join(missing)) if missing else ""))
    return out


def _pol_skipped(run, stem) -> str | None:
    """How we know that P-AIRCARS skipped the polarisation self-calibration of
    this channel because the quiet disk was not detected, or None: its
    .polselfcal_skipped_ marker, or else (P-AIRCARS before the marker) the disk
    warning in the self-calibration log of the run. That branch of P-AIRCARS
    is taken for all channels of a run at once, so the log is enough."""
    if run.work_glob(".polselfcal_skipped_intselfcal_" + stem + "*"):
        return "P-AIRCARS marker"
    if _disk_warning_logs(run)[1]:
        return "P-AIRCARS log warning"
    return None


def _disk_warning_logs(run):
    """(all P-AIRCARS logs of the run, those with the disk warning)."""
    from pathlib import Path
    dirs = [run.base / "out" / run.tag / "logs"]
    try:
        dirs += [d / "logs" for d in run.work_targets]
    except Exception:  # noqa: BLE001  (work folder deleted)
        pass
    logs = [f for d in dirs if Path(d).is_dir() for f in Path(d).glob("*.log")]
    return logs, [f.name for f in logs if DISK_WARNING in f.read_text(errors="replace")]


def _selfcal_reused(run) -> bool:
    """True when the newest self-calibration log of the run says P-AIRCARS found
    existing solutions and did not self-calibrate again (a rerun that only images)."""
    logs = sorted((run.base / "out" / run.tag / "logs").glob("*subflow_selfcal_*.log"))
    try:
        logs += sorted(run.logs.glob("*subflow_selfcal_*.log"))
    except Exception:  # noqa: BLE001  (work folder deleted)
        pass
    if not logs:
        return False
    newest = max(logs, key=lambda p: p.stat().st_mtime)
    return "Self-calibration solutions exist" in newest.read_text(errors="replace")


def _step_fluxes(run, ch, lim):
    r = lim["quiet_sun"]["flux_radius_rsun"]
    steps = [(name, flux_within(read_map(p), lim, r)) for name, p in run.selfcal_step_images(ch)]
    final = run.images(ch)
    if final:
        steps.append(("final image", flux_within(read_map(final[0]), lim, r)))
    return steps


@check("S02", "Pair flux ratio through the self-calibration", step="B9", kind="calibration", fix="F11")
def pair_ratio_through_steps(run, lim):
    """What: the flux within quiet_sun.flux_radius_rsun of the Sun, for the two
    coarse channels of each pair, after every self-calibration round and in the
    final image; their ratio at each step.

    Why: the two channels are only 1.3 % apart, so the quiet Sun has almost the
    same flux in both, whatever the calibration does to the absolute scale.
    A step that changes one channel and not the other shows where the
    calibration goes wrong. On 4 December 2015 the ratio was 0.99-1.02 through
    every step with the fixed P-AIRCARS, and jumped from 0.99 to 1.26 in the
    first polarisation round as released.

    Passes when: the ratio never moves more than steps.ratio_change (fraction)
    from its value at the first step.

    Walkthrough: B9 (the flux ratio through the pipeline)."""
    if not run.pairs:
        raise Skip("no pair of neighbouring coarse channels in this run")
    c = lim["steps"]["ratio_change"]
    out = []
    for a, b in run.pairs:
        sa = _step_fluxes(run, a, lim)
        fa, fb = dict(sa), dict(_step_fluxes(run, b, lim))
        names = [n for n, _ in sa if n in fb]
        if len(names) < 2:
            continue
        ratios = [fb[n] / fa[n] for n in names]
        change = [abs(r / ratios[0] - 1) for r in ratios]
        i = int(np.argmax(change))
        res = Result.compare_max(change[i], c["warn"], c["fail"], f"pair {a}-{b}", "", "{:.3f}",
                                 f"ratio {ratios[0]:.3f} at {names[0]}, {ratios[i]:.3f} at {names[i]}",
                                 {"steps": dict(zip(names, [round(x, 4) for x in ratios]))})
        out.append(res)
    if not out and not any(run.selfcal_step_images(ch) for ch in run.channels):
        raise Skip("the run kept no self-calibration round images (older P-AIRCARS)")
    return out


@check("S03", "Flux change in the polarisation self-calibration", step="B7.2", kind="calibration", fix="F11")
def pol_flux_change(run, lim):
    """What: the flux of each channel in the last polarisation round against the
    first, as a fraction.

    Why: the polarisation self-calibration corrects leakage between the Stokes
    parameters; it should hardly change Stokes I. As released, P-AIRCARS raised
    the flux of one channel by 56 % in this step, through the rescaling of its
    solutions.

    Passes when: the change is at most steps.pol_flux_change.

    Walkthrough: B7.2 (why the rescaling makes the image brighter)."""
    if not _polarised(run):
        raise Skip("Stokes I run: no polarisation self-calibration")
    c = lim["steps"]["pol_flux_change"]
    r = lim["quiet_sun"]["flux_radius_rsun"]
    out = []
    for ch in run.channels:
        pol = [(n, p) for n, p in run.selfcal_step_images(ch) if n.startswith("polarisation")]
        if len(pol) < 2:
            continue
        f0 = flux_within(read_map(pol[0][1]), lim, r)
        f1 = flux_within(read_map(pol[-1][1]), lim, r)
        out.append(Result.compare_max(abs(f1 / f0 - 1), c["warn"], c["fail"], f"ch {ch}", "", "{:.3f}",
                                      f"{f0 / 1e3:.2f} → {f1 / 1e3:.2f} kJy ({pol[0][0]} to {pol[-1][0]})"))
    return out


@check("S04", "Solved leakage small and converged", step="B7.4", kind="calibration")
def solved_leakage(run, lim):
    """What: the leakage of Stokes I into Q, U and V that P-AIRCARS measured in
    its last polarisation round (the .leakage table of the products).

    Why: after polarisation self-calibration the remaining leakage should be
    close to zero. A large value means the step did not converge, and the Q, U,
    V maps are not reliable.

    Passes when: the largest of |Q|, |U|, |V| leakage in the last round is at
    most polarisation.solved_leakage_fraction. Skipped for a channel whose
    polarisation self-calibration P-AIRCARS skipped (quiet disk not detected;
    see S01): there is no solution to judge.

    Walkthrough: B7.1, B7.4 (rounds of polarisation self-calibration)."""
    if not _polarised(run):
        raise Skip("Stokes I run: no polarisation self-calibration")
    c = lim["polarisation"]["solved_leakage_fraction"]
    out = []
    for ch in run.channels:
        p = run.selfcal_table(ch, "leakage")
        if p is None:
            how = _pol_skipped(run, f"selfcal_{run.sun_obsid}_ch_{ch}_t_")
            if how:
                out.append(Result(SKIP, f"ch {ch}", None, "", "",
                                  f"polarisation self-calibration skipped: quiet disk not detected ({how})"))
                continue
            out.append(Result(FAIL, f"ch {ch}", None, "", "", "no leakage table"))
            continue
        arr = np.load(p, allow_pickle=True)
        rounds = arr[1] if len(arr) > 1 and isinstance(arr[1], dict) else {}
        if not rounds:
            out.append(Result(FAIL, f"ch {ch}", None, "", "", "leakage table has no rounds"))
            continue
        first, last = rounds[min(rounds)], rounds[max(rounds)]
        worst = float(max(abs(x) for x in last[:3]))
        out.append(Result.compare_max(worst, c["warn"], c["fail"], f"ch {ch}", "", "{:.4f}",
                                      f"round {max(rounds)}: Q {last[0]:+.4f} U {last[1]:+.4f} V {last[2]:+.4f}"
                                      f" (round {min(rounds)}: {max(abs(x) for x in first[:3]):.4f})"))
    return out


DISK_WARNING = "Quiet sun disk is not detected"


@check("S05", "Quiet disk seen by the self-calibration", step="B5", kind="calibration")
def disk_seen(run, lim):
    """What: whether P-AIRCARS logged "Quiet sun disk is not detected in any of
    the measurement set. Phase alignment and polarisation calibration may not be
    reliable." during the self-calibration of the run.

    Why: P-AIRCARS aligns the phases and solves the polarisation on the quiet
    disk. When a noise storm is hundreds of times brighter than the disk, the
    disk is lost in the noise; P-AIRCARS then skips the polarisation
    self-calibration and the run still ends "Successful" (26 Nov 2024, every
    channel). The warning was in the log only; it is now on the page.

    Passes when: the warning is not in the logs. Otherwise a warning: the band is
    not marked poor for it alone (the Sun, not a fault, can hide the disk), but
    polarisation and absolute position of that band are to be read with care.

    Walkthrough: B5 (intensity self-calibration), B7 (polarisation)."""
    from solarburst.qa.core import WARN
    logs, hit = _disk_warning_logs(run)
    if not logs:
        raise Skip("no P-AIRCARS logs")
    if hit:
        return [Result(WARN, "run", False, "quiet disk detected", "",
                       "P-AIRCARS: quiet-Sun disk not detected; phase alignment and polarisation calibration "
                       "may not be reliable", {"logs": hit[:3]})]
    return [Result(PASS, "run", True, "quiet disk detected", "", "", {"logs_read": len(logs)})]
