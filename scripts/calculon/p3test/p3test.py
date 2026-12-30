"""Phase III test: image one 10 s slice of a solar scan without P-AIRCARS self-calibration.

Steps (each writes into WORK = /scratch/<user>/qs-cmp/p3test/<obsid>_ch<ch>):

  prep   split the first P-AIRCARS 10 s frame out of the raw MS (raw.ms);
         cal.ms  = raw + calibrator tables only (bandpass with attenuation, cross-hand phase);
         self.ms = cal.ms corrected data + P-AIRCARS self-cal tables (bcal, gcal);
         info.json with time, Sun position, frequency, P-AIRCARS image grid.
  vis    visibility amplitude against baseline length for raw / cal / self (vis.npz),
         and antenna names of the Sun MS and of the calibrator table (antennas.json).
  tables gains of the calibrator and self-cal tables per antenna (tables.npz).

Run inside the P-AIRCARS env (casatools, casatasks). WSClean runs from the shell script.
"""
import glob
import json
import os
import shutil
import sys

import numpy as np

USER = os.environ.get("USER", "andre_csillaghy")
PC_OUT = f"/scratch/{USER}/paircars/out"


def pc_dirs(obsid, ch):
    base = glob.glob(f"{PC_OUT}/qs2_{obsid}_ch{ch}/2*/")[0]
    tgt = glob.glob(base + f"{obsid}_target")[0]
    return base, tgt


def first_frame(tgt):
    imgs = sorted(glob.glob(tgt + "/imagedir*/pbcor_images/*.fits"))
    return imgs


def prep(obsid, ch, work):
    from astropy.coordinates import EarthLocation, get_body
    from astropy.io import fits
    from astropy.time import Time
    import astropy.units as u
    from casatasks import applycal, split
    from casatools import table

    base, tgt = pc_dirs(obsid, ch)
    imgs = first_frame(tgt)
    hdr = fits.getheader(imgs[0])
    stamp = os.path.basename(imgs[0]).split("_")[1]          # 20251007040003.4
    t0 = Time.strptime(stamp.split(".")[0], "%Y%m%d%H%M%S") + float("0." + stamp.split(".")[1]) * u.s
    # P-AIRCARS names the frame by its start; take 10 s from there.
    t1 = t0 + 10 * u.s
    fmt = lambda t: t.strftime("%Y/%m/%d/%H:%M:%S.") + f"{t.datetime.microsecond // 100000}"
    rawfull = f"{work}/{obsid}_ch{ch}.ms"
    raw = f"{work}/raw.ms"
    if not os.path.isdir(raw):
        split(vis=rawfull, outputvis=raw, datacolumn="data", timerange=f"{fmt(t0)}~{fmt(t1)}")
    cal_dir = base + "calibrators/caltables"
    bcal = glob.glob(f"{cal_dir}/calibrator_*_ch_{ch}.bcal.att*") or glob.glob(f"{cal_dir}/calibrator_*_ch_{ch}.bcal")
    kc = glob.glob(f"{cal_dir}/calibrator_*_ch_{ch}.kcrosscal")
    basic = bcal[:1] + kc[:1]
    selfc = [t for t in (glob.glob(f"{tgt}/caltables/selfcal_*_ch_{ch}.bcal") + glob.glob(f"{tgt}/caltables/selfcal_*_ch_{ch}.gcal"))]
    cal = f"{work}/cal.ms"
    if not os.path.isdir(cal):
        shutil.copytree(raw, cal)
        applycal(vis=cal, gaintable=basic, calwt=[False] * len(basic), flagbackup=False)
    selfbase = f"{work}/self.ms"
    if not os.path.isdir(selfbase):
        split(vis=cal, outputvis=selfbase, datacolumn="corrected")
        if selfc:
            applycal(vis=selfbase, gaintable=selfc, calwt=[False] * len(selfc), flagbackup=False,
                     applymode="calonly")
    tb = table()
    tb.open(raw)
    tt = np.unique(tb.getcol("TIME"))
    tb.close()
    tb.open(raw + "/SPECTRAL_WINDOW")
    mhz = float(np.mean(tb.getcol("CHAN_FREQ"))) / 1e6
    tb.close()
    tmid = Time(np.mean(tt) / 86400, format="mjd")
    mwa = EarthLocation.from_geodetic(116.67081524 * u.deg, -26.70331940 * u.deg, 377.83 * u.m)
    sun = get_body("sun", tmid, mwa)
    info = dict(obsid=obsid, ch=ch, t0=t0.isot, t1=t1.isot, tmid=tmid.isot, ntimes=len(tt), mhz=mhz,
                sun=sun.to_string("hmsdms", precision=2), basic=basic, selfcal=selfc,
                pc_image=imgs[0], pc_hpc=sorted(glob.glob(tgt + "/imagedir*/final_hpcs/*.fits"))[:1],
                pc_cell_arcsec=abs(hdr["CDELT1"]) * 3600, pc_size=int(hdr["NAXIS1"]),
                pc_bmaj=hdr.get("BMAJ", 0) * 3600, pc_bmin=hdr.get("BMIN", 0) * 3600)
    json.dump(info, open(f"{work}/info.json", "w"), indent=1)
    print(json.dumps(info, indent=1))


