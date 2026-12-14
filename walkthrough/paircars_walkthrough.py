# %% [markdown]
# # P-AIRCARS calibration, step by step
#
# **4 December 2015, quiet Sun, MWA coarse channels 76 and 77 (97.28 and 98.56 MHz).**
# Sun: obsid 1133236216 (03:50–03:54:52 UT). Calibrator: Cen A, obsid 1133236576 (03:55:59 UT, 112 s).
#
# This notebook redoes every step that P-AIRCARS 3.0.7 (upstream git `fd52fd4ce`, env `paircars_up_env`)
# performs, one at a time, with the same CASA, wsclean, hyperdrive and QuartiCal calls and the same
# parameters. After each step it plots what changed and compares the result with the intermediate
# products the pipeline kept in the run `1133236216_ch76-77_keep` (11 Dec 2026, `--keep_backup
# --keep_calibrated_ms`, Cen A interference flagged).
#
# The two channels are carried side by side because they show the problem found on 11 Dec: they agree
# after the Cen A calibration and the intensity self-calibration, and the polarisation self-calibration
# then raises 98.56 MHz by ×1.39 and 97.28 MHz by ×1.10 (B7).
#
# **Numbering.** The sections carry the numbers of the written walkthrough
# (`docs/paircars-walkthrough-dec4.md`, Part B): B3.4 here is B3.4 there. B1 and B6 have no cell of their own
# (B6 runs inside B5.3).
#
# **Where to run it.** On this Mac: `walkthrough/mac/jupyter.sh` (P-AIRCARS in the Colima container,
# env `paircars_nb`, the calculon P-AIRCARS commit `fd52fd4ce`, data copied to
# `P-AIRCARS-data/walkthrough/paircars`). On calculon: `sbatch ~/mwa/walkthrough/jupyter_calculon.sbatch`.
# Kernel *P-AIRCARS walkthrough (paircars_nb)* in both. The inputs are only read; everything new is
# written to `<P>/walkthrough/`.
#
# | Part | What | P-AIRCARS code |
# |---|---|---|
# | 1 | The raw data and the metafits | `master_flow.py` |
# | 2 | Cen A: split, flag, sky model, bandpass ×2, cross-hand phase, interpolation, attenuation | `flows.py` basic-cal subflow, `basic_cal.py`, `import_model.py`, `crossphasecal.py` |
# | 3 | Sun: the self-cal snapshots, apply the Cen A tables | `do_target_split.py`, `do_apply_basiccal.py` |
# | 4 | Intensity self-calibration, 10 rounds | `do_selfcal.py`, `selfcal_utils.py` |
# | 5 | Polarisation self-calibration, round 0 in full, the flux change | `selfcal_utils.py`, `calibration.py:977` |
# | 6 | The 10 s target data: split, apply, flag, image, beam, helioprojective | `do_apply_selfcal.py`, `flagging.py`, `do_imaging.py`, `single_image_mwapbcor.py`, `make_data_products.py` |
# | 7 | Summary: the flux of both channels after every step | |
#
# Line numbers refer to the P-AIRCARS source on calculon, `~/paircars/P-AIRCARS-upstream/paircars/`.
# "Not confirmed" marks what the code reading suggests but this notebook does not test.

# %%
%load_ext autoreload
%autoreload 2
# ^ reloads wt.py and wt_figs.py automatically when they change: no kernel restart needed for those.
import glob, os, shutil, subprocess, sys, time
import numpy as np
import matplotlib.pyplot as plt
from astropy.io import fits
from matplotlib_inline.backend_inline import set_matplotlib_formats
set_matplotlib_formats("svg")                 # vector plots: text stays sharp when zoomed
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

# calculon: /scratch/andre_csillaghy/paircars.  Mac (Colima container): /data/walkthrough/paircars,
# set by walkthrough/mac/jupyter.sh through PAIRCARS_P. Same layout below it.
P = os.environ.get("PAIRCARS_P", "/scratch/andre_csillaghy/paircars")
SUN_MS = f"{P}/data/1133236216_ch76-77/1133236216_ch76-77.ms"          # Sun, 0.5 s, 160 kHz, 16 channels (read only)
SUN_META = f"{P}/data/1133236216_ch76-77/1133236216.metafits"
CAL_SRC = f"{P}/data/1133236576_ch76-77_rfiflag/1133236576_ch76-77.ms"   # Cen A, interference channels flagged (read only)
CAL_META = f"{P}/data/1133236576_ch76-77_rfiflag/1133236576.metafits"
DATADIR = basic_utils.get_datadir()                                      # GGSM.txt, FEE beam files, sweet spots
PIPE_W = glob.glob(f"{P}/work/1133236216_ch76-77_keep/20151204/*_target")[0]   # pipeline intermediates
PIPE_O = f"{P}/out/1133236216_ch76-77_keep/20151204"                            # pipeline products
WT = f"{P}/walkthrough/1133236216_ch76-77"                                     # this notebook's work
os.makedirs(WT, exist_ok=True)
os.chdir(WT)   # udocker containers (wsclean, hyperdrive, QuartiCal) and the beam caches use the working directory
NCPU = int(os.environ.get("SLURM_CPUS_PER_TASK", 4))
CHANS = (76, 77)
SPW = {76: "0:1~6", 77: "0:9~14"}   # see B3.1
CALNAME = "calibrator_1133236576_ch_{c}_t_20151204035639_20151204035711"
SCNAME = "selfcal_1133236216_ch_{c}_t_20151204035005_20151204035405"
TGNAME = "target_1133236216_ch_{c}_t_20151204035005_20151204035447"
flux = {c: {} for c in CHANS}       # B9: flux after every step
print("data dir:", DATADIR, "\npipeline work dir:", PIPE_W, "\nnotebook work dir:", WT)

# %% [markdown]
# ## B2. The raw data
#
# ### B2.1 The metafits files
# Two numbers in the metafits set the absolute flux scale later:
# * `ATTEN_DB`, the receiver attenuation. The Sun is observed with more attenuation than Cen A so the
#   receivers do not saturate. P-AIRCARS undoes the difference with a single factor (B3.6).
# * The flagged tiles (`TILEDATA`, `Flag == 1`).
#
# The figure: (a, b) tile positions with the flagged tiles (10 in the Sun's file, Tile153 only in Cen A's);
# (c, d) the 16 dipole delays that steer each tile's beam; (e) the header values used later.

# %%
for name, mf in (("Sun", SUN_META), ("Cen A", CAL_META)):
    h = fits.getheader(mf)
    td = fits.getdata(mf, 1)
    print(f"{name:6s} {h['DATE-OBS']}  exposure {h['EXPOSURE']} s  ATTEN_DB {h['ATTEN_DB']}  GRIDNUM {h.get('GRIDNUM')}  "
          f"FINECHAN {h['FINECHAN']} kHz  mode {h.get('MODE')}  delays {h['DELAYS']}")
    print(f"       flagged tiles: {get_mwa_bad_ants(mf)}")
ATT_SUN, ATT_CAL = fits.getheader(SUN_META)["ATTEN_DB"], fits.getheader(CAL_META)["ATTEN_DB"]
wt_figs.fig_b2_1(SUN_META, CAL_META);

# %% [markdown]
# ### B2.2 The measurement sets
# Both MS hold the pair of coarse channels 76-77: 16 channels of 160 kHz; the Sun in 0.5 s steps, Cen A in 4 s. In the Cen A copy, four
# channels are flagged at every time (98.0, 98.16, 98.8, 98.96 MHz). They carry FM-band interference that
# is present in the Cen A scan only (found 10 Dec).
#
# The figure: (a) one DATA cell = one baseline and time step, 16 channels × 4 correlations; (b) the time
# steps of both MS; (c) the table shape (8256 rows per step); (d) the flagged fraction per channel.

# %%
s_sun = wt.print_ms(SUN_MS, "Sun")
s_cal = wt.print_ms(CAL_SRC, "Cen A")
wt_figs.fig_b2_2(SUN_MS, CAL_SRC, wt.table);

