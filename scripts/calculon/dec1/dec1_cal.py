#!/usr/bin/env python3
"""1 December 2015: phase-only Cen A bandpass on 1132966928, applied to the 0.5 s Sun 1132976944.

Variant "raw":   the 4/8 December recipe (solve_cena_bandpass.py): no model, Cen A at the
                 metafits delay centre, 2.7 deg from NGC 5128.
Variant "shift": the Cen A MS is first phase-shifted to NGC 5128, so the implicit 1 Jy
                 point-source model sits on the source.

    VARIANT=raw python dec1_cal.py 84-85
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import numpy as np
from casatasks import applycal, bandpass, phaseshift
from casatools import table as casa_table

sys.path.insert(0, str(Path.home() / "mwa/sharma2020"))
from solve_cena_bandpass import copy_ms, force_unit_amp, inspect, refant  # noqa: E402

SUN, CAL = "1132976944", "1132966928"
NGC5128 = "J2000 13h25m27.6s -43d01m09s"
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


def main() -> int:
    pair = sys.argv[1]
    variant = os.environ.get("VARIANT", "raw")
    out = Q / SUN / f"cal_{variant}"
    out.mkdir(parents=True, exist_ok=True)
    sun_src = Q / SUN / f"{SUN}_ch{pair}.ms"
    cal_src = Q / CAL / f"{CAL}_ch{pair}.ms"
    dest = out / f"{SUN}_ch{pair}_0p5s.ms"
    caltab = out / f"{CAL}-ch{pair}.cal.p"
    if caltab.exists():
        shutil.rmtree(caltab)
    cal_ms = cal_src
    if variant == "shift":
        cal_ms = out / f"{CAL}_ch{pair}_ngc5128.ms"
        if cal_ms.exists():
            shutil.rmtree(cal_ms)
        phaseshift(vis=str(cal_src), outputvis=str(cal_ms), phasecenter=NGC5128, datacolumn="data")
        print(f"phaseshift {cal_src} -> {cal_ms} at {NGC5128}", flush=True)
    copy_ms(sun_src, dest)
    ant = refant(str(cal_ms))
    print(f"variant={variant} refant={ant} cal={cal_ms} sun={dest}", flush=True)
    bandpass(vis=str(cal_ms), caltable=str(caltab), solint="inf", combine="scan", refant=ant,
             minblperant=4, minsnr=3.0, solnorm=False, bandtype="B")
    force_unit_amp(caltab)
    phase_stats(caltab)
    applycal(vis=str(dest), gaintable=[str(caltab)], applymode="calonly", calwt=False,
             interp=["nearest,linear"], flagbackup=False)
    inspect(str(dest))
    print(f"DEC1_CAL_OK {variant} {pair}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
