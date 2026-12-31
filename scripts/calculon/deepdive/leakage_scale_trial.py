"""Trial: keep each channel's own leakage (D) table, but put one factor per channel into it so that the
whole-Sun flux stays what it was before the leakage correction. Works on copies; the pipeline is not touched.

Data: the walkthrough notebooks' data after the calibrator and self-calibration tables, without D.
Factor f = median over the 28 frames of the flux within 2 R_sun, without D / with D. The corrected data are
D^-1 V D^-H, so a copy of the table divided by sqrt(f) multiplies the data by f. For comparison the same factor
is also estimated from the Stokes I visibilities alone (what a pipeline could do without extra imaging).
Then: goquartical, the pipeline's wsclean command (IQUV, 28 frames of 10 s), and the pipeline's primary-beam and
leakage correction and helioprojective maps for a quiet frame, the brightest frame and the mean of the 28 frames.

    python leakage_scale_trial.py <obsid> <OUT> [channel [table channel]]
    -> OUT/results_<channel>[_table<t>].json, OUT/maps_<same>.npz

With a table channel, the other channel's leakage table is used (factor from the leakage test of 30 Dec 2026).
"""
import glob, json, os, re, shutil, sys
import numpy as np
import zarr
from astropy.io import fits

sys.path.insert(0, os.path.expanduser("~/mwa/walkthrough"))
import wt
from paircars.utils import basic_utils
from paircars.utils.udocker_utils import run_wsclean, run_quartical
from paircars.utils.image_utils import make_stokes_wsclean_imagecube
from paircars.utils.mwa_ploting_utils import save_in_hpc
from paircars.pipeline.single_image_mwapbcor import get_pbcor_image

OBS, OUT = sys.argv[1:3]
ONLY = sys.argv[3] if len(sys.argv) > 3 else "all"
TABLE = sys.argv[4] if len(sys.argv) > 4 else ""        # leakage table of this channel instead of the own one
TAG = ONLY + (f"_table{TABLE}" if TABLE else "")
CHANS = {"1093148224": (169, 170), "1094959208": (139, 140)}[OBS]
RUN = f"{OBS}_ch{CHANS[0]}-{CHANS[1]}"
P = "/scratch/andre_csillaghy/paircars"
WT = f"{P}/walkthrough/{RUN}"
PIPE_W = glob.glob(f"{P}/work/wt_{RUN}/20*/*_target")[0]
CALT = glob.glob(f"{P}/out/wt_{RUN}/20*/{OBS}_target/caltables")[0]
NB = glob.glob(os.path.expanduser(f"~/mwa/walkthrough/paircars_walkthrough_{'aug27' if OBS == '1093148224' else 'sep17'}.py"))[0]
DATADIR = basic_utils.get_datadir()
NCPU = int(os.environ.get("SLURM_CPUS_PER_TASK", 8))
os.makedirs(OUT, exist_ok=True)


def sun_meta():
    """the metafits the notebook uses"""
    src = open(NB).read()
    dd = re.search(r'^DD = (.+)$', src, re.M).group(1).split("#")[0].strip()
    ns = dict(P=P, SUN_OBS=OBS, os=os, USER=os.environ["USER"])
    return f"{eval(dd, ns)}/sun/{OBS}.metafits"


META = sun_meta()
assert os.path.exists(META), META


def frames(prefix, s="I"):
    f = sorted(glob.glob(f"{prefix}-t*-{s}-image.fits"))
    assert len(f) == 28, (prefix, s, len(f))
    return f


def geometry(h, shape):
    pix = abs(h["CDELT1"]) * 3600
    bpix = np.pi * h["BMAJ"] * h["BMIN"] * 3600 ** 2 / (4 * np.log(2)) / pix ** 2
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    return bpix, np.hypot(xx - (h["CRPIX1"] - 1), yy - (h["CRPIX2"] - 1)) * pix / wt.RSUN