# %% [markdown]
# ### B2.3 Raw spectra on short baselines
# The quiet Sun is about 30′ across. Baselines of 10–100 m barely resolve it, so their visibility
# amplitude follows the total flux. Raw units: no calibration yet.
#
# **Which baselines resolve the Sun.** A baseline of length B responds to structure of angular size about
# λ/B. Here λ ≈ 3.1 m (98 MHz). The fraction of the total flux a baseline still sees, for two textbook
# models of a 30′ Sun (not measured from these data):
#
# | Baseline | Uniform disk | Gaussian, 30′ FWHM | What the baseline shows |
# |---|---|---|---|
# | 10 m | ~1.00 | ~1.00 | total flux only |
# | 100 m | 0.90 | 0.75 | mostly total flux |
# | ~155 m | 0.75 | 0.5 | disk half resolved (Gaussian) |
# | ~250 m | 0.5 | ~0.2 | disk half resolved (uniform disk) |
# | ~430 m | 0 (first null) | ~0.01 | size and shape of the disk |
# | 0.5–3 km | small | ~0 | limb, compact sources, active regions |
#
# The real Sun lies between the two models, and near 100 MHz it is often larger than 30′, which moves every
# number toward shorter baselines. In these data the raw amplitude falls to 0.5 at about 180 m and reaches the
# noise beyond ~300 m; a ~45′ uniform disk fits the shape best (raw data, not a size measurement; doc Figure B2.3). Detail of size s needs B ≈ λ/s: 10′ needs ~1 km, 4′ needs ~2.6 km
# (about the longest baselines of the 2015 array, ~3 km), 1′ would need ~10 km.
#
# **Why arrays have many short baselines at all** (e.g. the dense SKA-Low core, about half of 512 stations
# within ~1 km). Not all astronomical objects are small:
# * SKA-Low's main target, the 21-cm hydrogen signal from the Epoch of Reionisation, covers the whole sky with
#   structure from arcminutes to degrees; at 50–200 MHz those scales sit on baselines of ~10–300 m.
#   MWA has a dense core for the same reason.
# * Faint extended emission (Galactic synchrotron, supernova remnants, cluster halos and relics, the lobes
#   of Cen A, the Sun) needs surface-brightness sensitivity, which comes from a densely filled core.
# * An interferometer only sees the scales its baselines sample. Without short baselines, large structure is
#   not blurred but missing ("resolved out").
# * The core also helps compact sources: every baseline adds sensitivity, the combined (beam-formed) core
#   gives a wide beam for pulsar and transient searches, and its stations see nearly the same ionosphere,
#   which helps calibration.

# %%
fig, ax = plt.subplots(1, 2, figsize=(11, 3.4))
for a, ms, name in ((ax[0], SUN_MS, "Sun"), (ax[1], CAL_SRC, "Cen A")):
    a.plot(wt.ms_summary(ms)["freq"], wt.stokes_i_short(ms, "DATA", nmax=500_000), "o-k")
    a.set_title(f"{name}: raw |(XX+YY)/2|, 10-100 m"); a.set_xlabel("MHz")
    a.axvspan(96.64, 97.92, color=COL[76], alpha=0.1); a.axvspan(97.92, 99.2, color=COL[77], alpha=0.1)
plt.tight_layout()

# %% [markdown]
# ### B2.4 Averaging chosen by the master flow (`master_flow.py` 875–950)
# **Master flow.** P-AIRCARS's main program is the function `master_control` in
# `paircars/pipeline/master_flow.py` (2,232 lines). It reads the input data and settings, decides
# things such as the averaging and which calibrations to run, and then starts each step (flagging,
# calibration, self-calibration, imaging) in turn. Lines 875–950 are the block that sets the averaging.
#
# **Prefect.** `master_control` is a *Prefect flow*. Prefect is a general Python workflow library (not
# astronomy software): a function marked `@flow` is a pipeline, and functions marked `@task` are its steps.
# Prefect logs each run and each step, retries failed steps, and shows progress in a web dashboard.
# P-AIRCARS also uses Prefect with Dask (`DaskTaskRunner`) to run many steps in parallel, for example one
# per channel, on the cores of one machine or on Slurm nodes. This notebook does not use Prefect: it calls the
# same functions directly, one after another.
#
# **Smearing.**
# *What a baseline measures.* A baseline B metres long, at wavelength λ, responds to a pattern of stripes
# (fringes) on the sky, like a grating, λ/B radians apart. The visibility says how much of the sky's brightness
# lines up with those stripes. The **uv point** (u, v) is the baseline as seen from the source, in wavelengths;
# its length is B/λ. For the longest baseline B/λ = 2869 m / 3.06 m ≈ 937 wavelengths: stripes 3.7′ apart.
# At the image centre (*phase centre*) every pattern has a stripe; a source 41′ out sits on stripe 11.
# * *Bandwidth smearing.* One fine channel (here 160 kHz; a coarse channel is 1.28 MHz) contains a range of
#   wavelengths, so a range of stripe spacings: like rulers with slightly different ticks laid from the same
#   zero, they agree near zero and disagree far away. Averaging over the channel therefore partly cancels a
#   distant source, stretching it along the line to the centre (only the spacing changes, not the direction).
#   Here 160 kHz is 0.16 % of 98 MHz: stripe 11 moves by 0.018 stripe, negligible (a coarse channel: 0.14).
# * *Time smearing.* As the Earth turns, the stripe pattern rotates about the centre. Averaging adds rotated
#   copies, which disagree further out, now along a circle around the centre. In the 291 s scan the longest
#   baseline's uv point moves 9 wavelengths, about 1 % of its length (figure below, b); a 2 s step: 0.06.
#
# The second figure below simulates both on a point source with this observation's baselines.
#
# **Which loss.** Smearing spreads a source's flux over a larger patch, so its *peak brightness* in the image
# drops (the total flux stays). P-AIRCARS (`utils/calibration.py` 670–762) computes the longest averaging that
# keeps this peak loss below ~10 % (factor `R = 0.9` in the code) for a source at the edge of a region twice the
# solar diameter, plus a second time limit: features on the Sun drift by about
# 2.5″ per minute, and the drift is kept below half a resolution element. It then caps the result at 160 kHz
# and 2 s. The cell below prints the three limits. Here Earth rotation allows ~98 s, the channel width
# ~3 MHz, and solar motion about an hour, so the caps (2 s, 160 kHz) decide.
#
# The first figure below shows it: (a, b) how far the longest baseline moves in the uv plane during the scan,
# and that a 2 s step is a tiny part of that; (c, d) how much peak brightness a source at the edge of the
# region keeps for a given averaging time or channel width, with the P-AIRCARS limits and the values used.
#
# **Quack.** The first and last data of an observation can be bad. For this Sun scan:
# * The metafits says `QUACKTIM = 0.5` ("seconds of bad data after observation starts").
# * In the archived MS the first 0.5 s step is fully flagged, and its short-baseline amplitude is 2.7× that of
#   the steps after it. The last two steps (1 s) are fully flagged too, with an amplitude 1.3× higher.
#   (Second figure below.)
# * Why these steps are bad is not confirmed here. A likely reason at the start is that each tile's analogue
#   beamformer switches to the new pointing as the observation begins, so the first step mixes data from
#   before and after the switch.
#
# P-AIRCARS is more cautious than the archive: it flags 4 s at the start and at the end, ~9 s of 291 s (3 %).
# This matters because the reset (B2.5) removes the archive's flags, including those on the bad steps.
# CASA calls this flagging *quack* (`flagdata(mode='quack')`; the name is just CASA jargon).
# P-AIRCARS flags 4 s at each end (`quackmode='beg'` and `'endb'`, `pipeline/flagging.py` 156–191).
# With 0.5 s integrations that is `quack_timestamps = int(4 s / 0.5 s) = 8` time steps. `get_timeranges`
# also leaves them out when it picks the data to split: it drops quack + 1 = 9 time steps at each end (B3.1).
#
# Final averaging: no channel averaging (the data are already at 160 kHz), 2 s in time (target only, B8).
#
# **Why average at all.** Full resolution is possible; averaging only saves data volume and computing time.
# * Volume: these 2 coarse channels × 296 s at 160 kHz and 0.5 s are 4.2 GB. All 24 coarse channels would be
#   about 50 GB per 5-min observation; at the recorded 40 kHz, about 200 GB.
# * Time: imaging (gridding) cost grows with the number of visibilities, and self-calibration images the
#   data many times.
# * Averaging finer than the image costs nothing: each final image here covers 10 s (B8), so averaging 0.5 s
#   to 2 s before imaging gives the same 10 s image from 4× fewer visibilities, as long as the smearing is
#   small (it is).
# * The data already arrive averaged: the correlator recorded 40 kHz, and the archive averaged it to 160 kHz.
# * Full resolution matters when the Sun changes faster than the averaging, e.g. bursts that last less
#   than a second. Then one images at 0.5 s and accepts the cost (P-AIRCARS option `--image_timeres`).

