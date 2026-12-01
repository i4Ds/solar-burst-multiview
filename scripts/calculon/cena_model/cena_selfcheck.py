#!/usr/bin/env python3
"""Image Cen A (CAL_OBS) with its own bandpass applied, for the Sun scan SUN_OBS.

Checks that each pipeline's calibrator solutions make sense on the calibrator itself.

  SOLVER=casa      the phase-only bandpass in $Q/$SUN_OBS/cal_$VARIANT (raw, shift or model; |g| = 1),
                   applied to the full 16-channel pair MS.
  SOLVER=paircars  P-AIRCARS calibrator_1133236576_ch_<coarse>.bcal (amplitude and
                   phase, flux from its Cen A sky model). Each table covers 6 of the
                   16 channels; those channels are split out per coarse channel and
                   corrected separately, then imaged together.

Briggs 0, 40 arcsec cells, 1536 px, Hogbom niter 3000, phase centre NGC 5128,
CORRECTED_DATA.

    SOLVER=casa python cena_selfcheck.py 84-85
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import numpy as np
from casatasks import applycal, exportfits, split, tclean
from casatools import table as casa_table

SUN, CAL = os.environ["SUN_OBS"], os.environ["CAL_OBS"]
NGC5128 = "J2000 13h25m27.62s -43d01m08.80s"
LABEL = {"84-85": "108", "125-126": "162", "169-170": "217", "187-188": "240"}
Q = Path(f"/scratch/{os.environ['USER']}/mwa/quiet_noon")
PC = Path(f"/scratch/{os.environ['USER']}/paircars/out")


def freqs(path: str) -> np.ndarray:
    tb = casa_table()
    tb.open(path + "/SPECTRAL_WINDOW")
    f = tb.getcol("CHAN_FREQ")[:, 0]
    tb.close()
    return f


def fresh_copy(src: Path, dst: Path, chans: str | None = None) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    split(vis=str(src), outputvis=str(dst), datacolumn="data",
          spw="" if chans is None else f"0:{chans}")


def main() -> int:
    pair = sys.argv[1]
    solver = os.environ.get("SOLVER", "casa")
    variant = os.environ.get("VARIANT", "raw")
    out = Q / CAL / "selfcheck"
    out.mkdir(parents=True, exist_ok=True)
    src = Q / CAL / f"{CAL}_ch{pair}.ms"
    vis: list[str] = []
    if solver == "casa":
        ms = out / f"{CAL}_ch{pair}_casa_{variant}.ms"
        fresh_copy(src, ms)
        caltab = Q / SUN / f"cal_{variant}" / f"{CAL}-ch{pair}.cal.p"
        applycal(vis=str(ms), gaintable=[str(caltab)], applymode="calonly", calwt=False,
                 interp=["nearest,linear"], flagbackup=False)
        print(f"applied {caltab}", flush=True)
        vis.append(str(ms))
    else:
        fms = freqs(str(src))
        ctabs = sorted((PC / f"{SUN}_ch{pair}" / os.environ["DAY"] / "calibrators" / "caltables")
                       .glob(f"calibrator_{CAL}_ch_*.bcal"))
        if not ctabs:
            raise SystemExit(f"no P-AIRCARS bcal for {pair}")
        for ct in ctabs:
            fb = freqs(str(ct))
            idx = [int(np.argmin(np.abs(fms - f))) for f in fb]
            off = np.max(np.abs(fms[idx] - fb))
            if off > 1e3:
                raise SystemExit(f"{ct.name}: channel mismatch {off:.0f} Hz")
            coarse = ct.name.split("_ch_")[1].split(".")[0]
            ms = out / f"{CAL}_ch{coarse}_paircars.ms"
            fresh_copy(src, ms, f"{idx[0]}~{idx[-1]}")
            applycal(vis=str(ms), gaintable=[str(ct)], calwt=False,
                     interp=["nearest,nearest"], flagbackup=False)
            print(f"applied {ct} to channels {idx[0]}~{idx[-1]}", flush=True)
            vis.append(str(ms))
    prefix = out / (f"{LABEL[pair]}MHz_{solver}" + (f"_{variant}" if solver == "casa" else ""))
    for p in out.glob(prefix.name + ".*"):
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    tclean(vis=vis, imagename=str(prefix), datacolumn="corrected", imsize=[1536, 1536],
           cell="40arcsec", phasecenter=NGC5128, stokes="I", specmode="mfs",
           weighting="briggs", robust=0.0, deconvolver="hogbom", niter=3000, gain=0.1,
           threshold=0.0, pblimit=-1.0, savemodel="none", restoration=True,
           parallel=False, interactive=False)
    exportfits(imagename=str(prefix) + ".image", fitsimage=str(prefix) + ".fits", overwrite=True)
    print(f"CENA_SELFCHECK_OK {solver} {pair} {prefix}.fits", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
