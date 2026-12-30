"""Deep dive 27 Aug 2014 (1093148224), 216.31/217.60 MHz: does the leakage (D) table make the
217.60 MHz deficit, and is it the table of 217.60 MHz itself?

Starts from the walkthrough notebook's data after the Cen A and self-calibration tables, without D
(target_*_basiccal_nopol.ms, already flagged). Applies a D table with QuartiCal as the pipeline does and
images the 28 frames of 10 s with the pipeline's wsclean command:

    each channel with its own D table   (control: should repeat the 0.90 of the notebook)
    each channel with the other's table (one table for both channels)

The images without any D correction exist from the notebook (imaging_ch<c>_noD-*). Writes per-frame
fluxes to results.json and a figure to leakage_test.png/svg in OUT.
"""
import glob, json, os, shutil, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from astropy.io import fits

sys.path.insert(0, os.path.expanduser("~/mwa/walkthrough"))
import wt
from paircars.utils.udocker_utils import run_wsclean, run_quartical

SUN_OBS, CHANS = "1093148224", (169, 170)
MHZ = {169: "216.31 MHz", 170: "217.60 MHz"}
P = "/scratch/andre_csillaghy/paircars"
WT = f"{P}/walkthrough/{SUN_OBS}_ch169-170"
PIPE_W = glob.glob(f"{P}/work/wt_{SUN_OBS}_ch169-170/20140827/*_target")[0]
DCAL = f"{P}/out/wt_{SUN_OBS}_ch169-170/20140827/{SUN_OBS}_target/caltables/selfcal_{SUN_OBS}_ch_{{c}}.dcal"
OUT = sys.argv[1]
NCPU = int(os.environ.get("SLURM_CPUS_PER_TASK", 8))
RSUN = wt.RSUN
os.makedirs(OUT, exist_ok=True)


def nopol(c):
    return glob.glob(f"{WT}/target_{SUN_OBS}_ch_{c}_t_*_basiccal_nopol.ms")[0]


def frame_fluxes(prefix):
    """Per 10 s frame: flux within 2 R_sun, and the same with the map clipped at its disk level
    (95th percentile of the positive pixels within 2 R_sun), which follows the quiet Sun."""
    tot, quiet, peak = [], [], []
    for f in sorted(glob.glob(f"{prefix}-t*-I-image.fits")):
        d = np.nan_to_num(fits.getdata(f).squeeze()); h = fits.getheader(f)
        pix = abs(h["CDELT1"]) * 3600
        bpix = np.pi * h["BMAJ"] * h["BMIN"] * 3600 ** 2 / (4 * np.log(2)) / pix ** 2
        yy, xx = np.mgrid[:d.shape[0], :d.shape[1]]
        m = np.hypot(xx - (h["CRPIX1"] - 1), yy - (h["CRPIX2"] - 1)) * pix < 2 * RSUN
        lev = np.percentile(d[m & (d > 0)], 95)
        tot.append(d[m].sum() / bpix); quiet.append(np.clip(d, None, lev)[m].sum() / bpix); peak.append(d.max())
    return dict(total=[float(x) for x in tot], quiet=[float(x) for x in quiet], peak=[float(x) for x in peak])


res = {}
for c in CHANS:
    res[f"{c}_noD"] = frame_fluxes(f"{WT}/imaging_ch{c}_noD")
    res[f"{c}_pipelineD"] = frame_fluxes(f"{WT}/imaging_ch{c}_final")
    pcmd = wt.wsclean_commands(f"{PIPE_W}/logs/imaging_{SUN_OBS}_ch_{c}.log")[0].split()
    for d in CHANS:
        tag = f"{c}_D{d}"
        ms = f"{OUT}/ch{c}_D{d}.ms"
        name = f"{OUT}/imaging_ch{c}_D{d}"
        if len(glob.glob(f"{name}-t*-I-image.fits")) == 28:   # made by an earlier run
            res[tag] = frame_fluxes(name)
            continue
        shutil.rmtree(ms, ignore_errors=True); shutil.copytree(nopol(c), ms)
        qc = ("goquartical input_ms.path={ms} input_ms.data_column=CORRECTED_DATA output.log_to_terminal=True "
              "output.log_directory={o}/qc_{t}.log output.gain_directory={o}/qc_{t}_temp.dcal "
              "output.overwrite=True output.products=[corrected_data] output.columns=[CORRECTED_DATA] output.flags=True "
              "solver.terms=[D] solver.iter_recipe=[0] solver.propagate_flags=True solver.threads={n} dask.threads=1 "
              "dask.scheduler=threads D.type=complex D.load_from={dc}/D").format(ms=ms, o=OUT, t=tag, n=NCPU,
                                                                               dc=DCAL.format(c=d))
        assert run_quartical(qc, "paircarsquartical") == 0, tag
        name = f"{OUT}/imaging_ch{c}_D{d}"
        cmd = " ".join(name if i > 0 and pcmd[i - 1] == "-name" else a for i, a in enumerate(pcmd[:-1])) + " " + ms
        assert run_wsclean(cmd, "paircarswsclean") == 0, tag
        res[tag] = frame_fluxes(name)
        q = np.array(res[tag]["quiet"])
        print(f"{MHZ[c]} with the D table of {MHZ[d]}: {len(q)} frames, quiet-disk flux median {np.median(q)/1e3:.1f} kJy, "
              f"{np.isnan(q).sum()} NaN", flush=True)
        shutil.rmtree(ms, ignore_errors=True)
        for f in glob.glob(f"{name}-t*-[QUV]-*.fits") + glob.glob(f"{name}-t*-I-model.fits") + glob.glob(f"{name}-t*-I-residual.fits"):
            os.remove(f)
