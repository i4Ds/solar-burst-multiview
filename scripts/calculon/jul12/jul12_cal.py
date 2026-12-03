#!/usr/bin/env python3
"""Phase-only CASA bandpass on one calibrator against the P-AIRCARS sky model, applied to the 10 s Sun.

12 July 2014, Sun 1089174016 (04:20-04:24 UT). Two same-channel G0002 calibrators,
each solved and applied separately so the two maps can be compared:
  3C444  1089154616  11 July 22:56 UT  (-5.4 h)
  Vir A  1089193288  12 July 09:41 UT  (+5.4 h)

Same recipe as cena_model/cena_model_cal.py (1 and 4 December 2015): MODEL_DATA
from P-AIRCARS's import_hyperdrive_model (GGSM, MWA FEE beam), bandpass solint=inf
combine=scan minblperant=4 minsnr=3, |g| forced to 1, applycal calonly nearest,linear.
Differences: the Sun MS is the 10 s / 160 kHz catalogue conversion, and the reference
tile is the first of Tile011..Tile016 that is less than half flagged on the calibrator.

Output: $Q/<SUN>/cal_<TAG>/  (caltable <CAL>-ch<pair>.cal.p, Sun MS with CORRECTED_DATA).

    SUN_OBS=1089174016 CAL_OBS=1089193288 TAG=VirA python jul12_cal.py 84-85
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import numpy as np
from casatasks import applycal, bandpass
from casatools import table as casa_table

sys.path.insert(0, str(Path.home() / "mwa/sharma2020"))
sys.path.insert(0, str(Path.home() / "mwa/cena_model"))
from solve_cena_bandpass import copy_ms, force_unit_amp, inspect  # noqa: E402
from cena_model_cal import model_vs_data, phase_stats  # noqa: E402
from paircars.pipeline.import_model import import_hyperdrive_model  # noqa: E402

SUN = os.environ["SUN_OBS"]
CAL = os.environ["CAL_OBS"]
TAG = os.environ["TAG"]
Q = Path(f"/scratch/{os.environ['USER']}/mwa/quiet_noon")
REFANTS = ("Tile011", "Tile012", "Tile013", "Tile014", "Tile015", "Tile016")


def pick_refant(ms: Path) -> str:
    tb = casa_table()
    tb.open(str(ms / "ANTENNA"))
    names = list(tb.getcol("NAME"))
    tb.close()
    tb.open(str(ms))
    a1, a2 = tb.getcol("ANTENNA1"), tb.getcol("ANTENNA2")
    fl = tb.getcol("FLAG")          # (pol, chan, row)
    tb.close()
    rowflag = fl.mean(axis=(0, 1))
    for want in REFANTS:
        if want not in names:
            continue
        i = names.index(want)
        sel = ((a1 == i) | (a2 == i)) & (a1 != a2)
        f = float(rowflag[sel].mean()) if sel.any() else 1.0
        print(f"refant candidate {want}: flagged {f*100:.1f} %", flush=True)
        if f < 0.5:
            return want
    raise SystemExit(f"no usable reference tile among {REFANTS}")


def main() -> int:
    pair = sys.argv[1]
    out = Q / SUN / f"cal_{TAG}"
    out.mkdir(parents=True, exist_ok=True)
    cal_ms = out / f"{CAL}_ch{pair}_model.ms"
    if cal_ms.exists():
        shutil.rmtree(cal_ms)
    shutil.copytree(Q / CAL / f"{CAL}_ch{pair}.ms", cal_ms)
    rc = import_hyperdrive_model(str(cal_ms), str(Q / CAL / f"{CAL}.metafits"),
                                 ncpu=int(os.environ.get("SLURM_CPUS_PER_TASK", "4")), verbose=True)
    if rc != 0:
        raise SystemExit(f"hyperdrive model import failed for {cal_ms}")
    model_vs_data(cal_ms)

    dest = out / f"{SUN}_ch{pair}.ms"
    caltab = out / f"{CAL}-ch{pair}.cal.p"
    if caltab.exists():
        shutil.rmtree(caltab)
    copy_ms(Q / SUN / f"{SUN}_ch{pair}.ms", dest)
    ant = pick_refant(cal_ms)
    print(f"tag={TAG} refant={ant} cal={cal_ms} sun={dest}", flush=True)
    bandpass(vis=str(cal_ms), caltable=str(caltab), solint="inf", combine="scan", refant=ant,
             minblperant=4, minsnr=3.0, solnorm=False, bandtype="B")
    force_unit_amp(caltab)
    phase_stats(caltab)
    applycal(vis=str(dest), gaintable=[str(caltab)], applymode="calonly", calwt=False,
             interp=["nearest,linear"], flagbackup=False)
    inspect(str(dest))
    print(f"JUL12_CAL_OK {SUN} {TAG} {pair}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