def fluxes(prefix):
    """per frame: flux of I, Q, U, V within 2 R_sun; quiet disk (clipped map); peak; noise outside 3 R_sun"""
    r = {k: [] for k in ("total", "quiet", "peak", "noise", "Q", "U", "V", "srcQ", "srcU", "srcV")}
    for i, f in enumerate(frames(prefix)):
        h = fits.getheader(f); d = np.nan_to_num(fits.getdata(f).squeeze())
        b, rad = geometry(h, d.shape); m = rad < 2
        lev = np.percentile(d[m & (d > 0)], 95)
        r["total"].append(d[m].sum() / b); r["quiet"].append(np.clip(d, None, lev)[m].sum() / b)
        r["peak"].append(d.max()); r["noise"].append(d[rad > 3].std())
        src = np.unravel_index(np.argmax(np.where(m, d, -np.inf)), d.shape)      # brightest source
        for s in "QUV":
            q = np.nan_to_num(fits.getdata(frames(prefix, s)[i]).squeeze())
            r[s].append(q[m].sum() / b); r["src" + s].append(q[src] / d[src])
    return {k: [float(x) for x in v] for k, v in r.items()}


def vis_factor(before, after):
    """f that brings Stokes I visibilities after D back to those before D (least squares), short baselines"""
    a, b = wt.table(before), wt.table(after)
    n, step, num, den = a.nrows(), 200000, 0.0, 0.0
    for s in range(0, n, step):
        k = min(step, n - s)
        u = np.hypot(*a.getcol("UVW", s, k)[:, :2].T)
        va, vb = a.getcol("CORRECTED_DATA", s, k), b.getcol("CORRECTED_DATA", s, k)
        ok = ~(a.getcol("FLAG", s, k).any(axis=-1) | b.getcol("FLAG", s, k).any(axis=-1)) & ((u > 10) & (u < 300))[:, None]
        ia, ib = (va[..., 0] + va[..., 3])[ok], (vb[..., 0] + vb[..., 3])[ok]
        num += float((ib.conj() * ia).real.sum()); den += float((np.abs(ib) ** 2).sum())
    a.close(); b.close()
    return num / den


def corrected_cube(prefix, which, tag, leak):
    """primary-beam corrected helioprojective I, Q, U, V of one frame or of the mean of all frames"""
    d = f"{OUT}/pb_{tag}_{which}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    fl = []
    for s in "IQUV":
        fs = frames(prefix, s); o = f"{d}/m-{s}-image.fits"
        if which == "mean":
            with fits.open(fs[0]) as hd:
                hd[0].data = np.mean([fits.getdata(f) for f in fs], axis=0).astype("float32"); hd.writeto(o)
        else:
            shutil.copy(fs[which], o)
        fl.append(o)
    cube = make_stokes_wsclean_imagecube(fl, f"{d}/cube.fits")
    out = f"{d}/cube_pbcor.fits"
    get_pbcor_image(cube, out, META, MWA_PB_file=f"{DATADIR}/mwa_full_embedded_element_pattern.h5",
                    sweet_spot_file=f"{DATADIR}/MWA_sweet_spots.npy", leakage_file=leak, interpolated=True, nthreads=NCPU)
    hpc = save_in_hpc(out, outdir=d)
    x = np.squeeze(fits.getdata(hpc)).astype("float32"); h = fits.getheader(hpc)
    assert x.ndim == 3 and x.shape[0] == 4, x.shape
    return x, h