def _amp_uv(ms, col, mhz):
    from casatools import table
    tb = table()
    tb.open(ms)
    uvw = tb.getcol("UVW")
    d = tb.getcol(col)              # (pol, chan, row)
    f = tb.getcol("FLAG")
    a1 = tb.getcol("ANTENNA1")
    a2 = tb.getcol("ANTENNA2")
    tb.close()
    lam = 299.792458 / mhz
    q = np.hypot(uvw[0], uvw[1]) / lam
    I = 0.5 * (d[0] + d[3])
    fl = f[0] | f[3]
    I = np.where(fl, np.nan, I)
    I = np.nanmean(I, axis=0)       # over fine channels
    keep = (a1 != a2)
    # average over time per baseline (vector mean)
    key = a1[keep] * 10000 + a2[keep]
    uk, inv = np.unique(key, return_inverse=True)
    re = np.bincount(inv, np.nan_to_num(I[keep].real), len(uk))
    im = np.bincount(inv, np.nan_to_num(I[keep].imag), len(uk))
    n = np.bincount(inv, np.isfinite(I[keep]).astype(float), len(uk))
    qq = np.bincount(inv, q[keep], len(uk)) / np.bincount(inv, None, len(uk))
    with np.errstate(invalid="ignore", divide="ignore"):
        amp = np.hypot(re, im) / n
    return qq, amp


def vis(obsid, ch, work):
    from casatools import table
    info = json.load(open(f"{work}/info.json"))
    out = {}
    for name, ms, col in [("raw", "raw.ms", "DATA"), ("cal", "cal.ms", "CORRECTED_DATA"),
                          ("self", "self.ms", "CORRECTED_DATA" if info["selfcal"] else "DATA")]:
        q, a = _amp_uv(f"{work}/{ms}", col, info["mhz"])
        out[name + "_q"] = q
        out[name + "_amp"] = a
    np.savez(f"{work}/vis.npz", **out)
    tb = table()
    tb.open(f"{work}/raw.ms/ANTENNA")
    sun_names = list(tb.getcol("NAME"))
    tb.close()
    tb.open(info["basic"][0] + "/ANTENNA")
    cal_names = list(tb.getcol("NAME"))
    tb.close()
    same = sum(1 for i, n in enumerate(sun_names) if i < len(cal_names) and cal_names[i] == n)
    json.dump(dict(sun=sun_names, cal=cal_names, same_index_same_name=same,
                   n_sun=len(sun_names), n_cal=len(cal_names)),
              open(f"{work}/antennas.json", "w"), indent=1)
    print("antennas: sun", len(sun_names), "cal", len(cal_names), "same name at same index", same)


def remap_table(src, dst, sun_ms):
    """Copy a caltable and renumber its antennas by NAME into the Sun MS antenna order."""
    from casatools import table
    tb = table()
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    tb.open(dst + "/ANTENNA")
    cal_names = list(tb.getcol("NAME"))
    tb.close()
    tb.open(sun_ms + "/ANTENNA")
    sun_names = list(tb.getcol("NAME"))
    tb.close()
    idx = {n: i for i, n in enumerate(sun_names)}
    tb.open(dst, nomodify=False)
    a1 = tb.getcol("ANTENNA1")
    a2 = tb.getcol("ANTENNA2")
    new1 = np.array([idx.get(cal_names[j], -1) for j in a1])
    new2 = np.array([idx.get(cal_names[j], -1) if j >= 0 else -1 for j in a2])
    bad = np.where(new1 < 0)[0]
    tb.putcol("ANTENNA1", np.where(new1 < 0, 0, new1))
    tb.putcol("ANTENNA2", new2)
    if len(bad):
        tb.removerows(bad.tolist())
    tb.close()
    shutil.rmtree(dst + "/ANTENNA")
    shutil.copytree(sun_ms + "/ANTENNA", dst + "/ANTENNA")
    return len(bad)


def byname(obsid, ch, work):
    """cal_byname.ms: raw + calibrator tables renumbered by antenna name."""
    from casatasks import applycal
    info = json.load(open(f"{work}/info.json"))
    raw = f"{work}/raw.ms"
    tabs = []
    for t in info["basic"]:
        dst = f"{work}/byname_{os.path.basename(t)}"
        dropped = remap_table(t, dst, raw)
        print("remapped", t, "dropped rows", dropped)
        tabs.append(dst)
    out = f"{work}/cal_byname.ms"
    if os.path.isdir(out):
        shutil.rmtree(out)
    shutil.copytree(raw, out)
    applycal(vis=out, gaintable=tabs, calwt=[False] * len(tabs), flagbackup=False)
    q, a = _amp_uv(out, "CORRECTED_DATA", info["mhz"])
    d = dict(np.load(f"{work}/vis.npz"))
    d["byname_q"], d["byname_amp"] = q, a
    np.savez(f"{work}/vis.npz", **d)


def tables(obsid, ch, work):
    from casatools import table
    info = json.load(open(f"{work}/info.json"))
    tb = table()
    out = {}
    for i, t in enumerate(info["basic"] + info["selfcal"]):
        tb.open(t)
        cols = tb.colnames()
        p = tb.getcol("CPARAM") if "CPARAM" in cols else tb.getcol("FPARAM")
        fl = tb.getcol("FLAG")
        a = tb.getcol("ANTENNA1")
        tm = tb.getcol("TIME")
        tb.close()
        k = os.path.basename(t).replace(".", "_")
        out[k + "_par"] = np.where(fl, np.nan, p)
        out[k + "_ant"] = a
        out[k + "_time"] = tm
    np.savez(f"{work}/tables.npz", **out)
    print("tables:", list(out)[::3])


if __name__ == "__main__":
    step, obsid, ch, work = sys.argv[1:5]
    {"prep": prep, "vis": vis, "byname": byname, "tables": tables}[step](obsid, ch, work)
