"""B2. The input data and their flags."""
from __future__ import annotations

import re

import numpy as np

from solarburst.qa.core import FAIL, PASS, WARN, Result, Skip, check
from solarburst.qa.measure import metafits_flagged_tiles
from solarburst.qa.run import ms_times, requested_times


def _history(ms) -> str:
    from casacore.tables import table
    with table(str(ms) + "/HISTORY", ack=False) as t:
        cells = []
        for r in range(t.nrows()):
            for c in ("APPLICATION", "CLI_COMMAND", "APP_PARAMS", "MESSAGE"):
                if c in t.colnames():
                    cells.append(str(t.getcell(c, r)))
    return " ".join(cells)


@check("D01", "Conversion made without AOFlagger", step="B2.2", kind="calibration", fix="F14")
def no_aoflagger(run, lim):
    """What: the HISTORY of every input measurement set (Sun and calibrator)
    shows that Birli ran with --no-rfi.

    Why: AOFlagger flags the bright, variable Sun as interference. Data
    converted with it lose real signal, and the quiet-Sun maps are then made from
    what the flagger left.

    Passes when: --no-rfi (or no_rfi=true) is in the HISTORY of each MS. If
    the HISTORY names AOFlagger, the test fails.

    Walkthrough: B2.2 (the data files), A8 (interference)."""
    out = []
    for role, mss in (("Sun", run.sun_input_ms), ("calibrator", run.cal_input_ms)):
        for ms in mss:
            h = _history(ms)
            ok = bool(re.search(r"--no-rfi|no_rfi\s*=\s*true", h, re.I))
            out.append(Result(PASS if ok else FAIL, f"{role} {ms.name}", ok, "--no-rfi", "",
                              "" if ok else ("HISTORY names AOFlagger" if "aoflag" in h.lower()
                                             else "no --no-rfi in the HISTORY")))
    return out


@check("D02", "Time and channel resolution of the conversion", step="B2.2", kind="calibration")
def resolution(run, lim):
    """What: the integration time and fine-channel width of each input MS.

    Why: the recipe fixes one resolution for the Sun (and accepts a list for
    calibrators). A different conversion would change the time range, the
    smearing and the flags, so results would not be comparable between days.

    Passes when: the Sun data have data.integration_s and data.channel_kHz, and the
    calibrator data one of data.calibrator_resolutions (1 % tolerance); for Phase III
    (MWAX) observations the values under data.mwax. An
    observation listed in configs/quiet/controller.yaml resolution_exceptions
    with that resolution (André's decision, per observation) gives a warning,
    not a pass.

    Walkthrough: B2.4 (averaging and the ends of the observation)."""
    from casacore.tables import table
    from solarburst.qa.run import load_resolution_exceptions
    d = lim["data"]
    if run.sun_obsid and int(run.sun_obsid) >= 1_300_000_000 and "mwax" in d:   # Phase III (MWAX)
        d = d["mwax"]
    exceptions = load_resolution_exceptions()
    out = []
    for role, mss, ok_list, oid in (
            ("Sun", run.sun_input_ms, [(d["integration_s"], d["channel_kHz"])], run.sun_obsid),
            ("calibrator", run.cal_input_ms, [tuple(x) for x in d["calibrator_resolutions"]], run.cal_obsid)):
        for ms in mss:
            t = ms_times(ms)
            dt = float(np.median(np.diff(t))) if len(t) > 1 else float("nan")
            with table(str(ms) + "/SPECTRAL_WINDOW", ack=False) as s:
                dk = float(s.getcol("CHAN_WIDTH")[0][0]) / 1e3
            def match(lst):
                return any(abs(dt - a) <= 0.01 * a and abs(dk - b) <= 0.01 * b for a, b in lst)
            ok = match(ok_list)
            exc = exceptions.get(str(oid), [])
            if not ok and match(exc):
                out.append(Result(WARN, f"{role} {ms.name}", f"{dt:g} s / {dk:g} kHz",
                                  " or ".join(f"{a:g} s / {b:g} kHz" for a, b in ok_list),
                                  message="accepted as an exception (controller.yaml resolution_exceptions)"))
                continue
            out.append(Result(PASS if ok else FAIL, f"{role} {ms.name}", f"{dt:g} s / {dk:g} kHz",
                              " or ".join(f"{a:g} s / {b:g} kHz" for a, b in ok_list)))
    return out