# %%
from paircars.utils.calibration import calc_time_smearing_timewidth, max_time_solar_smearing
print("max frequency width without smearing:", calc_bw_smearing_freqwidth(SUN_MS), "MHz  -> used 0.16 MHz")
print("max time without Earth-rotation smearing:", calc_time_smearing_timewidth(SUN_MS), "s")
print("max time without solar-motion smearing:  ", max_time_solar_smearing(SUN_MS), "s  -> used 2 s (cap)")
QUACK = int(4.0 / 0.5)
print("quack timestamps:", QUACK)
wt_figs.fig_smearing(SUN_MS, wt.table);
wt_figs.fig_smearing_sim(SUN_MS, wt.table);
wt_figs.fig_quack(SUN_MS, wt.table);


def one_chunk(chunks, what):
    """get_timeranges returns chunks (one MS per chunk in the pipeline), each a list of 'start~end' ranges.
    Here every split is a single chunk; stop if that is not so."""
    print(f"{what}: {len(chunks)} chunk(s), {[len(c) for c in chunks]} range(s)")
    assert len(chunks) == 1, chunks
    return ",".join(chunks[0])

# %% [markdown]
# ### B2.5 Reset flags and weights (`master_flow.py:954`, `casatasks.py:39 reset_weights_and_flags`)
# Before anything else, P-AIRCARS **unflags the whole input MS** and resets its weights, unless the MS carries a
# `.reset` marker. For the Sun this clears every flag in the raw data, including the 10 tiles the observatory
# flagged: they take part in the self-calibration and are only flagged again in the target data (B8.3).
# The Cen A copy carries `.reset`, so its flags (the interference channels) are kept.
#
# The pipeline does this in place on its input. Here it is done on a copy of the Sun MS (4.3 GB, made once).
# The keep run used such a copy too (`data/1133236216_ch76-77_keep`).

# %%
from paircars.utils.casatasks import reset_weights_and_flags
SUN_IN = f"{WT}/input/1133236216_ch76-77.ms"
if not os.path.exists(f"{SUN_IN}/.reset"):
    shutil.rmtree(SUN_IN, ignore_errors=True); os.makedirs(os.path.dirname(SUN_IN), exist_ok=True)
    t0 = time.time(); shutil.copytree(SUN_MS, SUN_IN); print(f"copied the Sun MS in {time.time() - t0:.0f} s")
    reset_weights_and_flags(SUN_IN, n_threads=NCPU)
    os.chdir(WT)                       # the function changes directory
print("Cen A has .reset:", os.path.exists(f"{CAL_SRC}/.reset"), "-> its flags are kept")
wt.print_ms(SUN_MS, "Sun, raw")
wt.print_ms(SUN_IN, "Sun, after the reset")
SUN_RAW = SUN_MS
SUN_MS = SUN_IN                        # every later step reads the reset copy, as the pipeline does

# %% [markdown]
# Flags before and after the reset. Left: per tile, the 10 broken tiles were fully flagged (red), and every
# other tile 8 %, which are its baselines to those 10. Right: per 0.5 s step, 15.4 % before, with the bad first
# and last steps fully flagged; nothing after. Those steps are flagged again by the quack (B2.4).

# %%
wt_figs.fig_reset(SUN_RAW, SUN_IN, wt.table);

# %% [markdown]
# ## B3. Calibrator: Cen A
#
# The raw data are in arbitrary units, and every tile changes the signal in its own way. To correct this, the
# telescope first looks at a source whose brightness we know: a **calibrator**, here the radio galaxy
# Centaurus A (Cen A), observed for 112 s right after the Sun. A sky model says what each baseline should have
# measured on Cen A (B3.3). Comparing it with what was recorded gives a correction factor for every tile, fine
# channel and feed. Later the same factors are applied to the Sun. B3 ends with two tables per coarse channel:
# the **bandpass** (one complex factor per tile, fine channel and feed) and the **cross-hand phase** (one phase
# per fine channel, which lines up the X and Y feeds).
#
# ### B3.1 Select the Cen A data used for calibration (`do_target_split.py`, `casatasks.py:196`)
# P-AIRCARS copies part of the Cen A observation into a new, smaller measurement set, one per coarse channel
# (CASA `mstransform`, which does what `split` does). On the way:
# * **Edge channels are left out.** The outer fine channel on each side is weak because of the receiver's
#   filters, so 6 of the 8 fine channels of each coarse channel are kept.
# * **The start and the end are left out.** P-AIRCARS drops 9 time steps at each end. It derives the 9 from the
#   Sun's 0.5 s steps (4 s quack / 0.5 s = 8, plus one), but Cen A was recorded in 4 s steps, so this drops 36 s
#   at each end: 72 of the 108 s. Only 32 s remain, 03:56:39 to 03:57:11 UT. This is probably not intended.
# * **The rest is averaged in time.** P-AIRCARS asks for 10 s steps; with 4 s steps CASA combines three at a
#   time, which gives 3 steps of 12 s.
# * Every visibility gets weight 1, and visibilities that are exactly zero are flagged (nothing was recorded).
#
# The cell prints what the two new files hold, next to the files the pipeline made, and draws the figure:
# the whole observation (left) with the kept part boxed, and the two new files (right).
#
# The Cen A file is not reset as the Sun was (B2.5): it carries a `.reset` marker, so its interference flags stay.

# %%
tr_cal = one_chunk(get_timeranges(CAL_SRC, -1, -1, quack_timestamps=QUACK), "Cen A")
print("Cen A data kept:", tr_cal, "\n")
CAL = {}
for c in CHANS:
    out = f"{WT}/{CALNAME.format(c=c)}.ms"
    shutil.rmtree(out, ignore_errors=True)
    mstransform(vis=CAL_SRC, outputvis=out, spw=SPW[c], timerange=tr_cal, datacolumn="data",
                correlation="", timeaverage=True, timebin="10.0s", chanaverage=False, chanbin=1)
    initweights(vis=out, wtmode="ones", dowtsp=True)
    flagdata(vis=out, mode="clip", clipzeros=True, datacolumn="data", flagbackup=False)
    CAL[c] = out
    wt.describe_ms(out, f"Our new file for coarse channel {c} ({CH[c]})")
    wt.describe_ms(f"{PIPE_W}/{CALNAME.format(c=c)}.ms", f"The pipeline's file for channel {c}, for comparison (after all its flagging)")
    print()
wt_figs.fig_b3_1(CAL_SRC, CAL, wt.table);

# %% [markdown]
# ### B3.2 Mark bad Cen A data: flagging (`flows.py` 337–380, `pipeline/flagging.py`)
# To **flag** a visibility is to mark it as bad so that later steps ignore it; nothing is deleted. Bad data in
# the calibrator would spoil the correction factors of B3.4, so P-AIRCARS looks for bad data in five passes:
# 1. **Broken tiles** listed in the Cen A metafits (11 tiles). *What we found:* the code (`utils/flagging.py:123
#    flag_badants`) flags a broken tile only in the rows where it is `ANTENNA1`. Where it is `ANTENNA2` its data
#    stay in. The left plot shows both cases for every tile.
# 2. **Zeros**: visibilities that are exactly zero (nothing recorded). This also removes Tile015, whose data
#    are almost all zero although it is not on the broken list.
# 3. **Outliers** (CASA `tfcrop`): along time and along frequency, points more than 5 standard deviations
#    from a smooth curve, typically short bursts of interference.
# 4. **Mostly bad becomes all bad** (CASA `extend`): a time step or fine channel that is more than 80 %
#    flagged is flagged completely.
# 5. **Baselines the model cannot describe.** The sky model (GLEAM-X) is valid only for 112 m to 3000 m;
#    shorter baselines also see the Milky Way and Cen A's outer lobes (B3.7). The code turns this into
#    36.3–972.8 λ with channel 76's wavelength and flags the rest (`basic_cal.py:702`). Channel 77 reuses
#    the same numbers.
#
# The three plots: (left) the share of flagged data per tile after pass 1, separately for the rows where the
# tile is ANTENNA1 and where it is ANTENNA2; (middle) the share flagged per fine channel after all passes;
# (right) the share flagged against baseline length, with the 36.3 λ limit.

