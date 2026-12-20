#!/usr/bin/env python3
"""Weak-burst routes B and C: measurement sets on scratch (plan:
docs/weak-bursts-paircars-plan.md).

Never writes into Rohit's tree. Steps, each skipped when its product exists:

  base   split Rohit's CORRECTED_DATA (his Cen A bandpass applied) -> base.ms DATA
         at native 0.5 s / 40 kHz
  sun    copy base.ms from --from DIR and move its phase centre to the Sun with
         P-AIRCARS's own move_to_sun (chgcentre). P-AIRCARS self-cal starts from a
         Gaussian Sun at the phase centre; Rohit's phase centre is ~2000″ off the Sun.
  B      copy base.ms -> B.ms; CORRECTED_DATA = DATA - 15 s running median
  F      copy base.ms -> F.ms; CORRECTED_DATA = DATA - mean of one fixed second,
         03:24:37-03:24:38 UT (his 03:24:36 is flagged in new_ms): Rohit's subtraction for Sharma's residual maps
         (CASA subvs, mode linear, subtime1, 20151203_sub_old/239MHz/subvs.last)
  Cself  average base.ms to 2 s / 160 kHz -> C_selfcal.ms for P-AIRCARS self-cal
  Capply copy base.ms -> C.ms; CASA applycal of the P-AIRCARS self-cal tables
         (linear in time, calonly, as do_apply_selfcal.py) -> CORRECTED_DATA;
         then RESIDUAL_DATA = CORRECTED_DATA - 15 s running median

    python prep.py base|sun|B|Cself|Capply --work DIR [--ms ROHIT_MS] [--caldir DIR] [--from DIR --ncpu N]
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

ROHIT_MS = "/mnt/nas05/data02/rohit/20151203_MWA/new_ms/239MHz/1133148288_187-188.ms"


def log(*a):
    print(*a, flush=True)


def copy_ms(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def step_base(work: Path, ms: str) -> Path:
    from casatasks import split

    out = work / "base.ms"
    if (out / "table.dat").exists():
        log(f"base exists: {out}")
        return out
    log(f"split {ms} corrected -> {out}")
    split(vis=ms, outputvis=str(out), datacolumn="corrected", keepflags=True)
    return out


def step_sun(work: Path, src: Path, ncpu: int) -> Path:
    from paircars.utils.sunpos_utils import move_to_sun

    out = work / "base.ms"
    if (out / ".solarcenter_move_succeed").exists():
        log(f"sun-centred base exists: {out}")
        return out
    copy_ms(src / "base.ms", out)
    msg = move_to_sun(str(out), ncpu=ncpu)
    if msg != 0 or not (out / ".solarcenter_move_succeed").exists():
        sys.exit(f"move_to_sun failed: {msg}")
    log(f"sun done: {out}")
    return out


def step_B(work: Path) -> Path:
    from solarburst.residual import residual_ms

    out = work / "B.ms"
    if (out / ".residual_done").exists():
        log(f"B exists: {out}")
        return out
    copy_ms(work / "base.ms", out)
    # CASA tclean images CORRECTED_DATA, so the residual goes there.
    info = residual_ms(str(out), in_column="DATA", out_column="CORRECTED_DATA", window_s=15.0, clip_sigma=5.0)
    (out / ".residual_done").write_text(json.dumps(info) + "\n")
    log(f"B done {info}")
    return out


# Rohit used 03:24:36-03:24:37 on his 2020 merged set; in new_ms (our base.ms)
# that second is the flagged start of the scan (first valid sample 03:24:37.25),
# so the first valid second stands in for it.
REF_SECOND = ("2015-12-03T03:24:37", "2015-12-03T03:24:38")


def step_F(work: Path) -> Path:
    from astropy.time import Time
    from casacore.tables import table

    out = work / "F.ms"
    if (out / ".fixedref_done").exists():
        log(f"F exists: {out}")
        return out
    copy_ms(work / "base.ms", out)
    t0, t1 = (Time(s, scale="utc").mjd * 86400.0 for s in REF_SECOND)
    tb = table(str(out), readonly=False, ack=False)
    time = tb.getcol("TIME")
    a1, a2 = tb.getcol("ANTENNA1"), tb.getcol("ANTENNA2")
    bl = a1.astype(np.int64) * 1000 + a2
    ref_rows = np.where((time >= t0) & (time < t1))[0]
    if ref_rows.size == 0:
        sys.exit("no rows in the reference second")
    d = tb.getcol("DATA")
    f = tb.getcol("FLAG")
    ub = np.unique(bl)
    bidx = np.searchsorted(ub, bl)
    ref = np.full((len(ub),) + d.shape[1:], np.nan, np.complex64)
    for j in np.unique(bidx[ref_rows]):
        r = ref_rows[bidx[ref_rows] == j]
        with np.errstate(invalid="ignore"):
            ref[j] = np.nanmean(np.where(f[r], np.nan, d[r]), axis=0)
    if np.mean(~np.isfinite(ref[np.unique(bidx[ref_rows])])) > 0.9:
        sys.exit("reference second is (almost) fully flagged")
    m = ref[bidx]
    bad = ~np.isfinite(m)
    res = d - np.where(bad, 0, m)
    f |= bad
    if "CORRECTED_DATA" not in tb.colnames():
        from casacore.tables import makearrcoldesc, maketabdesc

        desc = tb.getcoldesc("DATA")
        desc["name"] = "CORRECTED_DATA"
        tb.addcols(maketabdesc(makearrcoldesc("CORRECTED_DATA", 0j, valuetype="complex",
                                              ndim=2, shape=list(d.shape[1:]))))
    tb.putcol("CORRECTED_DATA", res)
    tb.putcol("FLAG", f)
    tb.close()
    info = {"ref": REF_SECOND, "ref_rows": int(ref_rows.size), "flag_fraction": float(f.mean())}
    (out / ".fixedref_done").write_text(json.dumps(info) + "\n")
    log(f"F done {info}")
    return out


def step_Cself(work: Path) -> Path:
    from casatasks import mstransform

    out = work / "C_selfcal" / "1133148288_ch_187-188_selfcal.ms"
    if (out / "table.dat").exists():
        log(f"Cself exists: {out}")
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    mstransform(
        vis=str(work / "base.ms"), outputvis=str(out), datacolumn="data",
        timeaverage=True, timebin="2s", chanaverage=True, chanbin=4, keepflags=True,
    )
    # Rohit's bandpass is applied: tell P-AIRCARS, as run-mwa-apply-basiccal would.
    (out / ".applied_sol").write_text("Rohit Cen A bandpass (1133139776-%b187-188.cal.p), applied by Rohit\n")
    return out


def step_Capply(work: Path, caldir: Path) -> Path:
    import subprocess

    from casatasks import applycal

    out = work / "C.ms"
    if (out / ".residual_done").exists():
        log(f"C exists: {out}")
        return out
    tables = sorted(glob.glob(str(caldir / "*.gcal"))) + sorted(glob.glob(str(caldir / "*.bcal")))
    if not tables:
        sys.exit(f"no self-cal tables in {caldir}")
    if glob.glob(str(caldir / "*.dcal")):
        log("note: .dcal (polarisation) tables present and NOT applied")
    copy_ms(work / "base.ms", out)
    log(f"applycal {tables}")
    applycal(vis=str(out), gaintable=tables, interp=["linear,linear"] * len(tables),
             applymode="calonly", calwt=[False] * len(tables), flagbackup=False)
    # python-casacore must not load into a process that holds casatools: two
    # casacore copies crashed the 11 Dec run (free(): invalid pointer).
    r = subprocess.run(
        [sys.executable, "-m", "solarburst.residual", str(out), "--in-column", "CORRECTED_DATA",
         "--out-column", "RESIDUAL_DATA", "--window", "15", "--clip", "5"],
        capture_output=True, text=True,
    )
    log(r.stdout)
    log(r.stderr)
    if r.returncode != 0:
        sys.exit(f"residual step failed rc={r.returncode}")
    info = {"tables": tables, "residual_log": r.stderr.strip().splitlines()[-1:]}
    (out / ".residual_done").write_text(json.dumps(info) + "\n")
    log(f"C done {info}")
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("step", choices=("base", "sun", "B", "F", "Cself", "Capply"))
    p.add_argument("--work", required=True)
    p.add_argument("--ms", default=ROHIT_MS)
    p.add_argument("--caldir", default="")
    p.add_argument("--from", dest="src", default="", help="work dir holding base.ms (step sun)")
    p.add_argument("--ncpu", type=int, default=1)
    a = p.parse_args()
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    os.chdir(work)
    if a.step == "base":
        step_base(work, a.ms)
    elif a.step == "sun":
        step_sun(work, Path(a.src), a.ncpu)
    elif a.step == "B":
        step_B(work)
    elif a.step == "F":
        step_F(work)
    elif a.step == "Cself":
        step_Cself(work)
    else:
        step_Capply(work, Path(a.caldir or work / "C_selfcal" / "caltables"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