@check("D03", "Requested time range inside the data", step="B2.4", kind="software", fix="F1")
def timerange_inside(run, lim):
    """What: the --timerange given to P-AIRCARS against the first and last time
    stamps of the Sun data, after P-AIRCARS drops data.quack_s at each end.

    Why: a range that reaches past the ends makes the imaging stop with "Please
    provide valid time range", after the whole calibration has run.

    Passes when: the requested start and end both lie inside the usable data.

    Walkthrough: B2.4 (the ends of the observation)."""
    from astropy.time import Time
    req = requested_times(run)
    if req is None:
        raise Skip("no --timerange given (the whole scan is used)")
    if not run.sun_input_ms:
        raise Skip("no Sun input MS found")
    t = ms_times(run.sun_input_ms[0])
    q = lim["data"]["quack_s"]
    first = Time((t[0] + q) / 86400, format="mjd")
    last = Time((t[-1] - q) / 86400, format="mjd")
    ok = req[0] >= first - 1e-6 / 86400 and req[1] <= last + 1e-6 / 86400
    return Result(PASS if ok else FAIL, "Sun", f"{req[0].isot[11:19]}–{req[1].isot[11:19]}",
                  f"inside {first.isot[11:21]}–{last.isot[11:21]}")


@check("D04", "Tiles flagged in the metafits stay flagged", step="B2.5", kind="software")
def broken_tiles_flagged(run, lim):
    """What: in the calibrated Sun data the pipeline images, the share of
    flagged data of every tile the metafits marks as flagged.

    Why: a broken tile left in the data adds noise and errors to every map.
    P-AIRCARS (flag_badants in paircars/utils/flagging.py, at ddd88cb and
    f49ba16) flags a broken tile only in the rows where it is the first
    antenna of the baseline (ANTENNA1), not where it is the second. A tile
    with index i out of n is then flagged in about (n - i) / n of its data.
    Found by this test on 4 December 2015: 10 broken tiles, flagged 14-87 %.

    Passes when: every tile flagged in the metafits has at least
    calibrator.channel_flagged_fraction of its data flagged.

    Walkthrough: B2.5 (all flags are removed at the start), B3.2, B8.3."""
    from casacore.tables import table
    mss = sorted((run.target_out / "calibrated_ms").glob("*.ms"))
    if not mss:
        raise Skip("no calibrated MS kept (run without --keep_calibrated_ms)")
    if not run.sun_metafits.exists():
        raise Skip(f"metafits {run.sun_metafits} deleted at the clean-up")
    bad = metafits_flagged_tiles(run.sun_metafits)
    if not bad:
        raise Skip("the metafits flags no tile")
    thr = lim["calibrator"]["channel_flagged_fraction"]
    out = []
    for ms in mss:
        with table(str(ms) + "/ANTENNA", ack=False) as a:
            names = list(a.getcol("NAME"))
        with table(str(ms), ack=False) as t:
            n = min(t.nrows(), 2_000_000)          # enough rows for every baseline
            a1, a2 = t.getcol("ANTENNA1", 0, n), t.getcol("ANTENNA2", 0, n)
            fl = t.getcol("FLAG", 0, n).all(axis=(1, 2))
        frac = {}
        for n in bad:
            if n not in names:
                continue
            i = names.index(n)
            rows = (a1 == i) | (a2 == i)
            frac[n] = float(fl[rows].mean()) if rows.any() else float("nan")
        worst = min(frac.values()) if frac else float("nan")
        out.append(Result(PASS if worst >= thr else FAIL, ms.name, round(worst, 3), f"≥ {thr}", "",
                          "" if worst >= thr else
                          "not flagged: " + ", ".join(f"{k} {v:.0%}" for k, v in frac.items() if v < thr),
                          {"flagged_fraction": frac}))
    return out
