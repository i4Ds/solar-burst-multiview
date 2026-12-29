# %% [markdown]
# # P-AIRCARS calibration, step by step: 27 August 2014
#
# **Deep dive, 27 August 2014 04:16–04:21 UT (obsid 1093148224), quiet Sun, MWA coarse channels 169 and 170 (216.3 and 217.6 MHz).
# Calibrator Cen A (1093159024), observed 3.0 h after the Sun.**
#
# This notebook repeats, one at a time, the steps by which P-AIRCARS turns the raw data into a calibrated image, as in the
# 4 December 2015 walkthrough (docs/paircars-walkthrough-dec4.md; same section numbers). It calls the same programs with the
# same settings, plots what each step changes, and compares with the files of a full pipeline run that kept every
# intermediate file (TAG wt_1093148224_ch169-170, the quiet-Sun pipeline's recipe v2 on the same data).
# The explanations and the findings are in docs/deepdive-aug27-2014.md.
# The question: why is 217.59 MHz 13 % fainter than 216.31 MHz in the final maps (QA test I05, ratio 0.87, expected 1.00-1.02)?
#
# On calculon it runs as a batch job with walkthrough/run_py_cells.py (scripts/calculon/deepdive/aug27_wt_nb.sbatch),
# which saves every figure under its section number. The notebook never changes its input files.

# %%
import glob, os, shutil, subprocess, sys, time
import numpy as np
import matplotlib.pyplot as plt
from astropy.io import fits
try:
    from matplotlib_inline.backend_inline import set_matplotlib_formats
    set_matplotlib_formats("svg")             # vector plots: text stays sharp when zoomed
except ImportError:                           # batch run (run_py_cells.py): figures are saved to files
    pass
plt.rcParams["svg.fonttype"] = "none"

# Tables are read with casatools only. python-casacore in the same process as casatools kills the
# kernel without a message at the first table read (tested on calculon, 12 Dec 2026).
from casatasks import (mstransform, split, initweights, flagdata, flagmanager, bandpass, gaincal,
                       applycal, ft, delmod)

sys.path.insert(0, os.environ.get("WALKTHROUGH_DIR", os.path.expanduser("~/mwa/walkthrough")))
import wt
import wt_figs                      # the B2.4 and B2.5 illustrations
from wt import CH, COL

from paircars.utils import basic_utils
from paircars.utils.ms_metadata import get_timeranges
from paircars.utils.mwa_utils import get_mwa_bad_ants, get_gleam_uvrange, get_selfcal_uvrange
from paircars.utils.flagging import flag_badants, flag_quartical_table
from paircars.utils.calibration import (interpolate_bpass, scale_bandpass, quartical_matrix_normalize,
                                        uvrange_casa_to_quartical, calc_bw_smearing_freqwidth)
from paircars.utils.crossphasecal import crossphasecal
from paircars.utils.udocker_utils import run_wsclean, run_quartical
from paircars.utils.sunpos_utils import move_to_sun, radec_sun
from paircars.utils.image_utils import create_circular_mask, make_stokes_wsclean_imagecube
from paircars.utils.selfcal_utils import make_qs_model, do_uvsub_flag, calc_leakage, correct_leakage
from paircars.utils.imaging import calc_psf, calc_cellsize, calc_field_of_view, calc_maxuv
from paircars.pipeline.import_model import import_hyperdrive_model
from paircars.pipeline.flagging import single_ms_flag
_mac = wt.mac_direct_tools()   # Mac container only, see wt.py; returns False on calculon
if _mac:
    run_quartical = _mac.get("run_quartical", run_quartical)

plt.rcParams.update({"figure.dpi": 90, "font.size": 9})

# calculon only: the data of this deep dive are kept in /scratch/andre_csillaghy/qs/deepdive/1093148224/wt.
P = os.environ.get("PAIRCARS_P", "/scratch/andre_csillaghy/paircars")
SUN_OBS, CAL_OBS, PAIR, DATEDIR = "1093148224", "1093159024", "169-170", "20140827"
DD = f"/scratch/andre_csillaghy/qs/deepdive/{SUN_OBS}/wt"
SUN_MS = f"{DD}/sun/{SUN_OBS}_ch{PAIR}.ms"          # Sun, 2 s, 40 kHz, 64 channels (read only)
SUN_META = f"{DD}/sun/{SUN_OBS}.metafits"
CAL_SRC = f"{DD}/cal/{CAL_OBS}_ch{PAIR}.ms"         # Cen A, the pipeline's copy (read only)
CAL_META = f"{DD}/cal/{CAL_OBS}.metafits"
DATADIR = basic_utils.get_datadir()                 # GGSM.txt, FEE beam files, sweet spots
RUN = os.environ.get("WT_RUN", f"wt_{SUN_OBS}_ch{PAIR}")   # the reference run (aug27_wt_ref.sbatch)
PIPE_W = glob.glob(f"{P}/work/{RUN}/{DATEDIR}/*_target")[0]   # pipeline intermediates
PIPE_O = f"{P}/out/{RUN}/{DATEDIR}"                           # pipeline products
WT = f"{P}/walkthrough/{SUN_OBS}_ch{PAIR}"                     # this notebook's work
os.makedirs(WT, exist_ok=True)
os.chdir(WT)   # udocker containers (wsclean, hyperdrive, QuartiCal) and the beam caches use the working directory
NCPU = int(os.environ.get("SLURM_CPUS_PER_TASK", 4))
CHANS = tuple(int(x) for x in PAIR.split("-"))
CALNAME_ = "Cen A"


def _template(prefix, where=None):
    """The pipeline's file name for coarse channel CHANS[0], as a template with {c}."""
    c0 = CHANS[0]
    names = sorted(os.path.basename(p)[:-3] for p in glob.glob(f"{where or PIPE_W}/{prefix}_ch_{c0}_t_*.ms"))
    names = [n for n in names if n.count("_") == names[0].count("_")]
    return names[0].replace(f"_ch_{c0}_", "_ch_{c}_")


CALNAME = _template(f"calibrator_{CAL_OBS}")
SCNAME = _template(f"selfcal_{SUN_OBS}")
TGNAME = _template(f"target_{SUN_OBS}", f"{PIPE_O}/{SUN_OBS}_target/calibrated_ms")   # P-AIRCARS moves the calibrated Sun data to the output folder


def _freq(ms):
    t = wt.table(ms + "/SPECTRAL_WINDOW"); f = t.getcol("CHAN_FREQ")[0] / 1e6; t.close()
    return f


def _spw(src, pipe):
    """CASA spw selection of the fine channels of src that the pipeline kept in pipe."""
    fs, fp = _freq(src), _freq(pipe)
    i = [int(np.argmin(np.abs(fs - x))) for x in fp]
    if i != list(range(i[0], i[-1] + 1)):
        # the pipeline averaged fine channels (the Sun's self-cal file): take every fine channel inside
        # the averaged channels, from their widths
        t = wt.table(pipe + "/SPECTRAL_WINDOW"); w = np.abs(t.getcol("CHAN_WIDTH")[0]) / 1e6; t.close()
        inside = np.where((fs >= fp[0] - w[0] / 2 - 1e-6) & (fs <= fp[-1] + w[-1] / 2 + 1e-6))[0]
        i = [int(inside[0]), int(inside[-1])]
        print(f"{os.path.basename(pipe)}: {len(fp)} averaged channels of {w[0] * 1e3:.0f} kHz cover fine channels {i[0]}-{i[-1]}")
    return f"0:{i[0]}~{i[-1]}", range(i[0], i[-1] + 1)


SPW, SPW_IDX, SPW_SUN = {}, {}, {}
for c in CHANS:
    SPW[c], SPW_IDX[c] = _spw(CAL_SRC, f"{PIPE_W}/{CALNAME.format(c=c)}.ms")
    SPW_SUN[c] = _spw(SUN_MS, f"{PIPE_W}/{SCNAME.format(c=c)}.ms")[0]
CH = {c: f"{_freq(f'{PIPE_W}/{CALNAME.format(c=c)}.ms').mean():.2f} MHz" for c in CHANS}
wt.configure(rsun=954.3, ch=CH, col={CHANS[0]: "tab:blue", CHANS[1]: "tab:red"}, sun_obs=SUN_OBS, cal_obs=CAL_OBS,
             cal_name=CALNAME_, chans=CHANS, date="27 Aug 2014", ms_khz=40, cal_label="Cen A (pipeline copy)",
             sun_cmax=None, final_cmax=None)
C0, C1 = CHANS
print(f"Channels {CH}; fine channels kept by the pipeline: calibrator {SPW}, Sun {SPW_SUN}.\n"
      f"Pipeline file names: {CALNAME}, {SCNAME}, {TGNAME}.")
flux = {c: {} for c in CHANS}       # B9: flux after every step
print(f"P-AIRCARS reads its sky model and beam files from {DATADIR}.\n"
      f"The pipeline's intermediate files are in {PIPE_W}.\n"
      f"This notebook writes its own files to {WT}.")

# %% [markdown]
# ## B2. The raw data
#
# ### B2.1 The setup files (metafits)
# Each observation has a metafits file that describes its setup.
# The cell prints the two values P-AIRCARS uses later: the receiver attenuation of each observation and the tiles marked as broken.
# The figure shows the tile positions with the broken tiles, the delays that steer each tile, and the header values.

# %%
for name, mf in (("Sun", SUN_META), ("Cen A", CAL_META)):
    h = fits.getheader(mf)
    td = fits.getdata(mf, 1)
    print(f"{name}: starts {h['DATE-OBS']} UT and lasts {h['EXPOSURE']} s; receiver attenuation {h['ATTEN_DB']} dB; "
          f"pointing number (sweet spot) {h.get('GRIDNUM')}; fine channels of {h['FINECHAN']} kHz; correlator mode {h.get('MODE')}; "
          f"dipole delays {h['DELAYS']}.")
    print(f"   Tiles marked as broken: {get_mwa_bad_ants(mf)}.")
