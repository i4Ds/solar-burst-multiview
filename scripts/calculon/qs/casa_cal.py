#!/usr/bin/env python3
"""CASA column, step C1/C3: phase-only bandpass on the calibrator, applied to the Sun.

One recipe for every observation (generalises dec1_cal.py, dec4_cal.py and
cena_model_cal.py). Parameters come from recipe.yaml (casa.bandpass, casa.applycal);
the reference tile from derive.json of the calibrator.

    python casa_cal.py <root> <sun_obsid> <cal_obsid> <pair>

Writes <root>/<sun>/casa/<pair>/{cal.p, <sun>_ch<pair>.ms (CORRECTED_DATA)} and
the bandpass metrics (flagged fraction, phase scatter) to metrics.json.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qs.common import merge_metrics, provenance, recipe  # noqa: E402


def force_unit_amp(caltab: Path) -> None:
    from casatools import table
    tb = table()
    tb.open(str(caltab), nomodify=False)
    g = tb.getcol("CPARAM")
    a = np.abs(g)
    tb.putcol("CPARAM", np.where(a > 0, g / np.where(a > 0, a, 1), g))
    tb.close()


def bandpass_metrics(caltab: Path) -> dict:
    from casatools import table
    tb = table()
    tb.open(str(caltab))
    g = tb.getcol("CPARAM")      # (pol, chan, ant)
    fl = tb.getcol("FLAG")
    tb.close()
    ph = np.degrees(np.angle(g))
    ph[fl] = np.nan
    return {
        "flagged": float(fl.mean()),
        "phase_sd_chan_deg": float(np.nanmedian(np.nanstd(ph, axis=1))),
        "phase_sd_tile_deg": float(np.nanstd(np.nanmean(ph, axis=1))),
    }


def import_model(cal_ms: Path, metafits: Path, ncpu: int) -> None:
    from paircars.pipeline.import_model import import_hyperdrive_model
    rc = import_hyperdrive_model(str(cal_ms), str(metafits), ncpu=ncpu, verbose=True)
    if rc != 0:
        raise SystemExit(f"hyperdrive model import failed for {cal_ms}")


def main(argv: list[str] | None = None) -> int:
    from casatasks import applycal, bandpass

    root, sun, cal, pair = (argv or sys.argv[1:])[:4]
    root = Path(root)
    r = recipe()["casa"]
    bp, ac = r["bandpass"], r["applycal"]
    cald = json.loads((root / cal / "derive.json").read_text())
    refant = cald["pairs"][pair]["refant"]
    out = root / sun / "casa" / pair
    out.mkdir(parents=True, exist_ok=True)

    cal_src = root / cal / "raw" / f"{cal}_ch{pair}.ms"
    cal_ms = out / f"{cal}_ch{pair}_bp.ms"
    if cal_ms.exists():
        shutil.rmtree(cal_ms)
    shutil.copytree(cal_src, cal_ms)
    if bp["model"] == "ggsm":
        import_model(cal_ms, root / cal / "raw" / f"{cal}.metafits",
                     int(os.environ.get("SLURM_CPUS_PER_TASK", "4")))
    elif bp["model"] != "point":
        raise SystemExit(f"unknown bandpass model {bp['model']}")

    caltab = out / "cal.p"
    if caltab.exists():
        shutil.rmtree(caltab)
    print(f"bandpass model={bp['model']} refant={refant} cal={cal_ms}", flush=True)
    bandpass(vis=str(cal_ms), caltable=str(caltab), solint=bp["solint"], combine=bp["combine"],
             refant=refant, minblperant=bp["minblperant"], minsnr=bp["minsnr"], solnorm=False,
             bandtype=bp["bandtype"])
    if bp["phase_only"]:
        force_unit_amp(caltab)
    m = bandpass_metrics(caltab)
    print(f"bandpass flagged {m['flagged']*100:.1f} %  phase sd chan {m['phase_sd_chan_deg']:.1f} deg", flush=True)

    sun_src = root / sun / "raw" / f"{sun}_ch{pair}.ms"
    dest = out / f"{sun}_ch{pair}.ms"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(sun_src, dest)
    applycal(vis=str(dest), gaintable=[str(caltab)], applymode=ac["applymode"], calwt=ac["calwt"],
             interp=[ac["interp"]], flagbackup=False)
    shutil.rmtree(cal_ms, ignore_errors=True)   # the solve is in cal.p; keep scratch small
    merge_metrics(root, sun, ["casa", pair], {"bandpass": m, "refant": refant, "calibrator": cal})
    provenance(root, sun, f"casa_cal@{pair}", {"calibrator": cal, "model": bp["model"]})
    print(f"CASA_CAL_OK {sun} {pair}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