# %%
bad = get_mwa_bad_ants(CAL_META).split(",")
uvr_cal = get_gleam_uvrange(CAL[76])
print(f"Broken tiles in the Cen A metafits ({len(bad)}): {', '.join(bad)}")
print(f"The sky model is used for baselines from {uvr_cal.split('~')[0]} to {uvr_cal.split('~')[1].replace('lambda', '')} wavelengths.\n")
fig, ax = plt.subplots(1, 3, figsize=(15, 3.6))
for c in CHANS:
    ms = CAL[c]
    flag_badants(ms, bad)
    if c == 76:
        f_any, f_a1, f_a2 = wt.flag_per_antenna(ms)
        ax[0].plot(100 * f_a1, ".", label="rows where the tile is ANTENNA1")
        ax[0].plot(100 * f_a2, "x", label="rows where it is ANTENNA2")
        ax[0].set_title("Pass 1 (broken tiles), channel 76:\nflagged share of each tile's rows")
        ax[0].set_xlabel("tile index"); ax[0].set_ylabel("flagged (%)"); ax[0].legend(fontsize=7)
    flagdata(vis=ms, mode="clip", clipzeros=True, datacolumn="data", autocorr=False, flagbackup=False)
    flagdata(vis=ms, mode="tfcrop", timefit="line", freqfit="poly", extendflags=True, flagdimension="freqtime",
             timecutoff=5.0, freqcutoff=5.0, growaround=False, action="apply", datacolumn="data", flagbackup=False)
    flagdata(vis=ms, mode="extend", datacolumn="data", clipzeros=True, extendflags=True, extendpols=True,
             growtime=80.0, growfreq=80.0, growaround=False, flagneartime=False, flagnearfreq=False, flagbackup=False)
    for u in ("<" + uvr_cal.split("~")[0] + "lambda", ">" + uvr_cal.split("~")[1]):
        try:
            flagdata(vis=ms, mode="manual", uvrange=u, flagbackup=False)
        except Exception as e:
            print("  no data to flag for", u)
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
ax[2].axvline(36.3, color="k", lw=0.6); ax[2].text(38, 50, "36.3 λ: shorter\nbaselines flagged", fontsize=7)
plt.tight_layout()

# %% [markdown]
# ### B3.3 The Cen A sky model (`import_model.py:51 import_hyperdrive_model`)
# P-AIRCARS does not use a flux-density standard. It simulates the visibilities of the whole sky
# (`GGSM.txt`, the GLEAM-X sky model, the brightest 1000 sources near the pointing) through the MWA FEE
# beam with **hyperdrive** (`vis-simulate`, 160 kHz, 10 s). It then copies the result into `MODEL_DATA` row by
# row. The model is therefore the *apparent* sky: beam-attenuated, as XX, XY, YX, YY.
#
# Not confirmed (code reading): hyperdrive is not given the start time of the split data, so it may simulate
# from the observation start (03:55:59) while the data start at 03:56:39.

# %%
for c in CHANS:
    t0 = time.time()
    msg = import_hyperdrive_model(CAL[c], CAL_META, beamfile=f"{DATADIR}/mwa_full_embedded_element_pattern_160.h5",
                                  sourcelist=f"{DATADIR}/GGSM.txt", ncpu=NCPU)
    print(f"ch{c}: hyperdrive model {'ok' if msg == 0 else 'FAILED'} ({time.time() - t0:.0f} s)")
fig, ax = plt.subplots(1, 3, figsize=(14, 3.4))
for i, c in enumerate(CHANS):
    lam = 299.792458 / wt.ms_summary(CAL[c])["freq"].mean()
    wt.amp_vs_uv(ax[i], CAL[c], "DATA", wavelength=lam, color="0.5")
    wt.amp_vs_uv(ax[i], CAL[c], "MODEL_DATA", wavelength=lam, color=COL[c])
    ax[i].set_title(f"Cen A {CH[c]}: |DATA| (grey), |MODEL| (colour), XX, channel 2")
for c in CHANS:
    s = wt.ms_summary(CAL[c])
    ax[2].plot(s["freq"], wt.stokes_i_short(CAL[c], "MODEL_DATA", 112, 3000), "s-", color=COL[c], label=f"model {CH[c]}")
    ax[2].plot(s["freq"], wt.stokes_i_short(CAL[c], "DATA", 112, 3000) * 2, "o--", color=COL[c], alpha=0.5, label="raw ×2")
ax[2].set_title("median |I| 112-3000 m"); ax[2].set_xlabel("MHz"); ax[2].legend(fontsize=7)
plt.tight_layout()

# %% [markdown]
# ### B3.4 Bandpass, round 1 (`basic_cal.py` 112–163, 296–482)
# The bandpass is solved directly: there is no gain solve first. One complex gain per tile, channel and
# polarisation over the whole 32 s, against the model. Parameters: `uvrange = 36.3~972.8λ`, `solint = inf`,
# `refant` = the first tile with data, `solnorm = False`, `minsnr = 3`.
# Then `applycal` (calflag), and a **post-calibration flag** on the residual (`CORRECTED − MODEL`):
# `rflag` at 6σ, then `extend`.
#
# Round 1 is only used to find bad data. Note `single_ms_flag(restore_flag=True)` (`pipeline/flagging.py:121`):
# it first **unflags the whole MS**, then flags only what rflag finds. The bad-tile, tfcrop and uv-range flags
# of B3.2 are lost, and so are my interference flags. The plot shows the flags per channel before and after.

# %%
REFANT = str(int(np.argmax(wt.flag_per_antenna(CAL[76])[0] < 1)))
print("refant:", REFANT)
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
                   flag_backup=False, n_threads=NCPU)   # restore_flag=True by default: unflag everything first
fig, ax = plt.subplots(1, 2, figsize=(11, 3.2))
for c in CHANS:
    s = wt.ms_summary(CAL[c])
    ax[0].plot(s["freq"], 100 * flags_before[c], "o--", color=COL[c], alpha=0.5, label=f"{CH[c]} before")
    ax[0].plot(s["freq"], 100 * s["flag_chan"], "o-", color=COL[c], label="after post-cal flag")
    g = wt.read_cal(BCAL1[c])
    ax[1].plot(s["freq"], np.nanmedian(np.abs(g["g"]), axis=(0, 2)), "o-", color=COL[c], label=CH[c])
ax[0].set_title("flagged per channel (%)"); ax[0].legend(fontsize=7); ax[1].set_title("round-1 bandpass |B|, median over tiles")
for a in ax:
    a.set_xlabel("MHz")
plt.tight_layout()

# %% [markdown]
# ### B3.5 Bandpass, round 2, and the cross-hand phase (`basic_cal.py`, `crossphasecal.py:168`)
# Round 2 solves the bandpass again **from the raw DATA** (round 1 only changed the flags). It then
# measures one cross-hand phase per channel, common to all tiles. That is the phase between the X and Y
# feeds, taken from XY and YX against the model, which assumes Cen A is unpolarised. It is written as a
# B-type table, `kcrosscal`. No leakage is solved here.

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
    ax[1].plot(f, np.nanmedian(np.abs(mine["g"]), axis=(0, 2)), "o-", color=COL[c], label=f"mine {CH[c]}")
    ax[1].plot(f, np.nanmedian(np.abs(pipe["g"]), axis=(0, 2)), "x--", color="k", label="pipeline" if c == 76 else None)
    ax[2].plot(f, np.degrees(np.angle(wt.read_cal(KCROSS[c])["g"][0, :, 0])), "o-", color=COL[c])
    ax[3].plot(f, wt.stokes_i_short(CAL[c], "CORRECTED_DATA", 112, 3000) / wt.stokes_i_short(CAL[c], "MODEL_DATA", 112, 3000),
               "o-", color=COL[c], label=CH[c])
ax[0].set_title("|B| XX, every 9th tile"); ax[1].set_title("|B| median: mine vs pipeline"); ax[1].legend(fontsize=7)
ax[2].set_title("cross-hand phase (deg)"); ax[3].set_title("corrected / model, 112-3000 m"); ax[3].axhline(1, color="k", lw=0.6)
for a in ax:
    a.set_xlabel("MHz")
plt.tight_layout()

# %% [markdown]
# ### B3.6 Interpolation across both coarse channels, and the attenuation (`calibration.py:154, :1089`)
# * `interpolate_bpass` joins the two tables (12 channels), fills every flagged entry by linear interpolation
#   (real and imaginary parts separately), and **clears all flags**. Fully flagged tiles become gain 1.
# * `scale_bandpass` multiplies the gains by `10**(-(ATTEN_sun − ATTEN_cal)/20)` = 10^(−13/20) = 0.224.
#   Applying the table divides the visibilities by |g|², so the Sun's data go up by 1/0.224² = 19.95,
#   exactly the 13 dB of extra attenuation the Sun was observed with.
#
# These are the tables that are applied to the Sun.