ATT_SUN, ATT_CAL = fits.getheader(SUN_META)["ATTEN_DB"], fits.getheader(CAL_META)["ATTEN_DB"]
wt_figs.fig_b2_1(SUN_META, CAL_META);

# %% [markdown]
# ### B2.2 The data files (measurement sets)
# The cell describes the Sun file and the Cen A file in words: how many time steps, channels and baselines they hold, and how much is already flagged (marked bad).
# The figure shows one row of data, the time steps of both files, and the flagged share per channel.

# %%
s_sun = wt.describe_ms(SUN_MS, "The Sun's measurement set")
s_cal = wt.describe_ms(CAL_SRC, "The Cen A measurement set")
wt_figs.fig_b2_2(SUN_MS, CAL_SRC, wt.table);

# %% [markdown]
# ### B2.3 Raw spectra on short baselines
# Baselines up to about 100 m see the whole Sun, so their amplitude follows the Sun's total flux.
# The plot shows this raw amplitude against frequency for the Sun and for Cen A, before any calibration, so the units are arbitrary.
# Shaded: the fine channels P-AIRCARS keeps for each coarse channel.

# %%
fig, ax = plt.subplots(1, 2, figsize=(11, 3.4))
for a, ms, name in ((ax[0], SUN_MS, "Sun"), (ax[1], CAL_SRC, "Cen A")):
    a.plot(wt.ms_summary(ms)["freq"], wt.stokes_i_short(ms, "DATA", nmax=500_000), "o-k")
    a.set_title(f"{name}: raw Stokes I amplitude |(XX+YY)/2|, baselines 10-100 m"); a.set_xlabel("frequency (MHz)")
    for c in CHANS:
        f = _freq(f"{PIPE_W}/{CALNAME.format(c=c)}.ms"); a.axvspan(f[0], f[-1], color=COL[c], alpha=0.1)
plt.tight_layout()

# %% [markdown]
# ### B2.4 Averaging and the ends of the observation
# Averaging makes the data smaller but blurs sources far from the image centre (smearing; see the document, B2.4).
# P-AIRCARS computes how much averaging is allowed and then caps it at 160 kHz and 2 s; these data already have 40 kHz and 2 s.
# The cell prints the allowed values.
#
# The first and last seconds of an observation can be bad.
# P-AIRCARS therefore flags 4 s at each end; CASA calls this "quack".
#
# Three figures follow: how far the longest baseline moves during the observation and how much a source loses by averaging; a simulated point source smeared by too much averaging; and the raw signal at the start and end of the observation, with the flagged steps.

# %%
from paircars.utils.calibration import calc_time_smearing_timewidth, max_time_solar_smearing
print(f"Bandwidth smearing allows channels up to {calc_bw_smearing_freqwidth(SUN_MS)} MHz wide; the data have 0.04 MHz.")
print(f"The Earth's rotation allows averaging up to {calc_time_smearing_timewidth(SUN_MS)} s.")
print(f"The motion of features on the Sun allows averaging up to {max_time_solar_smearing(SUN_MS)} s; 2 s (the cap) is used.")
DT_SUN = float(np.median(np.diff(wt.ms_summary(SUN_MS)["times"])))
QUACK = int(round(4.0 / DT_SUN))
print(f"The quack flags {QUACK} time steps of {DT_SUN:g} s at each end of the observation.")
FMID = float(np.mean(_freq(SUN_MS)))
wt_figs.fig_smearing(SUN_MS, wt.table, freq_mhz=FMID);
wt_figs.fig_smearing_sim(SUN_MS, wt.table, freq_mhz=FMID);
wt_figs.fig_quack(SUN_MS, wt.table);


def one_chunk(chunks, what):
    """get_timeranges returns chunks (one MS per chunk in the pipeline), each a list of 'start~end' ranges.
    Here every split is a single chunk; stop if that is not so."""
    print(f"{what}: the data are taken as {len(chunks)} piece(s) (one file each); the number of time ranges per piece is {[len(c) for c in chunks]}.")
    assert len(chunks) == 1, chunks
    return ",".join(chunks[0])

# %% [markdown]
# ### B2.5 All flags are removed at the start
# Before calibrating, P-AIRCARS removes all flags from the Sun data and sets all weights to 1.
# This also brings back the broken tiles, which are flagged again only for the final image.
# The cell works on a copy, because the step changes the file.
# The Cen A file has a marker (`.reset`) that tells P-AIRCARS to keep its flags.

# %%
from paircars.utils.casatasks import reset_weights_and_flags
SUN_IN = f"{WT}/input/{SUN_OBS}_ch{PAIR}.ms"
if not os.path.exists(f"{SUN_IN}/.reset"):
    shutil.rmtree(SUN_IN, ignore_errors=True); os.makedirs(os.path.dirname(SUN_IN), exist_ok=True)
    t0 = time.time(); shutil.copytree(SUN_MS, SUN_IN); print(f"Copied the Sun's measurement set in {time.time() - t0:.0f} s.")
    reset_weights_and_flags(SUN_IN, n_threads=NCPU)
    os.chdir(WT)                       # the function changes directory
print(f"Does the Cen A file carry the .reset marker (so that its flags are kept)? {os.path.exists(f'{CAL_SRC}/.reset')}.\n")
wt.describe_ms(SUN_MS, "The Sun's measurement set as it came from the archive")
wt.describe_ms(SUN_IN, "The Sun's measurement set after the reset")
SUN_RAW = SUN_MS
SUN_MS = SUN_IN                        # every later step reads the reset copy, as the pipeline does

# %% [markdown]
# The figure shows the share of flagged data per tile (left) and per time step (right), before and after the reset.

# %%
wt_figs.fig_reset(SUN_RAW, SUN_IN, wt.table);

# %% [markdown]
# ## B3. The flux scale from Cen A
# Cen A (Centaurus A), a bright radio galaxy of known brightness, was observed 3.0 h after the Sun, with the same frequencies.
# Comparing its data with a model gives a correction for each tile and fine channel; applied to the Sun, it puts the Sun's data in janskys.
#
# ### B3.1 Select the Cen A data used for calibration
# P-AIRCARS copies part of the Cen A data into a smaller file for each coarse channel: the inner fine channels, without the ends of the observation, averaged in time.
# The cell prints what is kept.
#
# The cell prints the kept time range and describes the new files.
# The figure shows which part of the observation is kept.

# %%
_tp = wt.ms_summary(f"{PIPE_W}/{CALNAME.format(c=C0)}.ms")["times"]
TBIN_CAL = float(np.median(np.diff(_tp))) if len(_tp) > 1 else 10.0
DT_CAL = float(np.median(np.diff(wt.ms_summary(CAL_SRC)["times"])))
tr_cal = one_chunk(get_timeranges(CAL_SRC, -1, -1, quack_timestamps=int(round(4.0 / DT_SUN))), "Cen A")
print(f"Cen A data: {DT_CAL:g} s steps; the pipeline averaged them to {TBIN_CAL:g} s.")
print(f"The Cen A data kept for calibration (CASA time range): {tr_cal}\n")
CAL = {}
for c in CHANS:
    out = f"{WT}/{CALNAME.format(c=c)}.ms"
    shutil.rmtree(out, ignore_errors=True)
    mstransform(vis=CAL_SRC, outputvis=out, spw=SPW[c], timerange=tr_cal, datacolumn="data",
                correlation="", timeaverage=True, timebin=f"{TBIN_CAL}s", chanaverage=False, chanbin=1)
    initweights(vis=out, wtmode="ones", dowtsp=True)
    flagdata(vis=out, mode="clip", clipzeros=True, datacolumn="data", flagbackup=False)
    CAL[c] = out
    wt.describe_ms(out, f"Our new file for coarse channel {c} ({CH[c]})")
    wt.describe_ms(f"{PIPE_W}/{CALNAME.format(c=c)}.ms", f"The pipeline's file for channel {c}, for comparison (after all its flagging)")
    print()
wt_figs.fig_b3_1(CAL_SRC, CAL, wt.table, spw=SPW_IDX, tbin=max(1, int(round(TBIN_CAL / DT_CAL))));

# %% [markdown]
# ### B3.2 Mark bad Cen A data (flagging)
# P-AIRCARS marks bad Cen A data in five passes: the broken tiles; data that are exactly zero; outliers in time or frequency; time steps or channels that are already mostly bad; and baselines outside the range the Cen A model can describe.
#
# **Broken tiles are only partly flagged.**
# The file stores each baseline as a pair of tiles, always with the tile that comes earlier in the list first.
# P-AIRCARS flags a broken tile only on the baselines where it is the first of the pair.
# So a broken tile early in the list loses most of its baselines, and one late in the list only a few, instead of all.
#
# The cell prints, for each broken tile, the share of its baselines that is flagged.
# Left plot: that share for every tile, broken tiles in red; they should all be at 100 %.
# Middle: the flagged share per fine channel. Right: the flagged share against baseline length.

