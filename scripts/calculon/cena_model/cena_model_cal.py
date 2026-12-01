#!/usr/bin/env python3
"""Phase-only CASA bandpass on Cen A against the P-AIRCARS sky model, applied to the 0.5 s Sun.

Same recipe as dec1/dec1_cal.py and dec4/dec4_cal.py (VARIANT=raw), except the
calibrator MS first gets MODEL_DATA from P-AIRCARS's own import_hyperdrive_model
(hyperdrive vis-simulate, GGSM source list, MWA FEE beam, metafits phase centre).
Without a model CASA solves against a 1 Jy point source at the phase centre; on
1 and 4 December that moves Cen A by ~256" and, likely, the Sun with it.

Output: $Q/<SUN>/cal_model/  (caltable <CAL>-ch<pair>.cal.p, Sun MS with CORRECTED_DATA).

    SUN_OBS=1133236216 CAL_OBS=1133236576 python cena_model_cal.py 84-85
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
from solve_cena_bandpass import copy_ms, force_unit_amp, inspect, refant  # noqa: E402
from paircars.pipeline.import_model import import_hyperdrive_model  # noqa: E402

SUN = os.environ["SUN_OBS"]
CAL = os.environ["CAL_OBS"]
Q = Path(f"/scratch/{os.environ['USER']}/mwa/quiet_noon")


def phase_stats(caltab: Path) -> None:
    tb = casa_table()
    tb.open(str(caltab))
    g = tb.getcol("CPARAM")  # (pol, chan, ant)
    fl = tb.getcol("FLAG")
    tb.close()
    ph = np.degrees(np.angle(g))
    ph[fl] = np.nan
    chan_sd = np.nanmedian(np.nanstd(ph, axis=1))
    print(f"solutions flagged {fl.mean()*100:.1f} %  median across-channel phase sd {chan_sd:.1f} deg  "
          f"across-tile phase sd {np.nanstd(np.nanmean(ph, axis=1)):.1f} deg", flush=True)


def model_vs_data(ms: Path) -> None:
    """Amplitude correlation of MODEL_DATA with DATA on cross-correlations (sanity check)."""
    tb = casa_table()
    tb.open(str(ms))
    a1, a2 = tb.getcol("ANTENNA1"), tb.getcol("ANTENNA2")
    cross = np.where(a1 != a2)[0]
    rows = cross[:: max(1, len(cross) // 20000)]
    d = np.array([tb.getcell("DATA", int(r)) for r in rows])
    m = np.array([tb.getcell("MODEL_DATA", int(r)) for r in rows])
    tb.close()
    di = np.abs(d[..., 0] + d[..., -1]).ravel()
    mi = np.abs(m[..., 0] + m[..., -1]).ravel()
    ok = np.isfinite(di) & np.isfinite(mi) & (di > 0) & (mi > 0)
    r = np.corrcoef(di[ok], mi[ok])[0, 1]
    print(f"MODEL vs DATA |XX+YY| correlation r={r:.2f}  median model {np.median(mi[ok]):.1f}  "
          f"median data {np.median(di[ok]):.1f}", flush=True)


def main() -> int:
    pair = sys.argv[1]
    out = Q / SUN / "cal_model"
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

    dest = out / f"{SUN}_ch{pair}_0p5s.ms"
    caltab = out / f"{CAL}-ch{pair}.cal.p"
    if caltab.exists():
        shutil.rmtree(caltab)
    copy_ms(Q / SUN / f"{SUN}_ch{pair}.ms", dest)
    ant = refant(str(cal_ms))
    print(f"variant=model refant={ant} cal={cal_ms} sun={dest}", flush=True)
    bandpass(vis=str(cal_ms), caltable=str(caltab), solint="inf", combine="scan", refant=ant,
             minblperant=4, minsnr=3.0, solnorm=False, bandtype="B")
    force_unit_amp(caltab)
    phase_stats(caltab)
    applycal(vis=str(dest), gaintable=[str(caltab)], applymode="calonly", calwt=False,
             interp=["nearest,linear"], flagbackup=False)
    inspect(str(dest))
    print(f"CENA_MODEL_CAL_OK {SUN} {pair}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