json.dump(res, open(f"{OUT}/results.json", "w"), indent=1)

# ---- figure
cases = [("noD", "no leakage correction", "tab:green"),
         ("own", "each channel with its own table (as the pipeline)", "tab:red"),
         ("D169", "both with the table of 216.31 MHz", "tab:blue"),
         ("D170", "both with the table of 217.60 MHz", "tab:purple")]
key = {"noD": ("169_noD", "170_noD"), "own": ("169_D169", "170_D170"),
       "D169": ("169_D169", "170_D169"), "D170": ("169_D170", "170_D170")}
fig = plt.figure(figsize=(17, 9))
gs = fig.add_gridspec(2, 5, height_ratios=[1, 1.1])
t = np.arange(28) * 10 + 5
for kind, ax, lab in (("quiet", fig.add_subplot(gs[0, :3]), "quiet disk (map clipped at the disk level)"),):
    for k, txt, col in cases:
        a, b = (np.array(res[x][kind]) for x in key[k])
        r = b / a
        ax.plot(t[:len(r)], r, "o-", color=col, ms=4, label=f"{txt}: median {np.median(r):.3f}")
    ax.axhspan(0.95, 1.05, color="0.9", zorder=0); ax.axhline(1, color="grey", lw=0.6)
    ax.set_xlabel("seconds after 04:16:54 UT (10 s frames)"); ax.set_ylabel("flux 217.60 / 216.31 MHz")
    ax.set_title(f"Ratio of the two channels per frame, {lab}"); ax.legend(fontsize=8)
ax = fig.add_subplot(gs[0, 3:])
w = 0.2
for i, (k, txt, col) in enumerate(cases):
    a, b = (np.median(res[x]["quiet"]) / 1e3 for x in key[k])
    ax.bar(np.array([0, 1]) + (i - 1.5) * w, [a, b], w, color=col, label=txt)
ax.set_xticks([0, 1]); ax.set_xticklabels(["216.31 MHz", "217.60 MHz"])
ax.set_ylabel("quiet-disk flux, median of 28 frames (kJy)"); ax.legend(fontsize=7); ax.set_title("Flux of each channel")
frame = 10
for j, (lab, f) in enumerate([("216.31 MHz, own table", f"{OUT}/imaging_ch169_D169"),
                              ("217.60 MHz, no correction", f"{WT}/imaging_ch170_noD"),
                              ("217.60 MHz, own table", f"{OUT}/imaging_ch170_D170"),
                              ("217.60 MHz, table of 216.31 MHz", f"{OUT}/imaging_ch170_D169"),
                              ("216.31 MHz, table of 217.60 MHz", f"{OUT}/imaging_ch169_D170")]):
    ax = fig.add_subplot(gs[1, j])
    fn = sorted(glob.glob(f"{f}-t*-I-image.fits"))[frame]
    wt.show_image(ax, fn, vmin=0, vmax=5000, title=f"{lab}\nframe {frame + 1} of 28")
fig.suptitle("MWA 1093148224, 27 Aug 2014: leakage test on 216.31 / 217.60 MHz (maps: same colour scale 0-5000 Jy/beam)",
             fontsize=11)
fig.tight_layout()
fig.savefig(f"{OUT}/leakage_test.png", dpi=120); fig.savefig(f"{OUT}/leakage_test.svg")
print("LEAK_TEST_DONE")