# %%
bad = get_mwa_bad_ants(CAL_META).split(",")
uvr_cal = get_gleam_uvrange(CAL[C0])
print(f"Broken tiles in the Cen A metafits ({len(bad)}): {', '.join(bad)}")
print(f"The sky model is used for baselines from {uvr_cal.split('~')[0]} to {uvr_cal.split('~')[1].replace('lambda', '')} wavelengths.\n")
fig, ax = plt.subplots(1, 3, figsize=(15, 3.6))
for c in CHANS:
    ms = CAL[c]
    flag_badants(ms, bad)
    if c == C0:
        f_any, f_a1, f_a2 = wt.flag_per_antenna(ms)
        t = wt.table(ms + "/ANTENNA", ack=False); names = list(t.getcol("NAME")); t.close()
        isbad = np.array([n in bad for n in names])
        ax[0].bar(np.arange(len(names)), 100 * f_any, color=np.where(isbad, "tab:red", "0.6"), width=0.9)
        ax[0].axhline(100, color="k", lw=0.6, ls=":")
        ax[0].set_title(f"After pass 1, channel {C0}: share of each tile's\nbaselines marked bad (red: broken tiles)")
        ax[0].set_xlabel("tile, in the order of the file"); ax[0].set_ylabel("marked bad (%)")
        print("Share of each broken tile's baselines marked bad after pass 1: "
              + ", ".join(f"{n} {100 * f_any[i]:.0f} %" for i, n in enumerate(names) if isbad[i]) + ".")
    flagdata(vis=ms, mode="clip", clipzeros=True, datacolumn="data", autocorr=False, flagbackup=False)
    flagdata(vis=ms, mode="tfcrop", timefit="line", freqfit="poly", extendflags=True, flagdimension="freqtime",
             timecutoff=5.0, freqcutoff=5.0, growaround=False, action="apply", datacolumn="data", flagbackup=False)
    flagdata(vis=ms, mode="extend", datacolumn="data", clipzeros=True, extendflags=True, extendpols=True,
             growtime=80.0, growfreq=80.0, growaround=False, flagneartime=False, flagnearfreq=False, flagbackup=False)
    for u in ("<" + uvr_cal.split("~")[0] + "lambda", ">" + uvr_cal.split("~")[1]):
        try:
            flagdata(vis=ms, mode="manual", uvrange=u, flagbackup=False)
        except Exception as e:
            print(f"  There were no data to flag on baselines {u}.")
    s = wt.describe_ms(ms, f"Channel {c} after the five passes")
    ax[1].plot(s["freq"], 100 * s["flag_chan"], "o-", color=COL[c], label=CH[c])
    v = wt.read_vis(ms)
    lam = 299.792458 / s["freq"].mean()
    bins = np.logspace(0.5, 3.6, 30)
    i = np.digitize(v["uv"], bins)
    ax[2].plot(bins / lam, [100 * v["fl"][i == k].mean() if (i == k).any() else np.nan for k in range(1, 31)], "o-",
               color=COL[c], label=CH[c])
ax[1].set_title("After all passes: flagged share\nper fine channel"); ax[1].set_xlabel("MHz"); ax[1].set_ylabel("flagged (%)"); ax[1].legend(fontsize=7)
ax[2].set_xscale("log"); ax[2].set_title("After all passes: flagged share\nagainst baseline length")
ax[2].set_xlabel("baseline length (wavelengths)"); ax[2].set_ylabel("flagged (%)")
UVLO = float(uvr_cal.split("~")[0]); UVHI = float(uvr_cal.split("~")[1].replace("lambda", ""))
ax[2].axvline(UVLO, color="k", lw=0.6); ax[2].text(UVLO * 1.05, 50, f"{UVLO:.1f} λ: shorter\nbaselines flagged", fontsize=7)
plt.tight_layout()

# %% [markdown]
# ### B3.3 The sky model of Cen A
# The program hyperdrive computes what each baseline should have measured, from the 1000 brightest catalogue sources near Cen A, as the tiles see them.
# The plot compares the raw data with this model.
# The raw data are not yet calibrated, so they follow the model only up to a scale factor.

# %%
for c in CHANS:
    t0 = time.time()
    msg = import_hyperdrive_model(CAL[c], CAL_META, beamfile=f"{DATADIR}/mwa_full_embedded_element_pattern_160.h5",
                                  sourcelist=f"{DATADIR}/GGSM.txt", ncpu=NCPU)
    print(f"Channel {c} ({CH[c]}): hyperdrive {'computed the model' if msg == 0 else 'FAILED to compute the model'} in {time.time() - t0:.0f} s.")
fig, ax = plt.subplots(1, 3, figsize=(14, 3.4))
for i, c in enumerate(CHANS):
    lam = 299.792458 / wt.ms_summary(CAL[c])["freq"].mean()
    wt.amp_vs_uv(ax[i], CAL[c], "DATA", wavelength=lam, color="0.5")
    wt.amp_vs_uv(ax[i], CAL[c], "MODEL_DATA", wavelength=lam, color=COL[c])
    ax[i].set_title(f"Cen A {CH[c]}, XX, fine channel 2: raw data (grey), model (colour)")
for c in CHANS:
    s = wt.ms_summary(CAL[c])
    ax[2].plot(s["freq"], wt.stokes_i_short(CAL[c], "MODEL_DATA", 112, 3000), "s-", color=COL[c], label=f"model {CH[c]}")
    ax[2].plot(s["freq"], wt.stokes_i_short(CAL[c], "DATA", 112, 3000) * 2, "o--", color=COL[c], alpha=0.5, label="raw data × 2")
ax[2].set_title("Median Stokes I amplitude, baselines 112-3000 m"); ax[2].set_xlabel("frequency (MHz)"); ax[2].legend(fontsize=7)
plt.tight_layout()

# %% [markdown]
# ### B3.4 Compute the bandpass, first round
# The bandpass is the correction for each tile and fine channel.
# This first round only serves to find more bad data.
# The flags already set are kept (`restore_flag=False`, the fix of the 4 December walkthrough, B3.4, in our P-AIRCARS "new").
#
# The plot shows the flagged share per channel before and after this round, and the first bandpass.

# %%
REFANT = str(int(np.argmax(wt.flag_per_antenna(CAL[C0])[0] < 1)))
print(f"The reference tile (refant) is antenna number {REFANT}, the first tile that is not fully flagged.")
BCAL1, flags_before = {}, {}
for c in CHANS:
    ms = CAL[c]
    BCAL1[c] = f"{WT}/{CALNAME.format(c=c)}_round_1.bcal"
    shutil.rmtree(BCAL1[c], ignore_errors=True)
    bandpass(vis=ms, caltable=BCAL1[c], uvrange=uvr_cal + "lambda" if "lambda" not in uvr_cal else uvr_cal,
             refant=REFANT, solint="inf", combine="", gaintable=[], gainfield=[], interp=[])
    applycal(vis=ms, gaintable=[BCAL1[c]], gainfield=[""], interp=["linear,linear"], calwt=[False],
             applymode="", flagbackup=False)
    flags_before[c] = wt.ms_summary(ms)["flag_chan"]
    single_ms_flag(msname=ms, datacolumn="residual", use_rflag=True, force_flag=True, threshold=6.0,
                   flag_backup=False, restore_flag=False, n_threads=NCPU)   # keep the flags already set (the fix, B3.4)
fig, ax = plt.subplots(1, 2, figsize=(11, 3.2))
for c in CHANS:
    s = wt.ms_summary(CAL[c])
    ax[0].plot(s["freq"], 100 * flags_before[c], "o--", color=COL[c], alpha=0.5, label=f"{CH[c]} before")
    ax[0].plot(s["freq"], 100 * s["flag_chan"], "o-", color=COL[c], label="after the flagging that follows calibration")
    g = wt.read_cal(BCAL1[c])
    ax[1].plot(s["freq"], np.nanmedian(np.abs(g["g"]), axis=(0, 2)), "o-", color=COL[c], label=CH[c])
ax[0].set_title("Flagged share per fine channel (%)"); ax[0].legend(fontsize=7); ax[1].set_title("First-round bandpass amplitude, median over tiles")
for a in ax:
    a.set_xlabel("frequency (MHz)")
plt.tight_layout()

# %% [markdown]
# ### B3.5 Compute the bandpass again, and the phase between X and Y
# The bandpass is solved again from the original data.
# Then P-AIRCARS measures the cross-hand phase, a small phase shift between the X and Y feeds that would otherwise turn linear into false circular polarisation.
# It does not affect the total intensity.
#
# The plots show the bandpass, the cross-hand phase per channel, and the calibrated data divided by the model, which should be close to 1.
#

# %%
BCAL2, KCROSS = {}, {}
for c in CHANS:
    ms = CAL[c]
    BCAL2[c] = f"{WT}/{CALNAME.format(c=c)}_round_2.bcal"
    KCROSS[c] = f"{WT}/{CALNAME.format(c=c)}_round_2.kcrosscal"
    for t in (BCAL2[c], KCROSS[c]):
        shutil.rmtree(t, ignore_errors=True)
    bandpass(vis=ms, caltable=BCAL2[c], uvrange=uvr_cal if "lambda" in uvr_cal else uvr_cal + "lambda",
             refant=REFANT, solint="inf", combine="", gaintable=[], gainfield=[], interp=[])
    KCROSS[c] = crossphasecal(ms, KCROSS[c], uvrange=uvr_cal, gaintable=BCAL2[c], n_threads=NCPU)
    applycal(vis=ms, gaintable=[BCAL2[c], KCROSS[c]], gainfield=["", ""], interp=["linear,linear"] * 2,
             calwt=[False, False], applymode="", flagbackup=False)