res, maps = {"factors": {}}, {}
for c in CHANS if ONLY == "all" else (int(ONLY),):
    before = glob.glob(f"{WT}/target_{OBS}_ch_{c}_t_*_basiccal_nopol.ms")[0]
    pre = {"noD": f"{WT}/imaging_ch{c}_noD", "D": f"{WT}/imaging_ch{c}_final", "scaled": f"{OUT}/imaging_ch{c}_scaled" + (f"_table{TABLE}" if TABLE else "")}
    tc, x = TABLE or c, f"{c}" + (f"_table{TABLE}" if TABLE else "")
    for k in ("noD", "D"):
        res[f"{c}_{k}"] = fluxes(pre[k])
    f = float(np.median(res[f"{c}_noD"]["total"]) / np.median(res[f"{c}_D"]["total"]))
    if TABLE:
        lt = json.load(open(f"{OUT}/../leaktest/results.json"))
        f = float(np.median(res[f"{c}_noD"]["total"]) / np.median(lt[f"{c}_D{TABLE}"]["total"]))
    if len(glob.glob(f"{pre['scaled']}-t*-V-image.fits")) != 28:
        dc = f"{OUT}/ch{x}_scaled.dcal"
        shutil.rmtree(dc, ignore_errors=True); shutil.copytree(f"{CALT}/selfcal_{OBS}_ch_{tc}.dcal", dc)
        for g in glob.glob(f"{dc}/D/D_*/gains"):
            z = zarr.open(g, mode="r+"); z[...] = z[...] / np.sqrt(f)
        ms = f"{OUT}/ch{x}_scaled.ms"
        shutil.rmtree(ms, ignore_errors=True); shutil.copytree(before, ms)
        qc = (f"goquartical input_ms.path={ms} input_ms.data_column=CORRECTED_DATA output.log_to_terminal=True "
              f"output.log_directory={OUT}/qc_{x}.log output.gain_directory={OUT}/qc_{x}_temp.dcal output.overwrite=True "
              f"output.products=[corrected_data] output.columns=[CORRECTED_DATA] output.flags=True solver.terms=[D] "
              f"solver.iter_recipe=[0] solver.propagate_flags=True solver.threads={NCPU} dask.threads=1 "
              f"dask.scheduler=threads D.type=complex D.load_from={dc}/D")
        assert run_quartical(qc, "paircarsquartical") == 0
        fv = vis_factor(before, ms) * f       # the scaled data already hold f
        json.dump(fv, open(f"{OUT}/visfactor_{x}.json", "w"))
        p = wt.wsclean_commands(f"{PIPE_W}/logs/imaging_{OBS}_ch_{c}.log")[0].split()
        cmd = " ".join(pre["scaled"] if i and p[i - 1] == "-name" else a for i, a in enumerate(p[:-1])) + " " + ms
        assert run_wsclean(cmd, "paircarswsclean") == 0
        shutil.rmtree(ms, ignore_errors=True)
    fv = json.load(open(f"{OUT}/visfactor_{x}.json"))
    res["factors"][str(c)] = dict(images=f, visibilities=fv)
    res[f"{c}_scaled"] = fluxes(pre["scaled"])
    print(f"ch {c}: factor from the images {f:.3f}, from the visibilities {fv:.3f}", flush=True)
    burst = int(np.argmax(res[f"{c}_noD"]["peak"]))
    res[f"{c}_brightest_frame"] = burst
    for k in pre:
        q = res[f"{c}_{k}"]
        print(f"ch {c} {k}: median flux {np.median(q['total'])/1e3:.1f} kJy, quiet disk {np.median(q['quiet'])/1e3:.1f}, "
              + ", ".join(f"{s}/I {100*np.median(np.array(q[s])/np.array(q['total'])):.1f}%" for s in "QUV")
              + f"; brightest source V/I {100*np.median(q['srcV']):.1f}%", flush=True)
        # the leakage file was measured with D applied, so it is not used without D
        leak = "" if k == "noD" else f"{CALT}/selfcal_{OBS}_ch_{tc if k == 'scaled' else c}.leakage"
        for which, nm in ((10, "quiet"), (burst, "burst"), ("mean", "mean")):
            cube, h = corrected_cube(pre[k], which, f"ch{x}_{k}", leak)
            maps[f"{c}_{k}_{nm}"] = cube
            res[f"{c}_{k}_{nm}_hdr"] = {a: h.get(a) for a in ("CDELT1", "CDELT2", "CRPIX1", "CRPIX2", "CRVAL1", "CRVAL2",
                                                             "CUNIT1", "BUNIT", "BMAJ", "BMIN", "BPA", "DATE-OBS", "RSUN_OBS")}
        json.dump(res, open(f"{OUT}/results_{TAG}.json", "w"), indent=1)
np.savez_compressed(f"{OUT}/maps_{TAG}.npz", **maps)
print("SCALE_TRIAL_DONE")