# %%
for c in CHANS:
    for t, src in ((f"{WT}/calibrator_1133236576_ch_{c}.bcal", BCAL2[c]), (f"{WT}/calibrator_1133236576_ch_{c}.kcrosscal", KCROSS[c])):
        shutil.rmtree(t, ignore_errors=True); shutil.copytree(src, t)
B = [f"{WT}/calibrator_1133236576_ch_{c}.bcal" for c in CHANS]
K = [f"{WT}/calibrator_1133236576_ch_{c}.kcrosscal" for c in CHANS]
before = {c: wt.read_cal(B[i]) for i, c in enumerate(CHANS)}
print("interpolated:", interpolate_bpass(B, overwrite=True), interpolate_bpass(K, overwrite=True))
BATT = {c: scale_bandpass(B[i], ATT_CAL, ATT_SUN) for i, c in enumerate(CHANS)}
print("attenuation-scaled:", BATT, " factor", 10 ** (-(ATT_SUN - ATT_CAL) / 20))
fig, ax = plt.subplots(1, 2, figsize=(11, 3.3))
for i, c in enumerate(CHANS):
    f = before[c]["freq"]
    ax[0].plot(f, np.nanmedian(np.abs(before[c]["g"]), axis=(0, 2)), "o--", color=COL[c], alpha=0.5, label=f"{CH[c]} before")
    ax[0].plot(f, np.nanmedian(np.abs(wt.read_cal(B[i])["g"]), axis=(0, 2)), "o-", color=COL[c], label="interpolated")
    ax[1].plot(f, np.nanmedian(np.abs(wt.read_cal(BATT[c])["g"]), axis=(0, 2)), "o-", color=COL[c], label=f"mine {CH[c]}")
    ax[1].plot(f, np.nanmedian(np.abs(wt.read_cal(f"{PIPE_O}/calibrators/caltables/calibrator_1133236576_ch_{c}.bcal.att14.0")["g"]), axis=(0, 2)),
               "x--k", label="pipeline" if c == 76 else None)
ax[0].set_title("|B| before / after interpolation"); ax[1].set_title("|B| × 0.224 (attenuation)")
for a in ax:
    a.legend(fontsize=7); a.set_xlabel("MHz")
plt.tight_layout()

# %% [markdown]
# ### B3.7 Check: an image of Cen A (not a pipeline step)
# P-AIRCARS never images the calibrator. Here we do, to see that the Cen A calibration (B3.5) makes sense:
# wsclean on the calibrated data (CORRECTED_DATA) with all baselines, then only on the baselines the model is
# valid for (36–973 λ, B3.2), and the GLEAM-X model (MODEL_DATA) on the same baselines. Stokes I, Briggs 0,
# 1600 × 1600 pixels of 1′ (27°), no primary-beam correction.
#
# What to look for: on 36–973 λ the data should match the model (the doc's run: within 8 % at 97.28 MHz and
# 3 % at 98.56 MHz, peaks 325–330 against 334 Jy/beam). With all baselines the large outer lobes appear
# (about 3000 Jy within 5°, against ~680 Jy): the short baselines see them, the model leaves them out.

# %%
CENA = {}
for c in CHANS:
    CENA[c] = f"{WT}/cena_image_{c}"
    base = (f"wsclean -size 1600 1600 -scale 1amin -weight briggs 0 -pol I -niter 30000 -mgain 0.8 "
            f"-auto-threshold 3 -auto-mask 6 -multiscale -no-update-model-required -j {NCPU}")
    cut = "-minuv-l 36.3 -maxuv-l 972.8"
    for col, tag, extra in (("CORRECTED_DATA", "CORRECTED", ""), ("CORRECTED_DATA", "CORRUV", cut), ("MODEL_DATA", "MODEL", cut)):
        if not os.path.exists(f"{CENA[c]}_{tag}-image.fits"):
            assert run_wsclean(f"{base} {extra} -name {CENA[c]}_{tag} -data-column {col} {CAL[c]}", "paircarswsclean") == 0
fig, rows = wt_figs.fig_cena(CENA)
for c, pd, pu, pm, fd, fu, fm, rms in rows:
    print(f"ch{c}: peak all {pd:.0f}, 36-973 lambda {pu:.0f}, model {pm:.0f} Jy/beam; within 5 deg: all {fd:.0f}, "
          f"36-973 lambda {fu:.0f}, model {fm:.0f} Jy (data/model {fu / fm:.3f}); residual rms {rms:.2f} Jy/beam")

# %% [markdown]
# ## B4. The Sun: data for self-calibration
#
# ### B4.1 Five snapshots, one per minute (`do_target_split.py`, `ms_metadata.py:66`)
# Self-calibration does not use the 10 s you ask to image (`--timerange`). It samples the whole scan:
# after the quack trim it takes **one 0.5 s integration every 60 s** (the gain solution interval), up to
# 240 s. That gives 5 snapshots, 03:50:05.75 … 03:54:05.75. Then `chgcentre` moves the phase centre to the
# Sun (`move_to_sun`; the position is astropy's GCRS Sun at the middle time).
#
# Reading the 4.3 GB MS takes several minutes.

# %%
tr_sc = one_chunk(get_timeranges(SUN_MS, 60, 0.5, quack_timestamps=QUACK, max_time_chunk=240), "self-cal")
print("self-cal snapshots:", tr_sc)
SC = {}
for c in CHANS:
    out = f"{WT}/{SCNAME.format(c=c)}.ms"
    shutil.rmtree(out, ignore_errors=True)
    t0 = time.time()
    mstransform(vis=SUN_MS, outputvis=out, spw=SPW[c], timerange=tr_sc, datacolumn="data",
                correlation="", timeaverage=True, timebin="2.0s", chanaverage=False, chanbin=1)
    initweights(vis=out, wtmode="ones", dowtsp=True)
    flagdata(vis=out, mode="clip", clipzeros=True, datacolumn="data", flagbackup=False)
    print(f"ch{c}: split in {time.time() - t0:.0f} s; Sun at", radec_sun(out))
    move_to_sun(out, ncpu=NCPU)
    SC[c] = out
    wt.print_ms(out, f"mine ch{c}")

# %% [markdown]
# ### B4.2 Apply the Cen A tables (`do_apply_basiccal.py:171`)
# `applycal(gaintable=[bandpass ×0.224, cross-hand phase], interp linear, applymode=calflag, calwt=False)`.
# The raw counts become Jy on the Cen A (GLEAM-X) scale. On short baselines the Sun is about 24 kJy at both
# frequencies.
#
# Because the selfcal MS now carries `.applied_sol`, `fluxscale_mwa` stays False (`do_selfcal.py:226`), and the
# MWA reference-bandpass flux scaling is **not** used.

# %%
for c in CHANS:
    applycal(vis=SC[c], gaintable=[BATT[c], K[CHANS.index(c)]], gainfield=[], applymode="calflag",
             interp=["linear,linear", "linear,linear"], calwt=[False, False], flagbackup=False)
fig, ax = plt.subplots(1, 2, figsize=(11, 3.3))
for c in CHANS:
    f = wt.ms_summary(SC[c])["freq"]
    raw, cor = wt.stokes_i_short(SC[c], "DATA"), wt.stokes_i_short(SC[c], "CORRECTED_DATA")
    pipe = wt.stokes_i_short(f"{PIPE_W}/{SCNAME.format(c=c)}.ms", "CORRECTED_DATA")
    ax[0].plot(f, raw * 45, "o--", color=COL[c], alpha=0.5, label=f"raw ×45 {CH[c]}")
    ax[0].plot(f, cor, "o-", color=COL[c], label="after Cen A cal")
    ax[0].plot(f, pipe, "x", color="k", label="pipeline" if c == 76 else None)
    ax[1].plot(f, cor / pipe, "o-", color=COL[c], label=CH[c])
    flux[c]["Sun after Cen A cal (short baselines)"] = float(np.nanmedian(cor[1:5]))
ax[0].set_title("Sun |I|, 10-100 m"); ax[0].legend(fontsize=7); ax[1].set_title("mine / pipeline"); ax[1].legend(fontsize=7)
for a in ax:
    a.set_xlabel("MHz")