fig, ax = plt.subplots(1, 4, figsize=(17, 3.3))
for c in CHANS:
    mine, pipe = wt.read_cal(BCAL2[c]), wt.read_cal(f"{PIPE_W}/{CALNAME.format(c=c)}_round_2.bcal")
    f = mine["freq"]
    for ant in range(0, 128, 9):
        ax[0].plot(f, np.abs(mine["g"][mine["ant"] == ant, :, 0][0]), color=COL[c], lw=0.5, alpha=0.6)
    ax[1].plot(f, np.nanmedian(np.abs(mine["g"]), axis=(0, 2)), "o-", color=COL[c], label=f"this notebook {CH[c]}")
    ax[1].plot(pipe["freq"], np.nanmedian(np.abs(pipe["g"]), axis=(0, 2)), "x--", color="k", label="pipeline" if c == C0 else None)
    kx = wt.read_cal(KCROSS[c])                     # each table and the data on their own frequency axis
    ax[2].plot(kx["freq"], np.degrees(np.angle(kx["g"][0, :, 0])), "o-", color=COL[c])
    ax[3].plot(_freq(CAL[c]), wt.stokes_i_short(CAL[c], "CORRECTED_DATA", 112, 3000) / wt.stokes_i_short(CAL[c], "MODEL_DATA", 112, 3000),
               "o-", color=COL[c], label=CH[c])
ax[0].set_title("Bandpass amplitude, X feed, every 9th tile"); ax[1].set_title("Median bandpass amplitude:\nthis notebook and the pipeline"); ax[1].legend(fontsize=7)
ax[2].set_title("Cross-hand phase (degrees)"); ax[3].set_title("Calibrated data / model, baselines 112-3000 m"); ax[3].axhline(1, color="k", lw=0.6)
for a in ax:
    a.set_xlabel("frequency (MHz)")
plt.tight_layout()

# %% [markdown]
# ### B3.6 Join the two coarse channels and correct for the attenuation
# The two bandpass tables are joined into one, and missing values are filled in from their neighbours.
# Then every gain is scaled for the difference in receiver attenuation between the Sun and Cen A (the cell prints the factor).
#
# The cell prints the factor, and the plot shows the bandpass before and after.

# %%
for c in CHANS:
    for t, src in ((f"{WT}/calibrator_{CAL_OBS}_ch_{c}.bcal", BCAL2[c]), (f"{WT}/calibrator_{CAL_OBS}_ch_{c}.kcrosscal", KCROSS[c])):
        shutil.rmtree(t, ignore_errors=True); shutil.copytree(src, t)
B = [f"{WT}/calibrator_{CAL_OBS}_ch_{c}.bcal" for c in CHANS]
K = [f"{WT}/calibrator_{CAL_OBS}_ch_{c}.kcrosscal" for c in CHANS]
before = {c: wt.read_cal(B[i]) for i, c in enumerate(CHANS)}
print(f"Joined and interpolated the bandpass tables (tables: {interpolate_bpass(B, overwrite=True)}) "
      f"and the cross-hand phase tables (tables: {interpolate_bpass(K, overwrite=True)}).")
BATT = {c: scale_bandpass(B[i], ATT_CAL, ATT_SUN) for i, c in enumerate(CHANS)}
print(f"Multiplied the bandpass gains by {10 ** (-(ATT_SUN - ATT_CAL) / 20):.4f} to undo the {ATT_SUN - ATT_CAL} dB of extra attenuation on the Sun.")
print("\n".join(f"   Channel {k} ({CH[k]}): the scaled table is {t}" for k, t in BATT.items()))
fig, ax = plt.subplots(1, 2, figsize=(11, 3.3))
for i, c in enumerate(CHANS):
    def _med(tab, a, *args, **kw):                  # each table on its own frequency axis
        g = tab if isinstance(tab, dict) else wt.read_cal(tab)
        a.plot(g["freq"], np.nanmedian(np.abs(g["g"]), axis=(0, 2)), *args, **kw)
    _med(before[c], ax[0], "o--", color=COL[c], alpha=0.5, label=f"{CH[c]} before")
    _med(B[i], ax[0], "o-", color=COL[c], label="interpolated")
    _med(BATT[c], ax[1], "o-", color=COL[c], label=f"this notebook {CH[c]}")
    patt = sorted(glob.glob(f"{PIPE_O}/calibrators/caltables/calibrator_{CAL_OBS}_ch_{c}.bcal.att*"))
    if patt:
        _med(patt[0], ax[1], "x--k", label="pipeline" if c == C0 else None)
ax[0].set_title("Median bandpass amplitude before and after interpolation")
ax[1].set_title(f"Median bandpass amplitude × {10 ** (-(ATT_SUN - ATT_CAL) / 20):.3f} (attenuation)")
for a in ax:
    a.legend(fontsize=7); a.set_xlabel("frequency (MHz)")
plt.tight_layout()

# %% [markdown]
# ### B3.7 Check: an image of Cen A (not part of the pipeline)
# P-AIRCARS never images the calibrator. We do it here to see whether the calibration makes sense.
# wsclean makes three images per channel: from all baselines, from the baselines the model is valid for, and from the model itself.
# On the valid baselines, data and model should agree. With all baselines, extended emission the model does not contain can appear.
# This takes a few minutes per image.

# %%
CENA = {}
for c in CHANS:
    CENA[c] = f"{WT}/cal_image_{c}"
    base = (f"wsclean -size 1600 1600 -scale 1amin -weight briggs 0 -pol I -niter 30000 -mgain 0.8 "
            f"-auto-threshold 3 -auto-mask 6 -multiscale -no-update-model-required -j {NCPU}")
    cut = f"-minuv-l {UVLO} -maxuv-l {UVHI}"
    for col, tag, extra in (("CORRECTED_DATA", "CORRECTED", ""), ("CORRECTED_DATA", "CORRUV", cut), ("MODEL_DATA", "MODEL", cut)):
        if not os.path.exists(f"{CENA[c]}_{tag}-image.fits"):
            if run_wsclean(f"{base} {extra} -name {CENA[c]}_{tag} -data-column {col} {CAL[c]}", "paircarswsclean") != 0:
                raise RuntimeError("wsclean failed. On this Mac this happens when Rosetta is missing: the container then "
                                   "emulates x86 with QEMU, and wsclean crashes.")
from astropy.time import Time
_ct = wt.ms_summary(CAL[C0])["times"]
fig, rows = wt_figs.fig_cena(CENA, title=f"B3.7  Cen A, 27 Aug 2014 {Time(_ct[0] / 86400, format='mjd').isot[11:19]}–{Time(_ct[-1] / 86400, format='mjd').isot[11:19]} UT")
for c, pd, pu, pm, fd, fu, fm, rms in rows:
    print(f"Channel {c} ({CH[c]}): peak {pd:.0f} Jy/beam with all baselines, {pu:.0f} Jy/beam on {UVLO:.0f}-{UVHI:.0f} wavelengths, "
          f"{pm:.0f} Jy/beam in the model. Flux within 5°: {fd:.0f} Jy with all baselines, {fu:.0f} Jy on {UVLO:.0f}-{UVHI:.0f} wavelengths, "
          f"{fm:.0f} Jy in the model (data / model = {fu / fm:.3f}). The residual image scatters by {rms:.2f} Jy/beam (rms).")

# %% [markdown]
# ## B4. The Sun data used for self-calibration
#
# ### B4.1 Snapshots, one per minute
# The self-calibration does not use all the Sun data, but single time steps, one per minute.
# The image centre is moved to the Sun.
# The cell prints the chosen times and copies the snapshots into a new file for each channel.

# %%
tr_sc = one_chunk(get_timeranges(SUN_MS, 60, DT_SUN, quack_timestamps=QUACK, max_time_chunk=240), "self-cal")
print("The pipeline's self-calibration file has these time steps:", wt.describe_ms(f"{PIPE_W}/{SCNAME.format(c=C0)}.ms", "pipeline")["ntime"])
print(f"The self-calibration snapshots (CASA time ranges): {tr_sc}")
SC = {}
for c in CHANS:
    out = f"{WT}/{SCNAME.format(c=c)}.ms"
    shutil.rmtree(out, ignore_errors=True)
    t0 = time.time()
    mstransform(vis=SUN_MS, outputvis=out, spw=SPW_SUN[c], timerange=tr_sc, datacolumn="data",
                correlation="", timeaverage=True, timebin="2.0s", chanaverage=False, chanbin=1)
    initweights(vis=out, wtmode="ones", dowtsp=True)
    flagdata(vis=out, mode="clip", clipzeros=True, datacolumn="data", flagbackup=False)
    print(f"Channel {c} ({CH[c]}): copied the snapshots into a new file in {time.time() - t0:.0f} s. "
          f"The Sun's J2000 position at the middle of the data (RA and Dec, as text and in degrees): {radec_sun(out)}.")
    move_to_sun(out, ncpu=NCPU)
    SC[c] = out
    wt.describe_ms(out, f"This notebook's self-calibration file for channel {c} ({CH[c]})")

# %% [markdown]
# ### B4.2 Apply the Cen A tables to the Sun
# The Cen A bandpass, with the attenuation correction, and the cross-hand phase are applied to the snapshots.
# The plot shows the Sun on short baselines before (raw units) and after (janskys), and the ratio to the pipeline's file.

# %%
for c in CHANS:
    applycal(vis=SC[c], gaintable=[BATT[c], K[CHANS.index(c)]], gainfield=[], applymode="calflag",
             interp=["linear,linear", "linear,linear"], calwt=[False, False], flagbackup=False)
