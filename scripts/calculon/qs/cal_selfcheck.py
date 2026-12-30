#!/usr/bin/env python3
"""Calibrator imaged with its own P-AIRCARS solutions (test C07).

    python cal_selfcheck.py <root> <sun_obsid> <cal_obsid> <cal_name> <pair> paircars <paircars_caltables_dir>

paircars:  P-AIRCARS calibrator_<cal>_ch_<c>.bcal (amplitude and phase). Each table
           covers some channels of the pair MS; those are split out per coarse
           channel, corrected separately, then imaged together.

Image: recipe selfcheck (Briggs 0, 40" cells, 1536 px, Hogbom niter 3000),
centred on the calibrator position from recipe.calibrators. Output
<root>/<sun>/selfcheck/<pair>_<solver>.fits; peak, rms and the peak offset from
the catalogue position go to metrics.json.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qs.common import merge_metrics, recipe  # noqa: E402


def freqs(path: str, width: bool = False):
    from casatools import table
    tb = table()
    tb.open(path + "/SPECTRAL_WINDOW")
    f = tb.getcol("CHAN_FREQ")[:, 0]
    w = np.abs(tb.getcol("CHAN_WIDTH")[:, 0])
    tb.close()
    return (f, w) if width else f


def fresh_copy(src: Path, dst: Path, chans: str | None = None) -> None:
    from casatasks import split
    if dst.exists():
        shutil.rmtree(dst)
    split(vis=str(src), outputvis=str(dst), datacolumn="data", spw="" if chans is None else f"0:{chans}")


def image_stats(fits_path: Path, centre: str) -> dict:
    from astropy import units as u
    from astropy.coordinates import SkyCoord
    from astropy.io import fits
    from astropy.wcs import WCS

    with fits.open(fits_path) as h:
        d = np.squeeze(h[0].data).astype(float)
        w = WCS(h[0].header).celestial
    iy, ix = np.unravel_index(np.nanargmax(d), d.shape)
    peak = float(d[iy, ix])
    edge = np.concatenate([d[:100].ravel(), d[-100:].ravel()])
    rms = float(1.4826 * np.nanmedian(np.abs(edge - np.nanmedian(edge))))
    pk = w.pixel_to_world(ix, iy)
    c = SkyCoord(centre.replace("J2000 ", ""), unit=(u.hourangle, u.deg))
    return {"peak": peak, "rms": rms, "peak_over_rms": peak / rms if rms > 0 else None,
            "peak_offset_arcsec": float(pk.separation(c).arcsec)}


def main(argv: list[str] | None = None) -> int:
    from casatasks import applycal, exportfits, tclean

    a = argv or sys.argv[1:]
    root, sun, cal, cal_name, pair, solver = Path(a[0]), *a[1:6]
    r = recipe()
    sc = r["selfcheck"]
    centre = r["calibrators"][cal_name]
    out = root / sun / "selfcheck"
    out.mkdir(parents=True, exist_ok=True)
    src = root / cal / "raw" / f"{cal}_ch{pair}.ms"
    if not src.exists():
        # the calibrator's raw MSs go once no unfinished day uses it (cal_cleanup); a day
        # opened again later (pc_xp, 22 Dec 2026) then uses the copy P-AIRCARS calibrated on
        import os
        from qs.common import tag_prefix, user
        base = Path(os.environ.get("QS_PAIRCARS_BASE", f"/scratch/{user()}/paircars"))
        alt = base / "data" / f"{tag_prefix()}_{cal}_ch{pair}" / src.name
        if alt.exists():
            print(f"calibrator MS: {alt} (raw copy removed)")
            src = alt
    vis: list[str] = []
    if solver == "paircars":
        ctdir = Path(a[6])
        fms = freqs(str(src))
        ctabs = sorted(ctdir.glob(f"calibrator_{cal}_ch_*.bcal"))
        if not ctabs:
            raise SystemExit(f"no P-AIRCARS bcal in {ctdir}")
        for ct in ctabs:
            fb, wb = freqs(str(ct), width=True)
            # P-AIRCARS may solve the bandpass on coarser channels than the MS (12 Jul 2014:
            # 160 kHz bcal, 40 kHz MS): a bcal channel matches the MS channels inside its width.
            idx = [int(np.argmin(np.abs(fms - f))) for f in fb]
            if np.max(np.abs(fms[idx] - fb) - np.maximum(wb / 2, 1e3)) > 0:
                raise SystemExit(f"{ct.name}: channel mismatch")
            inside = np.flatnonzero((fms >= fb.min() - wb.max() / 2) & (fms <= fb.max() + wb.max() / 2))
            idx = [int(inside.min()), int(inside.max())]
            coarse = ct.name.split("_ch_")[1].split(".")[0]
            ms = out / f"{pair}_paircars_{coarse}.ms"
            fresh_copy(src, ms, f"{min(idx)}~{max(idx)}")
            applycal(vis=str(ms), gaintable=[str(ct)], calwt=False, interp=["nearest,nearest"], flagbackup=False)
            vis.append(str(ms))
    else:
        raise SystemExit(f"unknown solver {solver}")
    prefix = out / f"{pair}_{solver}"
    for p in out.glob(prefix.name + ".*"):
        if p.suffix != ".ms":
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    tclean(vis=vis, imagename=str(prefix), datacolumn="corrected", imsize=[sc["imsize"]] * 2,
           cell=f"{sc['cell_arcsec']}arcsec", phasecenter=centre, stokes="I", specmode="mfs",
           weighting=sc["weighting"], robust=sc["robust"], deconvolver="hogbom", niter=sc["niter"], gain=0.1,
           threshold=0.0, pblimit=-1.0, savemodel="none", restoration=True, parallel=False, interactive=False)
    exportfits(imagename=str(prefix) + ".image", fitsimage=str(prefix) + ".fits", overwrite=True)
    for v in vis:
        shutil.rmtree(v, ignore_errors=True)
    for p in out.glob(prefix.name + ".*"):
        if p.suffix != ".fits":
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    st = image_stats(Path(str(prefix) + ".fits"), centre)
    merge_metrics(root, sun, ["selfcheck", pair], {solver: st})
    print(f"SELFCHECK_OK {solver} {pair} peak/rms={st['peak_over_rms']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