plt.tight_layout()
print({c: round(flux[c]["Sun after Cen A cal (short baselines)"]) for c in CHANS})

# %% [markdown]
# ## B5. Intensity self-calibration (`do_selfcal.py:73`, `selfcal_utils.py:1239 selfcal_round`)
#
# ### B5.1 Imaging parameters
# The corrected data are split into a new MS, so its DATA = calibrated. The image is 224 × 224 pixels:
# 3 pixels per PSF (88.3″ / 87.1″), a field of 2 × 9600″. The multiscale scales are 0, 3, 9 and 13/14
# pixels, capped at the solar radius. Gains are solved on 10 λ … 3000 m/λ (972.8 λ / 985.6 λ).

# %%
INT, UVR_SC, CMDS_INT, SCHED = {}, {}, {}, {}
for c in CHANS:
    d = f"{WT}/{SCNAME.format(c=c)}_selfcal_int"
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    INT[c] = f"{d}/intselfcal_{SCNAME.format(c=c)}.ms"
    split(vis=SC[c], outputvis=INT[c], datacolumn="corrected")
    UVR_SC[c] = get_selfcal_uvrange(INT[c])[2]
    log = f"{PIPE_W}/logs/selfcal_1133236216_ch_{c}_int.log"
    CMDS_INT[c], SCHED[c] = wt.wsclean_commands(log), wt.selfcal_schedule(log)
    cell = calc_cellsize(INT[c], 3)
    print(f"ch{c}: psf {calc_psf(INT[c])}″, cell {cell}″, fov {calc_field_of_view(INT[c])}″, uvrange {UVR_SC[c]}")
    print("   pipeline wsclean round 0:", CMDS_INT[c][0][:160], "...")
for r in SCHED[77]:
    print(r, "-continue" if "-continue" in CMDS_INT[77][r["round"]] else "")

# %% [markdown]
# ### B5.2 Starting model: a Gaussian disc (`selfcal_utils.py:199, 251`)
# The first step uses a model instead of an image: a Gaussian at the phase centre with FWHM = the
# radio Sun's diameter and the quiet-Sun flux from a polynomial in frequency (≈ 28 kJy here).
# A phase-only `gaincal` (`uvrange < 100 λ`, `solint = inf`) lines the data up on it. This only centres the
# first image and the solar mask. Round 0 then solves again from scratch.
# The mask is a 50′ circle centred on the dirty image's peak (`image_utils.py:19`).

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
    ax[i].set_title(f"{CH[c]}: data (grey), Gaussian model (colour)")
plt.tight_layout()

# %% [markdown]
# ### B5.3 One self-calibration round, written out
# Each round (schedule above, as the pipeline logged it):
# 1. `delmod`, unless the round continues the previous clean (`-continue`).
# 2. **wsclean**: images CORRECTED_DATA with the mask, `-auto-threshold` 5 → 4 → 3σ, and writes MODEL_DATA.
#    In phase-only rounds `-no-negative`. The previous round's uv-domain flags are still in place here.
# 3. From round 5: restore the flags saved before the previous round's uv-domain flagging, so the gains are
#    solved without them (`selfcal_utils.py:1667`).
# 4. **gaincal** against that model, from DATA (solutions are not cumulative; each table is complete):
#    `solint = 60s` (one per snapshot), `solnorm = True`, `calmode` p (rounds 0–3) then ap.
# 5. `rflag` on the table (5σ). Then **divide each feed's gains by their median amplitude**
#    (`selfcal_utils.py:1820`). This keeps the Cen A flux scale: self-cal may change the shape, not the total.
# 6. In ap rounds also a **bandpass** (`solint = inf`, `solnorm = True`), same flagging and median normalisation.
# 7. `applycal` (calonly) → CORRECTED. `clip` zeros.
# 8. From round 4: **uv-domain flagging** of the residual (`selfcal_utils.py:154`; per time, channel,
#    correlation; log uv bins; 10, 7 then 5 × MAD).
#
# The pipeline decides p → ap and the threshold steps from the dynamic range (`do_selfcal.py` 418–776). Here
# the logged schedule is replayed, so both runs make the same choices.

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
        do_uvsub_flag(ms)
    return keep, tables


INT_IMG, INT_TAB = {c: [] for c in CHANS}, {}
for c in CHANS:
    for r in range(len(SCHED[c])):
        t0 = time.time()
        im, INT_TAB[c] = int_round(c, r)
        INT_IMG[c].append(im)
        st = wt.image_stats(im)
        pst = wt.image_stats(f"{PIPE_W}/{SCNAME.format(c=c)}_selfcal_int/intselfcal_{SCNAME.format(c=c)}_selfcal_{r}_I_image.fits")
        print(f"ch{c} round {r} ({SCHED[c][r]['calmode']}, {SCHED[c][r]['threshold']}σ): flux {st['flux'] / 1e3:.2f} kJy "
              f"(pipeline {pst['flux'] / 1e3:.2f}), peak {st['peak']:.0f} ({pst['peak']:.0f}) Jy/beam  [{time.time() - t0:.0f} s]")
    flux[c]["after intensity self-cal (image, 4 min)"] = wt.image_stats(INT_IMG[c][-1])["flux"]

# %%
fig, ax = plt.subplots(2, 5, figsize=(17, 7))
for i, c in enumerate(CHANS):
    for j, r in enumerate((0, 3, 4, 6, 9)):
        wt.show_image(ax[i, j], INT_IMG[c][r], vmin=0, vmax=700, title=f"{CH[c]} round {r}")
plt.tight_layout()
fig, ax = plt.subplots(1, 3, figsize=(15, 3.3))
for c in CHANS:
    ax[0].plot([wt.image_stats(f)["flux"] / 1e3 for f in INT_IMG[c]], "o-", color=COL[c], label=CH[c])
    g = wt.read_cal(INT_TAB[c][0]); b = wt.read_cal(INT_TAB[c][1])
    ax[1].hist(np.abs(g["g"]).ravel(), np.linspace(0.5, 1.5, 60), histtype="step", color=COL[c], label=CH[c])
    ax[2].plot(b["freq"], np.nanmedian(np.abs(b["g"]), axis=(0, 2)), "o-", color=COL[c])
ax[0].set_title("flux within 2 R☉ per round (kJy)"); ax[0].legend(); ax[0].set_xlabel("round")
ax[1].set_title("last-round |gain| (median-normalised)"); ax[1].legend()
ax[2].set_title("last-round bandpass |B| median"); ax[2].set_xlabel("MHz")
plt.tight_layout()
print("98.56 / 97.28 after intensity self-cal:", flux[77]["after intensity self-cal (image, 4 min)"] / flux[76]["after intensity self-cal (image, 4 min)"])

# %% [markdown]
# ## B7. Polarisation self-calibration: round 0 in full (`do_selfcal.py:788`, `selfcal_utils.py`)
#
# The intensity-calibrated data are split again (DATA = intensity-self-calibrated). Each round:
# 1. wsclean images I, Q, U, V (`-auto-threshold 3`).
# 2. Primary-beam correction of the image and the model cube (`run-mwa-singlepbcor`, FEE beam).
# 3. **Leakage**: on the disc (I > 10σ, T_B ≤ 1 MK) the median of Q/I, U/I, V/I is taken as instrumental
#    leakage (`calc_leakage`, `:344`) and subtracted from Q, U, V: image and model (`correct_leakage`, `:455`).
#    Stokes I is not changed. Model Q/U/V below the noise is set to 0, so the quiet-Sun model is almost pure I.
# 4. The beam is put back (`--restore`), the planes are written into the wsclean model files, and
#    **wsclean `-predict`** fills MODEL_DATA in all 4 correlations.
# 5. **QuartiCal** solves a term `D` of type `complex` per tile: a full 2×2 complex Jones matrix (240 s,
#    160 kHz, 30.8–3000 m). This is a full gain solve, not only leakage, so it can also change amplitudes.
# 6. `flag_quartical_table`: outliers > 10σ above the median are replaced by identity.
# 7. **`quartical_matrix_normalize`** (`calibration.py:977`, Kansabanik et al. 2022 eq. 21): finds the one
#    2×2 matrix A that makes Σ‖g_i A − 1‖² smallest and multiplies every tile's Jones by it. That sets the
#    least-squares *average* Jones to 1. It does not keep the median gain at 1: if the gains scatter (in
#    phase or amplitude), the normalised |g| come out below 1.
# 8. QuartiCal applies J⁻¹ V J⁻ᴴ → CORRECTED. A median gain below 1 makes the Sun brighter.