fig, ax = plt.subplots(1, 2, figsize=(11, 3.3))
for c in CHANS:
    f = wt.ms_summary(SC[c])["freq"]
    raw, cor = wt.stokes_i_short(SC[c], "DATA"), wt.stokes_i_short(SC[c], "CORRECTED_DATA")
    pipe = wt.stokes_i_short(f"{PIPE_W}/{SCNAME.format(c=c)}.ms", "CORRECTED_DATA")
    if len(pipe) != len(cor):                           # pipeline file has averaged channels: block-average ours
        nb = len(cor) // len(pipe)
        print(f"{CH[c]}: pipeline file has {len(pipe)} channels, ours {len(cor)}; comparing in blocks of {nb}")
        pipe = np.repeat(pipe, nb)[:len(cor)]
    sc = np.nanmedian(cor) / np.nanmedian(raw)
    ax[0].plot(f, raw * sc, "o--", color=COL[c], alpha=0.5, label=f"raw × {sc:.0f}, {CH[c]}")
    ax[0].plot(f, cor, "o-", color=COL[c], label="after the Cen A tables")
    ax[0].plot(f, pipe, "x", color="k", label="pipeline" if c == C0 else None)
    ax[1].plot(f, cor / pipe, "o-", color=COL[c], label=CH[c])
    n4 = len(cor) // 2
    flux[c]["Sun after Cen A cal (short baselines)"] = float(np.nanmedian(cor[n4 - 2:n4 + 2]))
ax[0].set_title("Sun, Stokes I amplitude (Jy), baselines 10-100 m"); ax[0].legend(fontsize=7); ax[1].set_title("This notebook / pipeline"); ax[1].legend(fontsize=7)
for a in ax:
    a.set_xlabel("frequency (MHz)")
plt.tight_layout()
print("\n".join(f"Channel {k} ({CH[k]}): after the Cen A tables the Sun has {flux[k]['Sun after Cen A cal (short baselines)'] / 1e3:.1f} kJy "
                f"on baselines of 10-100 m (median of the four middle fine channels)." for k in CHANS))

# %% [markdown]
# ## B5. Intensity self-calibration
# The gains are now improved with the Sun itself as the model, in rounds (document, A7 and B5); the cell prints the schedule.
#
# ### B5.1 Imaging settings
# The cell prints the imaging settings of each channel and the order of the rounds that the pipeline logged: phase only at first, then amplitude and phase, and deeper cleaning towards the end.

# %%
INT, UVR_SC, CMDS_INT, SCHED = {}, {}, {}, {}
for c in CHANS:
    d = f"{WT}/{SCNAME.format(c=c)}_selfcal_int"
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    INT[c] = f"{d}/intselfcal_{SCNAME.format(c=c)}.ms"
    split(vis=SC[c], outputvis=INT[c], datacolumn="corrected")
    UVR_SC[c] = get_selfcal_uvrange(INT[c])[2]
    log = f"{PIPE_W}/logs/selfcal_{SUN_OBS}_ch_{c}_int.log"
    CMDS_INT[c], SCHED[c] = wt.wsclean_commands(log), wt.selfcal_schedule(log)
    cell = calc_cellsize(INT[c], 3)
    print(f"Channel {c} ({CH[c]}): the PSF is {calc_psf(INT[c])}″ wide, a pixel is {cell}″, the field of view is "
          f"{calc_field_of_view(INT[c])}″, and the gains are solved on baselines {UVR_SC[c]} (CASA notation).")
    print(f"   The pipeline's wsclean command in round 0 began: {CMDS_INT[c][0][:160]} ...")
print(f"\nThe schedule of the self-calibration rounds, as the pipeline logged it for channel {C1} ({CH[C1]}):")
for r in SCHED[C1]:
    print(f"   Round {r['round']}: solve {'phase only' if r['calmode'] == 'p' else 'amplitude and phase'} (calmode {r['calmode']}), "
          f"clean down to {r['threshold']}σ" + ("; wsclean continues the previous round's clean (-continue)." if "-continue" in CMDS_INT[C1][r["round"]] else "."))

# %% [markdown]
# ### B5.2 Starting model and position of the Sun
# Self-calibration cannot tell where the Sun should be.
# P-AIRCARS therefore starts from a round blob at the Sun's optical position and shifts the data to match it.
# Cleaning is then allowed only inside a circle around the Sun (the mask).
# The plot compares the data with the starting blob.

# %%
MASK = {}
for c in CHANS:
    cl = make_qs_model(INT[c], clname=f"{WT}/qs_ch{c}.cl")
    delmod(vis=INT[c], otf=True, scr=True)
    ft(vis=INT[c], complist=cl, usescratch=True)
    g0 = INT[c].replace(".ms", "_selfcal_0.gcal")
    shutil.rmtree(g0, ignore_errors=True)
    gaincal(vis=INT[c], caltable=g0, uvrange="<100lambda", refant=REFANT, minsnr=3, solint="inf", solnorm=True, calmode="p")
    applycal(vis=INT[c], gaintable=[g0], interp=["linear"], applymode="calonly", calwt=[False])
    cmd = CMDS_INT[c][0]
    MASK[c] = create_circular_mask(INT[c], float(wt.wsclean_arg(cmd, "-scale").replace("asec", "")),
                                   int(wt.wsclean_arg(cmd, "-size")), mask_radius=50)
    want = wt.wsclean_arg(cmd, "-fits-mask").replace(PIPE_W, WT)
    if MASK[c] != want:
        shutil.copy(MASK[c], want); MASK[c] = want
fig, ax = plt.subplots(1, 2, figsize=(9, 4))
for i, c in enumerate(CHANS):
    lam = 299.792458 / wt.ms_summary(INT[c])["freq"].mean()
    wt.amp_vs_uv(ax[i], INT[c], "CORRECTED_DATA", wavelength=lam, color="0.5")
    wt.amp_vs_uv(ax[i], INT[c], "MODEL_DATA", wavelength=lam, color=COL[c])
    ax[i].set_title(f"{CH[c]}: data (grey) and Gaussian model (colour)")
plt.tight_layout()

# %% [markdown]
# ### B5.3 The self-calibration rounds
# Each round makes an image, uses its clean model to solve new gains, divides the gains by their median so that the total flux stays the same, applies them, and flags outliers.
# From round 4 on it also solves the bandpass (B6).
#
# The next cell runs all rounds for both channels and prints a line per round; this takes most of the notebook's run time.
# The cell after it shows the image of each round, the flux per round, and the final gains and bandpass.

# %%
def median_normalise(table_path):
    """selfcal_utils.py:1820-1834: divide each feed's gains by the median |g| of that feed."""
    from casatools import table as tbtool
    tb = tbtool(); tb.open(table_path); g = tb.getcol("CPARAM"); f = tb.getcol("FLAG"); tb.close()
    gn = g.copy(); g[f] = np.nan
    for i in range(g.shape[0]):           # casatools shape: (pol, chan, row)
        gn[i] = gn[i] / np.nanmedian(np.abs(g[i]))
    tb.open(table_path, nomodify=False); tb.putcol("CPARAM", gn); tb.flush(); tb.close()


def rflag_table(table_path):
    flagdata(vis=table_path, mode="rflag", datacolumn="CPARAM", timedevscale=5.0, freqdevscale=5.0, flagbackup=False)


def int_round(c, r):
    ms, sch = INT[c], SCHED[c][r]
    cmd = CMDS_INT[c][r].replace(PIPE_W, WT)
    if "-continue" not in cmd:
        delmod(vis=ms, otf=True, scr=True)
    assert run_wsclean(cmd, "paircarswsclean") == 0, "wsclean failed"
    prefix = wt.wsclean_arg(cmd, "-name")
    img = f"{prefix}-image.fits" if os.path.exists(f"{prefix}-image.fits") else wt.latest(prefix + "*image.fits")
    keep = ms.replace(".ms", f"_selfcal_{r}_I_image.fits"); shutil.copy(img, keep)
    # selfcal_utils.py:1667: AFTER imaging, put back the flags saved before the previous round's uv-domain
    # flagging (only in rounds that flag, r >= 4), then delete that saved version in any case.
    for k, v in flagmanager(vis=ms, mode="list").items():
        if k != "MS" and "selfcal" in v["name"]:
            if r >= 4:
                flagmanager(vis=ms, mode="restore", versionname=v["name"])
            flagmanager(vis=ms, mode="delete", versionname=v["name"])
    gt = ms.replace(".ms", f"_selfcal_{r}.gcal"); shutil.rmtree(gt, ignore_errors=True)
    gaincal(vis=ms, caltable=gt, uvrange=UVR_SC[c], refant=REFANT, minsnr=3, calmode=sch["calmode"], solint="60s", solnorm=True)
    rflag_table(gt); median_normalise(gt)
    tables, interp = [gt], ["linear"]
    if sch["calmode"] == "ap":
        bt = ms.replace(".ms", f"_selfcal_{r}.bcal"); shutil.rmtree(bt, ignore_errors=True)
        bandpass(vis=ms, caltable=bt, uvrange=UVR_SC[c], refant=REFANT, minsnr=3, solint="inf", interp=interp,
                 gaintable=[gt], solnorm=True)
        rflag_table(bt); median_normalise(bt)
        tables.append(bt); interp.append("linear,linear")
    applycal(vis=ms, gaintable=tables, interp=interp, applymode="calonly", calwt=[False] * len(tables), flagbackup=False)
    flagdata(vis=ms, mode="clip", clipzeros=True, datacolumn="corrected", flagbackup=False)
    if r >= 4:                         # selfcal_utils.py:2095: back up, then flag the residual in the uv domain
        flagmanager(vis=ms, mode="save", versionname=f"selfcal_{r}")
        do_uvsub_flag(ms, threshold_list=[10, 7, 5], mem=8)   # as the pipeline (mem given; with the default -1 P-AIRCARS crashes, nchunk unset)
    return keep, tables