# %% [markdown]
# ### B7.1 One round: image, beam, leakage, predict (steps 1–4)

# %%
POL, CMDS_POL, QC_POL = {}, {}, {}
for c in CHANS:
    d = f"{WT}/{SCNAME.format(c=c)}_selfcal_pol"
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    POL[c] = f"{d}/polselfcal_intselfcal_{SCNAME.format(c=c)}.ms"
    split(vis=INT[c], outputvis=POL[c], datacolumn="corrected")
    log = f"{PIPE_W}/logs/selfcal_1133236216_ch_{c}_pol.log"
    CMDS_POL[c] = wt.wsclean_commands(log)
    QC_POL[c] = [l.split("INFO - ")[1].strip() for l in open(log) if "INFO - goquartical" in l]
    m0 = create_circular_mask(POL[c], float(wt.wsclean_arg(CMDS_POL[c][0], "-scale").replace("asec", "")),
                              int(wt.wsclean_arg(CMDS_POL[c][0], "-size")), mask_radius=50)
    want = wt.wsclean_arg(CMDS_POL[c][0], "-fits-mask").replace(PIPE_W, WT)
    if m0 != want:
        shutil.copy(m0, want)
    print(f"ch{c} polarisation round 0 imaging:\n  ", CMDS_POL[c][0][:200], "...\n   solve:", QC_POL[c][0][:200], "...")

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
    print(f"ch{c} leakage Q, U, V = {np.round(100 * np.array(LEAK[c][:3]), 2)} %  (errors {np.round(100 * np.array(LEAK[c][3:]), 2)} %)")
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
    wt.show_image(ax[i, 0], cu["img"], 0, vmin=0, vmax=700, title=f"{CH[c]} I (round 0)")
    for j, (k, s) in enumerate(((cu["img"], 1), (cu["img"], 3), (cu["pbcor"], 1), (cu["leakcor"], 1))):
        wt.show_image(ax[i, j + 1], k, s, vmin=-20, vmax=20, cmap="coolwarm",
                      title=["Q", "V", "Q, beam-corrected", "Q, leakage-corrected"][j])
    wt.show_image(ax[i, 5], cu["model_final"], 0, cmap="inferno", title="model I sent to -predict")
plt.tight_layout()

# %% [markdown]
# ### B7.2 The QuartiCal solve, the table flagging, the normalisation and the apply
# The raw solution is kept after each stage so you can see what each one does to the gains.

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
        print(f"ch{c} {k:10s}: median |g_xx| {np.nanmedian(np.abs(g[..., 0, 0])):.3f} |g_yy| {np.nanmedian(np.abs(g[..., 1, 1])):.3f} "
              f"|d_xy| {np.nanmedian(np.abs(g[..., 0, 1])):.3f}  flux factor XX/YY {np.round(wt.flux_factor(g), 3)}")
    print(f"ch{c} Re V on 10-100 m: before XX {before[0]:.0f} YY {before[1]:.0f} -> after XX {after[0]:.0f} YY {after[1]:.0f} "
          f"(×{after[0] / before[0]:.3f}, ×{after[1] / before[1]:.3f})\n")

# %%
fig, ax = plt.subplots(1, 4, figsize=(18, 3.6))
bins = np.linspace(0, 1.8, 73)
for i, k in enumerate(("raw", "flagged", "normalised")):
    for c in CHANS:
        ax[i].hist(np.abs(J[c][k][..., 0, 0]).ravel(), bins, histtype="step", color=COL[c], lw=1.6, label=f"{CH[c]} |g_xx|")
        ax[i].hist(np.abs(J[c][k][..., 1, 1]).ravel(), bins, histtype="step", color=COL[c], ls="--", label="|g_yy|")
    ax[i].axvline(1, color="k", lw=0.7); ax[i].set_title(f"D solution, {k}"); ax[i].legend(fontsize=7)
for c in CHANS:
    ax[3].bar(np.arange(2) + (0.2 if c == 77 else -0.2), np.array(J[c]["corr_xx_yy"]) / np.array(J[c]["data_xx_yy"]),
              0.4, color=COL[c], label=CH[c])
ax[3].set_xticks([0, 1], ["XX", "YY"]); ax[3].axhline(1, color="k", lw=0.7); ax[3].set_title("corrected / data after the apply")
ax[3].legend()
plt.tight_layout()

# %% [markdown]
# ### B7.3 An experiment (not P-AIRCARS): normalise without changing the median amplitude
# Same normalisation, then each feed's gains are divided by their median |g|, as the intensity
# self-cal does (B5.3 step 5). If the flux increase comes from the normalisation, the apply should now
# leave the flux as it is.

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
    print(f"ch{c}: median-keeping normalisation -> XX ×{a[0] / J[c]['data_xx_yy'][0]:.3f}, YY ×{a[1] / J[c]['data_xx_yy'][1]:.3f}")
    # put the P-AIRCARS correction back for the rest of the notebook
    assert run_quartical(QC_POL[c][1].replace(PIPE_W, WT), "paircarsquartical") == 0

# %% [markdown]
# ### B7.4 The remaining polarisation rounds (from the pipeline's kept products)
# Rounds 1–2 repeat this per tile. When the dynamic range settles, the pipeline copies CORRECTED into
# DATA (`transfer_cor_to_data`). Rounds 3–7 then solve one Jones matrix for the whole array
# (`D.solve_per=array`). The model is predicted each round from the image of the brightened data, so the
# raised level stays. The final table is the round-1 per-tile Jones × the round-7 array Jones.
# Not confirmed (code reading): the round-2 per-tile table is the one applied to the data, but the round-1
# table is the one kept for the target.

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
ax[0].set_title("pipeline: Stokes I flux per polarisation round (kJy)"); ax[0].set_xlabel("round"); ax[0].legend()
ax[1].set_title("pipeline: measured leakage per round (%)"); ax[1].set_xlabel("round"); ax[1].legend(fontsize=7)
plt.tight_layout()
for c in CHANS:
    flux[c]["after polarisation self-cal round 0 (short baselines, XX)"] = J[c]["corr_xx_yy"][0]

# %% [markdown]
# ## B8. The 10 s target data
#
# ### B8.1 Split, 2 s (`do_target_split.py`)
# The target is split over the whole scan again (not only the 10 s you image): 2 s, 6 channels, phase centre
# moved to the Sun. With `max_time_chunk = 240` and 282 s of data, int(282 // 240) = 1 chunk, so one MS (03:50:05–03:54:47).

# %%
tr_tg = one_chunk(get_timeranges(SUN_MS, -1, -1, quack_timestamps=QUACK, max_time_chunk=240), "target")
print("target time range(s):", tr_tg)
TG = {}
for c in CHANS:
    out = f"{WT}/{TGNAME.format(c=c)}.ms"
    shutil.rmtree(out, ignore_errors=True)
    mstransform(vis=SUN_MS, outputvis=out, spw=SPW[c], timerange=tr_tg, datacolumn="data",
                correlation="", timeaverage=True, timebin="2.0s", chanaverage=False, chanbin=1)
    initweights(vis=out, wtmode="ones", dowtsp=True)
    flagdata(vis=out, mode="clip", clipzeros=True, datacolumn="data", flagbackup=False)
    move_to_sun(out, ncpu=NCPU)
    TG[c] = out
    wt.print_ms(out, f"ch{c}")

# %% [markdown]
# ### B8.2 Apply the Cen A tables, then the self-calibration tables (`do_apply_basiccal.py`, `do_apply_selfcal.py`)
# 1. Cen A bandpass ×0.224 + cross-hand phase (calflag). The corrected data are split into a new MS, so
#    DATA = Cen-A-calibrated.
# 2. The intensity self-cal gain (60 s, linear in time between snapshots) and bandpass, calonly. The
#    self-cal bandpasses of the two channels are first joined and interpolated, as for Cen A.
# 3. QuartiCal applies the final D (Jones) table in place on CORRECTED_DATA.
#
# Here step 2 uses this notebook's own round-9 tables. Step 3 uses the pipeline's final D table, because
# B7 only redid round 0. A copy of the data is kept before step 3, to image it without the
# polarisation correction.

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
    dfin = f"{PIPE_O}/1133236216_target/caltables/selfcal_1133236216_ch_{c}.dcal"
    qc = ("goquartical input_ms.path={ms} input_ms.data_column=CORRECTED_DATA output.log_to_terminal=True "
          "output.log_directory={d}/qc_apply_ch{c}.log output.gain_directory={d}/qc_apply_ch{c}_temp.dcal "
          "output.overwrite=True output.products=[corrected_data] output.columns=[CORRECTED_DATA] output.flags=True "
          "solver.terms=[D] solver.iter_recipe=[0] solver.propagate_flags=True solver.threads={n} dask.threads=1 "
          "dask.scheduler=threads D.type=complex D.load_from={dc}/D").format(ms=TG2[c], d=WT, c=c, n=NCPU, dc=dfin)
    assert run_quartical(qc, "paircarsquartical") == 0
    for name, ms in (("Cen A cal", TG2[c]), ("+ self-cal, no D", TG_NOPOL[c]), ("+ D (final)", TG2[c])):
        col = "DATA" if name == "Cen A cal" else "CORRECTED_DATA"
        print(f"ch{c} {name:18s}: |I| short baselines {np.nanmedian(wt.stokes_i_short(ms, col)[1:5]):.0f}")

# %% [markdown]
# ### B8.3 Flag the corrected data (`flows.py:1779`, `pipeline/flagging.py`, `uvflagger.py:239`)
# Bad tiles (again only as ANTENNA1), 4 s quack at both ends, clip zeros, then the uv-bin flagger on
# CORRECTED_DATA. That flagger works per time, channel and correlation, in log-spaced uv bins (metres), with
# thresholds of 20, 15 and 10 × MAD.

# %%
from paircars.utils.uvflagger import flagger
for c in CHANS:
    for ms in (TG2[c], TG_NOPOL[c]):
        flag_badants(ms, get_mwa_bad_ants(SUN_META).split(","))
        flagdata(vis=ms, mode="quack", quackmode="beg", quackinterval=4.0, flagbackup=False)
        flagdata(vis=ms, mode="quack", quackmode="endb", quackinterval=4.0, flagbackup=False)
        flagdata(vis=ms, mode="clip", clipzeros=True, datacolumn="corrected", autocorr=False, flagbackup=False)
        for thr in (20, 15, 10):
            flagger(ms, "corrected", threshold=thr, n_threads=NCPU, num_bins=50, flagbackup=False)
    print(f"ch{c}: flagged {100 * wt.ms_summary(TG2[c])['flag_chan'].mean():.1f} %")

# %% [markdown]
# ### B8.4 The 10 s image (`do_imaging.py`)
# The wsclean command is the pipeline's: 294 × 294 pixels of 65.3″ (4 per PSF), Briggs 0, `-minuv-l 10`,
# `-maxuv-l` = the longest baseline, a Tukey taper, `-interval 70 75` (5 × 2 s = 03:52:25.5–35.5),
# all 6 channels in one plane, `-pol IQUV` without `-join-polarizations`, no mask, `-auto-threshold 1`.
# The same image is also made from the copy without the D correction.

# %%
FINAL = {}
for c in CHANS:
    pcmd = wt.wsclean_commands(f"{PIPE_W}/logs/imaging_1133236216_ch_{c}.log")[0]
    pms = pcmd.split()[-1]
    FINAL[c] = {}
    for tag, ms in (("final", TG2[c]), ("no D", TG_NOPOL[c])):
        name = f"{WT}/imaging_ch{c}_{tag.replace(' ', '')}"
        cmd = " ".join(f"{name}" if i > 0 and pcmd.split()[i - 1] == "-name" else a for i, a in enumerate(pcmd.split()[:-1])) + " " + ms
        assert run_wsclean(cmd, "paircarswsclean") == 0
        FINAL[c][tag] = make_stokes_wsclean_imagecube(sorted(glob.glob(f"{name}*-[IQUV]-image.fits")), f"{name}-IQUV.fits")
        st = wt.image_stats(FINAL[c][tag])
        print(f"ch{c} {tag:6s}: peak {st['peak']:.0f} Jy/beam, flux {st['flux'] / 1e3:.2f} kJy, beam {st['bmaj']:.0f}″×{st['bmin']:.0f}″")
    pimg = glob.glob(f"{PIPE_O}/1133236216_target/imagedir_*_iquv/images/*freq_{CH[c].split()[0]}_*.fits")[0]
    print(f"      pipeline: peak {wt.image_stats(pimg)['peak']:.0f}, flux {wt.image_stats(pimg)['flux'] / 1e3:.2f} kJy")
    flux[c]["final 10 s image"] = wt.image_stats(FINAL[c]["final"])["flux"]
    flux[c]["final 10 s image, without the D correction"] = wt.image_stats(FINAL[c]["no D"])["flux"]

# %% [markdown]
# ### B8.5 Primary-beam correction (`single_image_mwapbcor.py:35 get_pbcor_image`)
# The FEE beam (hyperbeam) for the sweet-spot pointing `GRIDNUM`, unit dipole gains, at the metafits start
# time. It is interpolated over the sky (`--interpolated`) and applied as a full Jones matrix per pixel:
# B = J⁻¹ (instrumental Stokes) J⁻ᴴ. Leakage is not corrected in the image, because POLSELF = TRUE.
# The beam gain at the Sun is about 0.96 at both frequencies, so this step barely changes the ratio.

# %%
from paircars.pipeline.single_image_mwapbcor import get_pbcor_image
from paircars.utils.mwa_ploting_utils import save_in_hpc
HPC = {}
for c in CHANS:
    out = FINAL[c]["final"].replace(".fits", "_pbcor.fits")
    get_pbcor_image(FINAL[c]["final"], out, SUN_META, MWA_PB_file=f"{DATADIR}/mwa_full_embedded_element_pattern.h5",
                    sweet_spot_file=f"{DATADIR}/MWA_sweet_spots.npy",
                    leakage_file=f"{PIPE_O}/1133236216_target/caltables/selfcal_1133236216_ch_{c}.leakage",
                    interpolated=True, nthreads=NCPU)
    FINAL[c]["pbcor"] = out
    a, b = wt.image_stats(FINAL[c]["final"]), wt.image_stats(out)
    print(f"ch{c}: peak {a['peak']:.0f} -> {b['peak']:.0f} Jy/beam (beam gain at peak ≈ {a['peak'] / b['peak']:.3f})")
    flux[c]["beam-corrected"] = b["flux"]
    os.makedirs(f"{WT}/hpc", exist_ok=True)
    HPC[c] = save_in_hpc(out, outdir=f"{WT}/hpc")   # B8.6: helioprojective, solar north up

# %% [markdown]
# ### B8.6 Helioprojective map (`make_data_products.py`, `mwa_ploting_utils.py:708, 814`)
# The RA/Dec image header is turned into a helioprojective one (the reference pixel goes to Tx, Ty as seen
# from the MWA). The map is rotated by the solar P angle so north is up, and saved as `*_HPC.fits` in Jy/beam.

# %%
fig, ax = plt.subplots(2, 4, figsize=(15, 7.2))
for i, c in enumerate(CHANS):
    wt.show_image(ax[i, 0], FINAL[c]["no D"], 0, vmin=0, vmax=950, title=f"{CH[c]} without D")
    wt.show_image(ax[i, 1], FINAL[c]["final"], 0, vmin=0, vmax=950, title="with D (as the pipeline)")
    wt.show_image(ax[i, 2], FINAL[c]["pbcor"], 0, vmin=0, vmax=950, title="beam-corrected")
    d, h = wt.load_image(HPC[c], 0)
    ax[i, 3].imshow(d, origin="lower", cmap="inferno", vmin=0, vmax=950); ax[i, 3].set_title("helioprojective (pixels)")
plt.tight_layout()

# %% [markdown]
# ## B9. Summary: the flux of both channels after every step

# %%
rows = list(flux[76])
print(f"{'step':58s} {'97.28 MHz':>10s} {'98.56 MHz':>10s} {'ratio':>7s}")
for k in rows:
    a, b = flux[76][k], flux[77].get(k, np.nan)
    print(f"{k:58s} {a:10.0f} {b:10.0f} {b / a:7.3f}")
fig, ax = plt.subplots(figsize=(10, 3.5))
ax.plot([flux[77][k] / flux[76][k] for k in rows], "ko-")
ax.axhline(1, color="0.5", lw=0.7); ax.set_xticks(range(len(rows)), [k[:30] for k in rows], rotation=30, ha="right")
ax.set_ylabel("98.56 / 97.28 MHz"); plt.tight_layout()