INT_IMG, INT_TAB = {c: [] for c in CHANS}, {}
for c in CHANS:
    for r in range(len(SCHED[c])):
        t0 = time.time()
        im, INT_TAB[c] = int_round(c, r)
        INT_IMG[c].append(im)
        st = wt.image_stats(im)
        pst = wt.image_stats(f"{PIPE_W}/{SCNAME.format(c=c)}_selfcal_int/intselfcal_{SCNAME.format(c=c)}_selfcal_{r}_I_image.fits")
        print(f"Channel {c} ({CH[c]}), round {r} (calmode {SCHED[c][r]['calmode']}, clean to {SCHED[c][r]['threshold']}σ): "
              f"flux within 2 solar radii {st['flux'] / 1e3:.2f} kJy (pipeline {pst['flux'] / 1e3:.2f} kJy), "
              f"peak {st['peak']:.0f} Jy/beam (pipeline {pst['peak']:.0f} Jy/beam). This round took {time.time() - t0:.0f} s.")
    flux[c]["after intensity self-cal (image, 4 min)"] = wt.image_stats(INT_IMG[c][-1])["flux"]

# %%
fig, ax = plt.subplots(2, 5, figsize=(17, 7))
for i, c in enumerate(CHANS):
    vm = 1.05 * wt.image_stats(INT_IMG[c][-1])["peak"]
    nr = len(INT_IMG[c]); pick = sorted(set([0, min(3, nr - 1), min(4, nr - 1), min(6, nr - 1), nr - 1]))
    for j, r in enumerate(pick):
        wt.show_image(ax[i, j], INT_IMG[c][r], vmin=0, vmax=vm, title=f"{CH[c]}, round {r}")
plt.tight_layout()
fig, ax = plt.subplots(1, 3, figsize=(15, 3.3))
for c in CHANS:
    ax[0].plot([wt.image_stats(f)["flux"] / 1e3 for f in INT_IMG[c]], "o-", color=COL[c], label=CH[c])
    g = wt.read_cal(INT_TAB[c][0]); b = wt.read_cal(INT_TAB[c][1])
    ax[1].hist(np.abs(g["g"]).ravel(), np.linspace(0.5, 1.5, 60), histtype="step", color=COL[c], label=CH[c])
    ax[2].plot(b["freq"], np.nanmedian(np.abs(b["g"]), axis=(0, 2)), "o-", color=COL[c])
ax[0].set_title("Flux within 2 solar radii, per round (kJy)"); ax[0].legend(); ax[0].set_xlabel("round")
ax[1].set_title("Gain amplitudes of the last round\n(divided by their median)"); ax[1].legend()
ax[2].set_title("Median bandpass amplitude of the last round"); ax[2].set_xlabel("frequency (MHz)")
plt.tight_layout()
print(f"After the intensity self-calibration, the flux at {CH[C1]} divided by the flux at {CH[C0]} is "
      f"{flux[C1]['after intensity self-cal (image, 4 min)'] / flux[C0]['after intensity self-cal (image, 4 min)']:.3f}.")

# %% [markdown]
# ## B7. Polarisation self-calibration
# This step aims to make Q, U and V correct, using the fact that the quiet Sun is almost unpolarised.
# The notebook redoes round 0 in full and shows rounds 1–7 from the pipeline's files.

# %% [markdown]
# ### B7.1 Images, beam and leakage
# wsclean images I, Q, U and V. The images are divided by the primary beam.
# On the solar disc, the median of Q/I, U/I and V/I is taken as leakage and removed, which leaves a model that is almost pure Stokes I.
# The cells print the measured leakage and show the four images and the model.

# %%
POL, CMDS_POL, QC_POL = {}, {}, {}
for c in CHANS:
    d = f"{WT}/{SCNAME.format(c=c)}_selfcal_pol"
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    POL[c] = f"{d}/polselfcal_intselfcal_{SCNAME.format(c=c)}.ms"
    split(vis=INT[c], outputvis=POL[c], datacolumn="corrected")
    log = f"{PIPE_W}/logs/selfcal_{SUN_OBS}_ch_{c}_pol.log"
    CMDS_POL[c] = wt.wsclean_commands(log)
    QC_POL[c] = [l.split("INFO - ")[1].strip() for l in open(log) if "INFO - goquartical" in l]
    m0 = create_circular_mask(POL[c], float(wt.wsclean_arg(CMDS_POL[c][0], "-scale").replace("asec", "")),
                              int(wt.wsclean_arg(CMDS_POL[c][0], "-size")), mask_radius=50)
    want = wt.wsclean_arg(CMDS_POL[c][0], "-fits-mask").replace(PIPE_W, WT)
    if m0 != want:
        shutil.copy(m0, want)
    print(f"Channel {c} ({CH[c]}), polarisation round 0.\n   The pipeline's imaging command began: {CMDS_POL[c][0][:200]} ..."
          f"\n   Its QuartiCal solve command began: {QC_POL[c][0][:200]} ...")

# %%
LEAK, CUBES = {}, {}
for c in CHANS:
    cmd = CMDS_POL[c][0].replace(PIPE_W, WT)
    delmod(vis=POL[c], otf=True, scr=True)
    assert run_wsclean(cmd, "paircarswsclean") == 0
    prefix = wt.wsclean_arg(cmd, "-name")
    ims = {s: sorted(glob.glob(f"{prefix}*-{s}-image.fits"))[-1] for s in "IQUV"}
    mods = {s: sorted(glob.glob(f"{prefix}*-{s}-model.fits"))[-1] for s in "IQUV"}
    img = make_stokes_wsclean_imagecube([ims[s] for s in "IQUV"], f"{prefix}-IQUV-image.fits")
    mod = make_stokes_wsclean_imagecube([mods[s] for s in "IQUV"], f"{prefix}-IQUV-model.fits")
    freq = fits.getheader(img)["CRVAL3"]; pbfile = f"freq_{freq}_pb.npy"
    pbc = {}
    for k, f in (("img", img), ("mod", mod)):          # step 2: primary-beam correction
        pbc[k] = f.replace(".fits", "_pbcor.fits")
        subprocess.run(["run-mwa-singlepbcor", f, SUN_META, pbc[k], "--interpolated", "--num_threads", str(NCPU),
                        "--pb_jones_file", pbfile] + ([] if os.path.exists(pbfile) else ["--save_pb"]), check=False)
    LEAK[c] = calc_leakage(pbc["img"], threshold=10.0)  # step 3
    print(f"Channel {c} ({CH[c]}): the leakage of I into Q, U and V is {np.round(100 * np.array(LEAK[c][:3]), 2)} % "
          f"(uncertainties {np.round(100 * np.array(LEAK[c][3:]), 2)} %).")
    lc_img, lc_mod = correct_leakage(pbc["img"], modelname=pbc["mod"], q_leakage=LEAK[c][0], u_leakage=LEAK[c][1],
                                     v_leakage=LEAK[c][2], q_err=LEAK[c][3], u_err=LEAK[c][4], v_err=LEAK[c][5], threshold=10.0)
    fin = {}
    for k, f, orig in (("img", lc_img, img), ("mod", lc_mod, mod)):   # step 4: beam back
        fin[k] = orig.replace(".fits", "_pbuncor.fits")
        subprocess.run(["run-mwa-singlepbcor", f, SUN_META, fin[k], "--interpolated", "--num_threads", str(NCPU),
                        "--pb_jones_file", pbfile, "--restore"], check=False)
    md = np.nan_to_num(fits.getdata(fin["mod"]), nan=0.0, posinf=0.0, neginf=0.0)
    for i, s in enumerate("IQUV"):
        h = fits.getheader(mods[s]); d = fits.getdata(mods[s]); d[0, 0] = md[i, 0]
        fits.writeto(mods[s], d, h, overwrite=True)
    CUBES[c] = dict(img=img, pbcor=pbc["img"], leakcor=lc_img, model=mod, model_final=fin["mod"])
    pred = " ".join(a for a in cmd.split() if a != "-continue")
    delmod(vis=POL[c], otf=True, scr=True)
    assert run_wsclean(pred.replace(" " + POL[c], f" -predict {POL[c]}") if "-predict" not in pred else pred, "paircarswsclean") == 0

# %%
fig, ax = plt.subplots(2, 6, figsize=(19, 6.5))
for i, c in enumerate(CHANS):
    cu = CUBES[c]
    pk = wt.image_stats(cu["img"], 0)["peak"]; vq = 0.03 * pk
    wt.show_image(ax[i, 0], cu["img"], 0, vmin=0, vmax=1.05 * pk, title=f"{CH[c]}, Stokes I (round 0)")
    for j, (k, s) in enumerate(((cu["img"], 1), (cu["img"], 3), (cu["pbcor"], 1), (cu["leakcor"], 1))):
        wt.show_image(ax[i, j + 1], k, s, vmin=-vq, vmax=vq, cmap="coolwarm",
                      title=["Stokes Q", "Stokes V", "Q, corrected for the beam", "Q, corrected for leakage"][j])
    wt.show_image(ax[i, 5], cu["model_final"], 0, cmap="jet", title="Model of Stokes I used for the\nmodel visibilities (-predict)")
plt.tight_layout()

# %% [markdown]
# ### B7.2 The solve and the rescaling
# QuartiCal solves a full 2 × 2 matrix per tile and fine channel. Bad solutions are removed, and the table is rescaled.
# The rescaling makes the gains right on average, but leaves their typical size below 1, and the more so the more they scatter.
# Dividing the data by gains below 1 makes the Sun brighter (document, B7.2).
#
#
# The cell prints the median gain after each stage and the change in flux when the table is applied.
# The plot shows the gain amplitudes at each stage.

# %%
J = {c: {} for c in CHANS}
for c in CHANS:
    solve = QC_POL[c][0].replace(PIPE_W, WT)
    apply_ = QC_POL[c][1].replace(PIPE_W, WT)
    dcal = [a.split("=", 1)[1] for a in solve.split() if a.startswith("output.gain_directory=")][0]
    shutil.rmtree(dcal, ignore_errors=True)
    assert run_quartical(solve, "paircarsquartical") == 0
    # copies get names that do not start with the table name: quartical_matrix_normalize runs `rm -rf <table>*`
    RAW, FLG = dcal.replace(".dcal", "_raw.dcal"), dcal.replace(".dcal", "_flagged.dcal")
    shutil.rmtree(RAW, ignore_errors=True); shutil.copytree(dcal, RAW)
    J[c]["raw"] = wt.read_dcal(dcal)
    dcal = flag_quartical_table(dcal)
    J[c]["flagged"] = wt.read_dcal(dcal)
    shutil.rmtree(FLG, ignore_errors=True); shutil.copytree(dcal, FLG)
    dcal = quartical_matrix_normalize(dcal, True)
    J[c]["normalised"] = wt.read_dcal(dcal)
    J[c]["pipeline"] = wt.read_dcal(f"{PIPE_W}/{SCNAME.format(c=c)}_selfcal_pol/polselfcal_intselfcal_{SCNAME.format(c=c)}_selfcal_0.dcal")
    before = wt.xx_yy_short(POL[c], "DATA")
    assert run_quartical(apply_, "paircarsquartical") == 0
    after = wt.xx_yy_short(POL[c], "CORRECTED_DATA")
    J[c]["data_xx_yy"], J[c]["corr_xx_yy"] = before, after
    for k in ("raw", "flagged", "normalised", "pipeline"):
        g = J[c][k]
        print(f"Channel {c} ({CH[c]}), table {k}: median gain amplitude {np.nanmedian(np.abs(g[..., 0, 0])):.3f} (X feed) and "
              f"{np.nanmedian(np.abs(g[..., 1, 1])):.3f} (Y feed); median off-diagonal amplitude {np.nanmedian(np.abs(g[..., 0, 1])):.3f}; "
              f"applying it would multiply XX and YY by {np.round(wt.flux_factor(g), 3)}.")
    print(f"Channel {c} ({CH[c]}): real part of the visibilities on baselines of 10-100 m, before the apply XX {before[0]:.0f} Jy "
          f"and YY {before[1]:.0f} Jy, after it XX {after[0]:.0f} Jy and YY {after[1]:.0f} Jy "
          f"(XX × {after[0] / before[0]:.3f}, YY × {after[1] / before[1]:.3f}).\n")

# %%
fig, ax = plt.subplots(1, 4, figsize=(18, 3.6))
bins = np.linspace(0, 1.8, 73)
for i, k in enumerate(("raw", "flagged", "normalised")):
    for c in CHANS:
        ax[i].hist(np.abs(J[c][k][..., 0, 0]).ravel(), bins, histtype="step", color=COL[c], lw=1.6, label=f"{CH[c]}, X feed |g_xx|")
        ax[i].hist(np.abs(J[c][k][..., 1, 1]).ravel(), bins, histtype="step", color=COL[c], ls="--", label="Y feed |g_yy|")
    ax[i].axvline(1, color="k", lw=0.7); ax[i].set_title(f"Gain amplitudes of the D table, {k}"); ax[i].legend(fontsize=7)
for c in CHANS:
    ax[3].bar(np.arange(2) + (0.2 if c == C1 else -0.2), np.array(J[c]["corr_xx_yy"]) / np.array(J[c]["data_xx_yy"]),
              0.4, color=COL[c], label=CH[c])
ax[3].set_xticks([0, 1], ["XX", "YY"]); ax[3].axhline(1, color="k", lw=0.7); ax[3].set_title("Corrected / uncorrected data,\nbaselines 10-100 m")
ax[3].legend()
plt.tight_layout()

# %% [markdown]
# ### B7.3 An experiment: rescale by the median instead
# This is not part of P-AIRCARS.
# The same table is applied after dividing each feed's gains by their median, as the intensity self-calibration does.
# If the rescaling causes the brightening, the flux should now stay the same.

# %%
def normalise_keep_median(src, dst):
    """quartical_matrix_normalize, followed by dividing g_xx and g_yy by their median amplitude."""
    import dask
    from daskms.experimental.zarr import xds_from_zarr, xds_to_zarr
    shutil.rmtree(dst, ignore_errors=True); shutil.copytree(src, dst)
    dst = quartical_matrix_normalize(dst, True)
    x = [xx.load() for xx in xds_from_zarr(f"{dst}::D")]   # into memory before the table is rewritten
    g = x[0].gains.values.copy()
    fl = x[0].gain_flags.values.astype(bool)
    for k in (0, 3):
        a = np.abs(g[..., k]); a[fl] = np.nan
        g[..., k] = g[..., k] / np.nanmedian(a)
    x[0] = x[0].assign(gains=(x[0].gains.dims, g))
    shutil.rmtree(dst); dask.compute(xds_to_zarr(x, f"{dst}::D"), scheduler="single-threaded")
    return dst


for c in CHANS:
    solve = QC_POL[c][0].replace(PIPE_W, WT)
    dcal = [a.split("=", 1)[1] for a in solve.split() if a.startswith("output.gain_directory=")][0]
    alt = normalise_keep_median(dcal.replace(".dcal", "_flagged.dcal"), dcal.replace(".dcal", "_keepmedian.dcal"))
    apply_ = " ".join(f"D.load_from={alt}/D" if a.startswith("D.load_from=") else a for a in QC_POL[c][1].replace(PIPE_W, WT).split())
    assert run_quartical(apply_, "paircarsquartical") == 0
    a = wt.xx_yy_short(POL[c], "CORRECTED_DATA")
    print(f"Channel {c} ({CH[c]}): with the normalisation that keeps the median gain at 1, the apply multiplies XX by "
          f"{a[0] / J[c]['data_xx_yy'][0]:.3f} and YY by {a[1] / J[c]['data_xx_yy'][1]:.3f} (baselines 10-100 m).")
    # put the P-AIRCARS correction back for the rest of the notebook
    assert run_quartical(QC_POL[c][1].replace(PIPE_W, WT), "paircarsquartical") == 0

# %% [markdown]
# ### B7.4 Rounds 1–7
# These rounds are not redone here; the plot shows them from the pipeline's files.
# Left: the flux of each round.
# Right: the measured leakage, which goes to zero.

# %%
fig, ax = plt.subplots(1, 2, figsize=(11, 3.3))
for c in CHANS:
    fl = []
    for r in range(8):
        f = f"{PIPE_W}/{SCNAME.format(c=c)}_selfcal_pol/polselfcal_intselfcal_{SCNAME.format(c=c)}_selfcal_{r}_IQUV_image.fits"
        if os.path.exists(f):
            fl.append(wt.image_stats(f, 0)["flux"] / 1e3)
    ax[0].plot(fl, "o-", color=COL[c], label=CH[c])
    lk = np.load(glob.glob(f"{PIPE_W}/{SCNAME.format(c=c)}_selfcal_pol/*_selfcal_7.leakage.npy")[0], allow_pickle=True)[1]
    ax[1].plot([100 * lk[r][0] for r in sorted(lk)], "o-", color=COL[c], label=f"Q {CH[c]}")
    ax[1].plot([100 * lk[r][1] for r in sorted(lk)], "s--", color=COL[c], alpha=0.5, label="U")
ax[0].set_title("Pipeline: Stokes I flux in each polarisation round (kJy)"); ax[0].set_xlabel("round"); ax[0].legend()
ax[1].set_title("Pipeline: measured leakage in each round (%)"); ax[1].set_xlabel("round"); ax[1].legend(fontsize=7)
plt.tight_layout()
for c in CHANS:
    flux[c]["after polarisation self-cal round 0 (short baselines, XX)"] = J[c]["corr_xx_yy"][0]

# %% [markdown]
# ## B8. The final 10 s image
# All tables are applied to the whole observation, and 10 s images are made per channel, as in the pipeline.
#
# ### B8.1 Select the data
# The observation without its ends is copied into a new file, averaged to 2 s, and the image centre is moved to the Sun.

# %%
tr_tg = one_chunk(get_timeranges(SUN_MS, -1, -1, quack_timestamps=QUACK, max_time_chunk=240), "target")
print(f"The data of the final image (CASA time range): {tr_tg}")
TG = {}
for c in CHANS:
    out = f"{WT}/{TGNAME.format(c=c)}.ms"
    shutil.rmtree(out, ignore_errors=True)
    mstransform(vis=SUN_MS, outputvis=out, spw=SPW_SUN[c], timerange=tr_tg, datacolumn="data",
                correlation="", timeaverage=True, timebin="2.0s", chanaverage=False, chanbin=1)
    initweights(vis=out, wtmode="ones", dowtsp=True)
    flagdata(vis=out, mode="clip", clipzeros=True, datacolumn="data", flagbackup=False)
    move_to_sun(out, ncpu=NCPU)
    TG[c] = out
    wt.describe_ms(out, f"The data of the final image, channel {c} ({CH[c]})")

# %% [markdown]
# ### B8.2 Apply the calibration
# Three sets of tables are applied in turn: Cen A (B3), the intensity self-calibration (B5), and the polarisation table (B7).
# The notebook uses the pipeline's polarisation table, because it redid only round 0.
# It also keeps the data before the polarisation table, to make the same image without it.

# %%
SCB = [INT_TAB[c][1] for c in CHANS]
interpolate_bpass(SCB, overwrite=True)
TG2, TG_NOPOL = {}, {}
for c in CHANS:
    applycal(vis=TG[c], gaintable=[BATT[c], K[CHANS.index(c)]], gainfield=[], applymode="calflag",
             interp=["linear,linear", "linear,linear"], calwt=[False, False], flagbackup=False)
    TG2[c] = TG[c].replace(".ms", "_basiccal.ms")
    shutil.rmtree(TG2[c], ignore_errors=True)
    split(vis=TG[c], outputvis=TG2[c], datacolumn="corrected")
    applycal(vis=TG2[c], gaintable=INT_TAB[c], interp=["linear,linear"], applymode="calonly", calwt=[False, False])
    TG_NOPOL[c] = TG2[c].replace(".ms", "_nopol.ms")
    shutil.rmtree(TG_NOPOL[c], ignore_errors=True); shutil.copytree(TG2[c], TG_NOPOL[c])
    dfin = f"{PIPE_O}/{SUN_OBS}_target/caltables/selfcal_{SUN_OBS}_ch_{c}.dcal"
    qc = ("goquartical input_ms.path={ms} input_ms.data_column=CORRECTED_DATA output.log_to_terminal=True "
          "output.log_directory={d}/qc_apply_ch{c}.log output.gain_directory={d}/qc_apply_ch{c}_temp.dcal "
          "output.overwrite=True output.products=[corrected_data] output.columns=[CORRECTED_DATA] output.flags=True "
          "solver.terms=[D] solver.iter_recipe=[0] solver.propagate_flags=True solver.threads={n} dask.threads=1 "
          "dask.scheduler=threads D.type=complex D.load_from={dc}/D").format(ms=TG2[c], d=WT, c=c, n=NCPU, dc=dfin)
    assert run_quartical(qc, "paircarsquartical") == 0
    for name, ms in (("Cen A cal", TG2[c]), ("+ self-cal, no D", TG_NOPOL[c]), ("+ D (final)", TG2[c])):
        col = "DATA" if name == "Cen A cal" else "CORRECTED_DATA"
        print(f"Channel {c} ({CH[c]}), {({'Cen A cal': 'after the Cen A tables', '+ self-cal, no D': 'after the self-calibration tables, without D', '+ D (final)': 'after the D table as well (final)'})[name]}: Stokes I amplitude on baselines of 10-100 m "
              f"{np.nanmedian(wt.stokes_i_short(ms, col)) / 1e3:.1f} kJy (median over fine channels)")

# %% [markdown]
# ### B8.3 Mark bad data (flagging)
# As for Cen A: broken tiles (again only partly), the ends, zeros, and outliers.
# The cell prints how much of the data is flagged.

# %%
from paircars.utils.uvflagger import flagger
for c in CHANS:
    for ms in (TG2[c], TG_NOPOL[c]):
        flag_badants(ms, get_mwa_bad_ants(SUN_META).split(","))
        flagdata(vis=ms, mode="quack", quackmode="beg", quackinterval=4.0, flagbackup=False)
        flagdata(vis=ms, mode="quack", quackmode="endb", quackinterval=4.0, flagbackup=False)
        flagdata(vis=ms, mode="clip", clipzeros=True, datacolumn="corrected", autocorr=False, flagbackup=False)
        for thr in (20, 15, 10):
            flagger(ms, "corrected", threshold=thr, n_threads=NCPU, num_bins=50, flagbackup=False, absmem=8)   # mem as the pipeline (default -1 crashes)
    print(f"Channel {c} ({CH[c]}): {100 * wt.ms_summary(TG2[c])['flag_chan'].mean():.1f} % of the data of the final image are flagged.")

# %% [markdown]
# ### B8.4 Make the image
# wsclean images the data with the pipeline's command, with and without the polarisation table.
# The cell prints the peak and the flux of each image and compares them with the pipeline's image.

# %%
FINAL = {}
for c in CHANS:
    pcmd = wt.wsclean_commands(f"{PIPE_W}/logs/imaging_{SUN_OBS}_ch_{c}.log")[0]
    pms = pcmd.split()[-1]
    FINAL[c] = {}
    for tag, ms in (("final", TG2[c]), ("no D", TG_NOPOL[c])):
        name = f"{WT}/imaging_ch{c}_{tag.replace(' ', '')}"
        cmd = " ".join(f"{name}" if i > 0 and pcmd.split()[i - 1] == "-name" else a for i, a in enumerate(pcmd.split()[:-1])) + " " + ms
        assert run_wsclean(cmd, "paircarswsclean") == 0
        FINAL[c][tag] = make_stokes_wsclean_imagecube(sorted(glob.glob(f"{name}*-[IQUV]-image.fits")), f"{name}-IQUV.fits")
        st = wt.image_stats(FINAL[c][tag])
        print(f"Channel {c} ({CH[c]}), image {'with' if tag == 'final' else 'without'} the D correction: peak {st['peak']:.0f} Jy/beam, "
              f"flux within 2 solar radii {st['flux'] / 1e3:.2f} kJy, restoring beam {st['bmaj']:.0f}″ × {st['bmin']:.0f}″.")
    pimgs = sorted(glob.glob(f"{PIPE_O}/{SUN_OBS}_target/imagedir_*_qs/images/*.fits"))
    pimg = min(pimgs, key=lambda p: abs(fits.getheader(p)["CRVAL3"] / 1e6 - float(CH[c].split()[0])))
    print(f"   The pipeline's image: peak {wt.image_stats(pimg)['peak']:.0f} Jy/beam, flux within 2 solar radii {wt.image_stats(pimg)['flux'] / 1e3:.2f} kJy.")
    flux[c]["final 10 s image"] = wt.image_stats(FINAL[c]["final"])["flux"]
    flux[c]["final 10 s image, without the D correction"] = wt.image_stats(FINAL[c]["no D"])["flux"]

# %% [markdown]
# ### B8.5 Correct for the primary beam
# The image is divided by the sensitivity of the tiles in the direction of the Sun, (the cell prints the factor).
# The cell prints the peak before and after.

# %%
from paircars.pipeline.single_image_mwapbcor import get_pbcor_image
from paircars.utils.mwa_ploting_utils import save_in_hpc
HPC = {}
for c in CHANS:
    out = FINAL[c]["final"].replace(".fits", "_pbcor.fits")
    get_pbcor_image(FINAL[c]["final"], out, SUN_META, MWA_PB_file=f"{DATADIR}/mwa_full_embedded_element_pattern.h5",
                    sweet_spot_file=f"{DATADIR}/MWA_sweet_spots.npy",
                    leakage_file=f"{PIPE_O}/{SUN_OBS}_target/caltables/selfcal_{SUN_OBS}_ch_{c}.leakage",
                    interpolated=True, nthreads=NCPU)
    FINAL[c]["pbcor"] = out
    a, b = wt.image_stats(FINAL[c]["final"]), wt.image_stats(out)
    print(f"Channel {c} ({CH[c]}): the peak goes from {a['peak']:.0f} Jy/beam to {b['peak']:.0f} Jy/beam with the beam correction, "
          f"so the beam gain at the peak is about {a['peak'] / b['peak']:.3f}.")
    flux[c]["beam-corrected"] = b["flux"]
    os.makedirs(f"{WT}/hpc", exist_ok=True)
    HPC[c] = save_in_hpc(out, outdir=f"{WT}/hpc")   # B8.6: helioprojective, solar north up

# %% [markdown]
# ### B8.6 Solar coordinates
# The image is converted to arcseconds from the Sun's centre and rotated so that solar north is up.
# The figure shows, for both channels: without the polarisation table, with it, corrected for the beam, and in solar coordinates.

# %%
fig, ax = plt.subplots(2, 4, figsize=(15, 7.2))
for i, c in enumerate(CHANS):
    vm = 1.05 * wt.image_stats(FINAL[c]["pbcor"])["peak"]
    wt.show_image(ax[i, 0], FINAL[c]["no D"], 0, vmin=0, vmax=vm, title=f"{CH[c]}, without the D correction")
    wt.show_image(ax[i, 1], FINAL[c]["final"], 0, vmin=0, vmax=vm, title="With the D correction (as the pipeline)")
    wt.show_image(ax[i, 2], FINAL[c]["pbcor"], 0, vmin=0, vmax=vm, title="Corrected for the primary beam")
    d, h = wt.load_image(HPC[c], 0)
    if str(h.get("BUNIT", "")).strip().upper() == "K":   # brightness temperature: the agreed scale, jet 0-1.6 MK
        im3 = ax[i, 3].imshow(d / 1e6, origin="lower", cmap="jet", vmin=0, vmax=1.6)
        plt.colorbar(im3, ax=ax[i, 3], label="million K")
    else:
        ax[i, 3].imshow(d, origin="lower", cmap="jet", vmin=0, vmax=vm)
    ax[i, 3].set_title(f"Helioprojective map (axes in pixels, {h.get('BUNIT', '?')})")
plt.tight_layout()

# %% [markdown]
# ## B9. Summary
# The table gives the Sun's flux at both frequencies after every step, and their ratio, which should stay close to 1.

# %%
rows = list(flux[C0])
print(f"{'step':58s} {CH[C0] + ' (Jy)':>15s} {CH[C1] + ' (Jy)':>15s} {'ratio':>14s}")
for k in rows:
    a, b = flux[C0][k], flux[C1].get(k, np.nan)
    print(f"{k:58s} {a:15.0f} {b:15.0f} {b / a:14.3f}")
fig, ax = plt.subplots(figsize=(10, 3.5))
ax.plot([flux[C1][k] / flux[C0][k] for k in rows], "ko-")
ax.axhline(1, color="0.5", lw=0.7); ax.set_xticks(range(len(rows)), [k[:30] for k in rows], rotation=30, ha="right")
ax.set_ylabel(f"flux at {CH[C1]} / flux at {CH[C0]}"); plt.tight_layout()
