# %% [markdown]
# # P-AIRCARS calibration, step by step
#
# **4 December 2015, quiet Sun, MWA coarse channels 76 and 77 (97.28 and 98.56 MHz).**
# The Sun was observed in obsid 1133236216, from 03:50 to 03:54:52 UT. The calibrator, the radio galaxy
# Cen A, was observed right after it in obsid 1133236576, starting at 03:55:59 UT, for 112 s.
#
# P-AIRCARS is the pipeline that turns the raw MWA data of the Sun into calibrated images. This notebook
# repeats every step that P-AIRCARS 3.0.7 performs (upstream git commit `fd52fd4ce`, environment
# `paircars_up_env`), one at a time. It calls the same programs (CASA, wsclean, hyperdrive and QuartiCal)
# with the same settings. After each step it plots what changed, and it compares the result with the
# intermediate files that the pipeline kept in its run `1133236216_ch76-77_keep`. That run was made on
# 11 Dec 2026 with the options `--keep_backup --keep_calibrated_ms`, so that it kept those files, and with
# the interference in the Cen A data flagged (marked as bad).
#
# The two coarse channels are followed side by side because they show the problem found on 11 Dec. After the
# Cen A calibration and after the intensity self-calibration they agree. The polarisation self-calibration
# then raises 98.56 MHz by a factor 1.39 and 97.28 MHz by a factor 1.10 (B7).
#
# **Numbering.** The sections have the same numbers as Part B of the written walkthrough
# (`docs/paircars-walkthrough-dec4.md`), so B3.4 here is B3.4 there. B1 and B6 have no cell of their own;
# B6 runs inside B5.3.
#
# **Where to run it.** On this Mac, start `walkthrough/mac/jupyter.sh`. It runs P-AIRCARS in the Colima
# container, in the environment `paircars_nb`, with the same P-AIRCARS commit as on calculon (`fd52fd4ce`) and
# with the data copied to `P-AIRCARS-data/walkthrough/paircars`. On calculon, run
# `sbatch ~/mwa/walkthrough/jupyter_calculon.sbatch`. In both cases choose the kernel *P-AIRCARS walkthrough
# (paircars_nb)*. The notebook only reads its input files; everything it makes is written to `<P>/walkthrough/`.
#
# | Part | What it covers | P-AIRCARS code |
# |---|---|---|
# | 1 | The raw data and the metafits files | `master_flow.py` |
# | 2 | Cen A: select the data, flag, sky model, two rounds of bandpass, cross-hand phase, interpolation, attenuation | `flows.py` (basic calibration), `basic_cal.py`, `import_model.py`, `crossphasecal.py` |
# | 3 | Sun: the snapshots used for self-calibration, and applying the Cen A tables to them | `do_target_split.py`, `do_apply_basiccal.py` |
# | 4 | Intensity self-calibration, 10 rounds | `do_selfcal.py`, `selfcal_utils.py` |
# | 5 | Polarisation self-calibration: round 0 in full, and the change in flux | `selfcal_utils.py`, `calibration.py:977` |
# | 6 | The 10 s image of the Sun: select the data, apply the tables, flag, image, beam correction, solar coordinates | `do_apply_selfcal.py`, `flagging.py`, `do_imaging.py`, `single_image_mwapbcor.py`, `make_data_products.py` |
# | 7 | Summary: the flux of both channels after every step | |
#
# Line numbers refer to the P-AIRCARS source on calculon, in `~/paircars/P-AIRCARS-upstream/paircars/`.
# "Not confirmed" marks something that reading the code suggests but that this notebook does not test.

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
print(f"P-AIRCARS reads its sky model and beam files from {DATADIR}.\n"
      f"The pipeline's intermediate files are in {PIPE_W}.\n"
      f"This notebook writes its own files to {WT}.")

# %% [markdown]
# ## B2. The raw data
#
# ### B2.1 The metafits files
# Every observation comes with a **metafits** file that lists its setup: pointing, frequencies, receiver
# settings and the tiles known to be broken (A6). Two of its entries matter later for the flux scale:
# * `ATTEN_DB`, the receiver attenuation (A8). The Sun is observed with more attenuation than Cen A, so that the
#   receivers do not saturate. P-AIRCARS undoes the difference with a single factor (B3.6).
# * The flagged tiles, the tiles marked as broken (in the table `TILEDATA`, the rows with `Flag == 1`).
#
# The cell prints these values for both observations and draws the figure. (a, b) The tile positions, with the
# flagged tiles marked: 10 in the Sun's file, and Tile153 in addition only in Cen A's. (c, d) The 16 dipole
# delays that steer each tile's beam. (e) The header values that are used later.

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
# ### B2.2 The measurement sets
# A **measurement set** (MS) is the file format that holds the **visibilities**, the measured correlations
# of the signals of two tiles (A2, A6). It is a table with one row per **baseline** (a pair of tiles) and time
# step. Both measurement sets here hold the pair of coarse channels 76 and 77, which is 16 fine channels of
# 160 kHz. The Sun was recorded in 0.5 s steps, Cen A in 4 s steps. In the copy of the Cen A data, four fine
# channels are flagged at every time: 98.0, 98.16, 98.8 and 98.96 MHz. They carry interference from the FM
# radio band that is present only in the Cen A observation (found on 10 Dec).
#
# The cell prints what each file holds and draws the figure. (a) One cell of the DATA column: one baseline and
# one time step, with 16 fine channels × 4 correlations. (b) The time steps of both measurement sets. (c) The
# shape of the table: 8256 rows per time step. (d) The flagged fraction per fine channel.

# %%
s_sun = wt.describe_ms(SUN_MS, "The Sun's measurement set")
s_cal = wt.describe_ms(CAL_SRC, "The Cen A measurement set")
wt_figs.fig_b2_2(SUN_MS, CAL_SRC, wt.table);

# %% [markdown]
# ### B2.3 Raw spectra on short baselines
# The quiet Sun is about 30′ across. Baselines of 10–100 m barely resolve it, that is, they hardly see any of
# its structure, so the amplitude of their visibilities follows the Sun's total flux. The cell plots this
# amplitude against frequency for both observations. The values are in raw correlator units, because nothing
# has been calibrated yet.
#
# **Which baselines resolve the Sun.** A baseline of length B responds to structure of angular size about
# λ/B, where λ is the wavelength (A2). Here λ ≈ 3.1 m (98 MHz). The table gives the fraction of the total flux
# that a baseline still sees, for two textbook models of a Sun 30′ across. These are models, not
# measurements from these data.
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
# The real Sun lies between the two models. Near 100 MHz it is often larger than 30′, which moves every number
# toward shorter baselines. In these data the raw amplitude falls to 0.5 at about 180 m and reaches the noise
# beyond about 300 m. A uniform disk about 45′ across fits this shape best. This comes from raw data and is
# not a measurement of the size (see Figure B2.3 of the document). To see detail of size s, one needs baselines
# of B ≈ λ/s: 10′ needs about 1 km, and 4′ needs about 2.6 km, which is about the longest baseline of the 2015
# array (about 3 km). 1′ would need about 10 km.
#
# **Why arrays have many short baselines at all.** An example is the dense core of SKA-Low, where about half
# of the 512 stations lie within about 1 km. The reason is that not all astronomical objects are small:
# * The main target of SKA-Low, the 21-cm signal of hydrogen from the Epoch of Reionisation, covers the whole
#   sky with structure from arcminutes to degrees. At 50–200 MHz, those scales are seen by baselines of about
#   10–300 m. The MWA has a dense core for the same reason.
# * Faint extended emission, such as Galactic synchrotron emission, supernova remnants, the halos and relics of
#   galaxy clusters, the lobes of Cen A and the Sun, needs sensitivity to surface brightness. That sensitivity
#   comes from a densely filled core.
# * An interferometer sees only the scales that its baselines sample. Without short baselines, large
#   structure is not blurred but missing; radio astronomers say it is "resolved out".
# * The core also helps for compact sources. Every baseline adds sensitivity. The signals of the core can be
#   added into one combined (beam-formed) station with a wide beam, which is used to search for pulsars and
#   transients. And the stations of the core see nearly the same ionosphere, which helps the calibration.

# %%
fig, ax = plt.subplots(1, 2, figsize=(11, 3.4))
for a, ms, name in ((ax[0], SUN_MS, "Sun"), (ax[1], CAL_SRC, "Cen A")):
    a.plot(wt.ms_summary(ms)["freq"], wt.stokes_i_short(ms, "DATA", nmax=500_000), "o-k")
    a.set_title(f"{name}: raw Stokes I amplitude |(XX+YY)/2|, baselines 10-100 m"); a.set_xlabel("frequency (MHz)")
    a.axvspan(96.64, 97.92, color=COL[76], alpha=0.1); a.axvspan(97.92, 99.2, color=COL[77], alpha=0.1)
plt.tight_layout()

# %% [markdown]
# ### B2.4 How much to average, as chosen by the master flow (`master_flow.py` 875–950)
# **The master flow.** The main program of P-AIRCARS is the function `master_control` in
# `paircars/pipeline/master_flow.py` (2,232 lines). It reads the input data and the settings, decides things
# such as how much to average and which calibrations to run, and then starts each step in turn: flagging,
# calibration, self-calibration and imaging. Lines 875–950 are the part that sets the averaging.
#
# **Prefect.** `master_control` is a *Prefect flow*. Prefect is a general Python library for workflows; it is
# not astronomy software. A function marked `@flow` is a pipeline, and the functions marked `@task` are its
# steps. Prefect logs each run and each step, repeats steps that fail, and shows the progress in a web page.
# P-AIRCARS also uses Prefect together with Dask (`DaskTaskRunner`) to run many steps at the same time, for
# example one per channel, on the cores of one machine or on several Slurm nodes. This notebook does not use
# Prefect. It calls the same functions directly, one after another.
#
# **Smearing.** Averaging the data in time or in frequency blurs sources away from the image centre. This is
# called smearing.
#
# *What a baseline measures.* A baseline B metres long, at wavelength λ, responds to a pattern of stripes on the
# sky, like a grating, with the stripes λ/B radians apart. Radio astronomers call these stripes fringes. The
# visibility says how much of the sky's brightness lines up with the stripes. The **uv point** (u, v) is the
# baseline as seen from the source, measured in wavelengths, so its length is B/λ. For the longest baseline,
# B/λ = 2869 m / 3.06 m ≈ 937 wavelengths, and the stripes are 3.7′ apart. At the image centre, which is
# called the *phase centre*, every pattern has a stripe. A source 41′ from the centre sits on stripe 11.
# * *Bandwidth smearing.* One fine channel (160 kHz here; a coarse channel is 1.28 MHz) contains a range of
#   wavelengths, and so a range of stripe spacings. They behave like rulers with slightly different ticks laid
#   down from the same zero: they agree near zero and disagree far away. Averaging over the channel therefore
#   partly cancels a distant source, and stretches it along the line towards the centre. Only the spacing of
#   the stripes changes, not their direction. Here 160 kHz is 0.16 % of 98 MHz, so stripe 11 moves by 0.018 of
#   a stripe, which is negligible. Averaging over a whole coarse channel would move it by 0.14.
# * *Time smearing.* As the Earth turns, the stripe pattern rotates about the centre. Averaging adds rotated
#   copies of the pattern, which disagree further out, this time along a circle around the centre. During the
#   291 s observation the uv point of the longest baseline moves by 9 wavelengths, about 1 % of its length
#   (panel b of the first figure below). During one 2 s step it moves by 0.06 wavelengths.
#
# The second figure below simulates both kinds of smearing on a point source, with the baselines of this
# observation.
#
# **Which loss is limited.** Smearing spreads the flux of a source over a larger patch, so its *peak
# brightness* in the image drops, while its total flux stays the same. P-AIRCARS (`utils/calibration.py`
# 670–762) computes the longest averaging that keeps this loss of peak brightness below about 10 % (the factor
# `R = 0.9` in the code), for a source at the edge of a region twice the solar diameter. It adds a second limit
# for time: features on the Sun drift by about 2.5″ per minute, and the drift during one averaging step is kept
# below half a resolution element. It then caps the result at 160 kHz and 2 s. The cell below prints the three
# limits. Here the Earth's rotation allows about 98 s, the channel width allows about 3 MHz, and the solar
# motion allows about an hour, so the caps of 2 s and 160 kHz decide.
#
# The first figure below shows this. (a, b) How far the longest baseline moves in the uv plane during the
# observation, and that a 2 s step is a tiny part of that. (c, d) How much of its peak brightness a source at
# the edge of the region keeps for a given averaging time or channel width, with the P-AIRCARS limits and the
# values that are used.
#
# **Quack: dropping the start and end of the observation.** The first and last data of an observation can be
# bad. For this observation of the Sun:
# * The metafits file says `QUACKTIM = 0.5`, which it describes as "seconds of bad data after observation
#   starts".
# * In the measurement set from the archive, the first 0.5 s step is fully flagged, and its amplitude on short
#   baselines is 2.7 times that of the steps after it. The last two steps (1 s) are fully flagged too, with an
#   amplitude 1.3 times higher (the last of the three figures below).
# * We have not checked why these steps are bad. A likely reason at the start is that the analogue beamformer
#   of each tile switches to the new pointing as the observation begins, so that the first step mixes data from
#   before and after the switch.
#
# P-AIRCARS is more cautious than the archive. It flags 4 s at the start and 4 s at the end, about 9 s of 291 s
# (3 %). This matters because the reset (B2.5) removes the archive's flags, including those on the bad steps.
# CASA calls this kind of flagging *quack* (`flagdata(mode='quack')`); the name is just CASA's word for it.
# P-AIRCARS flags 4 s at each end (`quackmode='beg'` and `'endb'`, `pipeline/flagging.py` 156–191). With time
# steps of 0.5 s that is `quack_timestamps = int(4 s / 0.5 s) = 8` time steps. The function `get_timeranges`
# also leaves them out when it chooses which data to copy into a new file: it drops quack + 1 = 9 time steps at
# each end (B3.1).
#
# The averaging that is finally used: none in frequency, because the data are already at 160 kHz, and 2 s in
# time, only for the data of the final image (B8).
#
# **Why average at all.** The data could be used at full resolution. Averaging only saves data volume and
# computing time.
# * Volume: these 2 coarse channels for 296 s, at 160 kHz and 0.5 s, take 4.2 GB. All 24 coarse channels
#   would take about 50 GB for one 5-minute observation, and about 200 GB at the 40 kHz that the correlator
#   recorded.
# * Time: the cost of imaging (of gridding, the step that puts the visibilities on a grid) grows with the
#   number of visibilities, and self-calibration images the data many times.
# * Averaging to steps shorter than one image costs nothing. Each final image here covers 10 s (B8), so
#   averaging from 0.5 s to 2 s before imaging gives the same 10 s image from 4 times fewer visibilities, as
#   long as the smearing is small, which it is.
# * The data arrive already averaged: the correlator recorded 40 kHz channels, and the archive averaged them
#   to 160 kHz.
# * Full resolution matters when the Sun changes faster than the averaging time, for example in bursts that
#   last less than a second. One then images at 0.5 s and accepts the cost (P-AIRCARS option
#   `--image_timeres`).

# %%
from paircars.utils.calibration import calc_time_smearing_timewidth, max_time_solar_smearing
print(f"Bandwidth smearing allows channels up to {calc_bw_smearing_freqwidth(SUN_MS)} MHz wide; 0.16 MHz is used.")
print(f"The Earth's rotation allows averaging up to {calc_time_smearing_timewidth(SUN_MS)} s.")
print(f"The motion of features on the Sun allows averaging up to {max_time_solar_smearing(SUN_MS)} s; 2 s (the cap) is used.")
QUACK = int(4.0 / 0.5)
print(f"The quack flags {QUACK} time steps of 0.5 s at each end of the observation.")
wt_figs.fig_smearing(SUN_MS, wt.table);
wt_figs.fig_smearing_sim(SUN_MS, wt.table);
wt_figs.fig_quack(SUN_MS, wt.table);


def one_chunk(chunks, what):
    """get_timeranges returns chunks (one MS per chunk in the pipeline), each a list of 'start~end' ranges.
    Here every split is a single chunk; stop if that is not so."""
    print(f"{what}: the data are taken as {len(chunks)} piece(s) (one file each); the number of time ranges per piece is {[len(c) for c in chunks]}.")
    assert len(chunks) == 1, chunks
    return ",".join(chunks[0])

# %% [markdown]
# ### B2.5 Clear all flags and reset the weights (`master_flow.py:954`, `casatasks.py:39 reset_weights_and_flags`)
# Before anything else, P-AIRCARS **removes every flag in the input measurement set** and resets its
# **weights** (how much each visibility counts, A6). It skips this only if the measurement set
# carries a marker file called `.reset`. For the Sun this clears every flag in the raw data, including those on
# the 10 tiles that the observatory marked as broken. Those tiles therefore take part in the self-calibration,
# and they are flagged again only in the data of the final image (B8.3). The copy of the Cen A data carries
# `.reset`, so its flags, the four interference channels, are kept.
#
# The pipeline does this on its input file itself. Here it is done on a copy of the Sun's measurement set
# (4.3 GB, made only once). The pipeline run we compare with (the keep run) also worked on such a copy
# (`data/1133236216_ch76-77_keep`). The cell prints what the Sun's file holds before and after the reset.

# %%
from paircars.utils.casatasks import reset_weights_and_flags
SUN_IN = f"{WT}/input/1133236216_ch76-77.ms"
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
# The figure shows the flags before and after the reset. Left, per tile: before the reset, the 10 broken tiles
# were fully flagged (red), and every other tile was 8 % flagged. That 8 % is its baselines to those 10 tiles.
# Right, per 0.5 s step: before the reset, 15.4 % of the data were flagged, and the bad first and last steps
# were fully flagged. After the reset nothing is flagged. The quack (B2.4) flags those steps again later.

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
print(f"The Cen A data kept for calibration (CASA time range): {tr_cal}\n")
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
ax[2].axvline(36.3, color="k", lw=0.6); ax[2].text(38, 50, "36.3 λ: shorter\nbaselines flagged", fontsize=7)
plt.tight_layout()

# %% [markdown]
# ### B3.3 The sky model of Cen A (`import_model.py:51 import_hyperdrive_model`)
# A **sky model** is a list of sources with their positions and fluxes, from which one can compute the
# visibilities that the telescope should have measured. P-AIRCARS does not use a standard flux of Cen A alone.
# Instead, the program **hyperdrive** (`vis-simulate`) computes the visibilities of the whole sky: the
# brightest 1000 sources near the pointing in the GLEAM-X sky model (`GGSM.txt`), as seen through the MWA's FEE
# model of the tile beam (A7), in steps of 160 kHz and 10 s. P-AIRCARS then copies the result, row by row, into
# the column `MODEL_DATA`. The model is therefore the *apparent* sky, the sky as weakened by the tile beam,
# given in the four correlations XX, XY, YX and YY.
#
# Not confirmed (from reading the code): hyperdrive is not told the start time of the selected data. It may
# therefore compute the model from the start of the observation (03:55:59), while the data start at 03:56:39.
#
# The cell prints whether hyperdrive succeeded and draws the figure. (Left and middle) The amplitude of the XX
# correlation against baseline length, in fine channel 2 of each coarse channel: the raw data in grey and the
# model in colour. (Right) For each fine channel, the median Stokes I amplitude on baselines of 112–3000 m, for
# the model and for the raw data multiplied by 2.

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
# ### B3.4 Bandpass, first round (`basic_cal.py` 112–163, 296–482)
# The **bandpass** is the correction factor of each tile as a function of frequency (A7). P-AIRCARS solves it
# directly, without first solving for a gain that is the same at all frequencies. The solution has one complex
# number per tile, fine channel and feed (polarisation), for the whole 32 s at once, found by comparing the data
# with the model. The settings are:
# * `uvrange = 36.3~972.8λ`: only baselines from 36.3 to 972.8 wavelengths are used (B3.2);
# * `solint = inf`: one solution for all the data, with no change in time (`solint` is the solution interval);
# * `refant` = the first tile with data. The **reference tile** has its phase set to zero, because only phase
#   differences between tiles can be measured;
# * `solnorm = False`: the gains are not rescaled, so they keep the flux scale;
# * `minsnr = 3`: solutions with a signal-to-noise ratio below 3 are flagged.
#
# The table is then applied with CASA `applycal` (in the mode calflag, which also flags data whose solution is
# flagged). It writes the corrected data into the column CORRECTED_DATA. After that comes a **flagging step
# after calibration**, on the **residual**, the corrected data minus the model (`CORRECTED − MODEL`). It uses
# CASA's flagger `rflag`, which flags points more than 6σ (6 standard deviations) from the local scatter, and
# then `extend` (B3.2, pass 4).
#
# The first round is used only to find bad data. But the flagging function
# `single_ms_flag(restore_flag=True)` (`pipeline/flagging.py:121`) first **removes every flag in the
# measurement set** and then flags only what rflag finds. The flags of B3.2 on broken tiles, from tfcrop and
# on baseline length are lost, and so are the interference flags we set by hand. The plot shows the flags per
# fine channel before and after this step, and the amplitude of the first-round bandpass.

# %%
REFANT = str(int(np.argmax(wt.flag_per_antenna(CAL[76])[0] < 1)))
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
                   flag_backup=False, n_threads=NCPU)   # restore_flag=True by default: unflag everything first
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
# ### B3.5 Bandpass, second round, and the cross-hand phase (`basic_cal.py`, `crossphasecal.py:168`)
# The second round solves the bandpass again **from the raw data in the column DATA**, with the same settings
# as B3.4. The first round only changed the flags.
#
# It then measures the **cross-hand phase**: one phase per fine channel, the same for all tiles. Each tile has
# two feeds, X and Y, and a delay between their signal paths rotates the phase of the correlations XY and YX
# (A5). The cross-hand phase is measured from XY and YX against the model, which assumes that Cen A is
# unpolarised. It is written as a bandpass-type table, `kcrosscal`. No leakage (the part of one polarisation
# that shows up in another, A7) is solved here.
#
# The four plots: (1) the bandpass amplitude of the X feed for every 9th tile; (2) the median bandpass
# amplitude of this notebook against the pipeline's; (3) the cross-hand phase in degrees; (4) the calibrated
# data divided by the model, on baselines of 112–3000 m.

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
    ax[1].plot(f, np.nanmedian(np.abs(pipe["g"]), axis=(0, 2)), "x--", color="k", label="pipeline" if c == 76 else None)
    ax[2].plot(f, np.degrees(np.angle(wt.read_cal(KCROSS[c])["g"][0, :, 0])), "o-", color=COL[c])
    ax[3].plot(f, wt.stokes_i_short(CAL[c], "CORRECTED_DATA", 112, 3000) / wt.stokes_i_short(CAL[c], "MODEL_DATA", 112, 3000),
               "o-", color=COL[c], label=CH[c])
ax[0].set_title("Bandpass amplitude, X feed, every 9th tile"); ax[1].set_title("Median bandpass amplitude:\nthis notebook and the pipeline"); ax[1].legend(fontsize=7)
ax[2].set_title("Cross-hand phase (degrees)"); ax[3].set_title("Calibrated data / model, baselines 112-3000 m"); ax[3].axhline(1, color="k", lw=0.6)
for a in ax:
    a.set_xlabel("frequency (MHz)")
plt.tight_layout()

# %% [markdown]
# ### B3.6 Join the two coarse channels and correct for the attenuation (`calibration.py:154, :1089`)
# * The function `interpolate_bpass` puts the tables of the two coarse channels together, 12 fine channels in
#   all. It fills every flagged entry by straight-line interpolation from its neighbours in frequency, the real
#   and imaginary parts separately. It then **clears all flags**. A tile that is flagged everywhere gets the
#   gain 1.
# * The function `scale_bandpass` multiplies the gains by `10**(-(ATTEN_sun − ATTEN_cal)/20)` = 10^(−13/20) =
#   0.224. Applying a table divides each visibility by the gains of its two tiles, so by |g|². The Sun's data
#   therefore go up by 1/0.224² = 19.95, which is exactly the 13 dB of extra receiver attenuation the Sun was
#   observed with (A8).
#
# These are the tables that are applied to the Sun. The cell prints the names of the new tables and the
# factor, and plots the median bandpass amplitude before and after the interpolation, and after the scaling,
# next to the pipeline's table.

# %%
for c in CHANS:
    for t, src in ((f"{WT}/calibrator_1133236576_ch_{c}.bcal", BCAL2[c]), (f"{WT}/calibrator_1133236576_ch_{c}.kcrosscal", KCROSS[c])):
        shutil.rmtree(t, ignore_errors=True); shutil.copytree(src, t)
B = [f"{WT}/calibrator_1133236576_ch_{c}.bcal" for c in CHANS]
K = [f"{WT}/calibrator_1133236576_ch_{c}.kcrosscal" for c in CHANS]
before = {c: wt.read_cal(B[i]) for i, c in enumerate(CHANS)}
print(f"Joined and interpolated the bandpass tables (tables: {interpolate_bpass(B, overwrite=True)}) "
      f"and the cross-hand phase tables (tables: {interpolate_bpass(K, overwrite=True)}).")
BATT = {c: scale_bandpass(B[i], ATT_CAL, ATT_SUN) for i, c in enumerate(CHANS)}
print(f"Multiplied the bandpass gains by {10 ** (-(ATT_SUN - ATT_CAL) / 20):.4f} to undo the {ATT_SUN - ATT_CAL} dB of extra attenuation on the Sun.")
print("\n".join(f"   Channel {k} ({CH[k]}): the scaled table is {t}" for k, t in BATT.items()))
fig, ax = plt.subplots(1, 2, figsize=(11, 3.3))
for i, c in enumerate(CHANS):
    f = before[c]["freq"]
    ax[0].plot(f, np.nanmedian(np.abs(before[c]["g"]), axis=(0, 2)), "o--", color=COL[c], alpha=0.5, label=f"{CH[c]} before")
    ax[0].plot(f, np.nanmedian(np.abs(wt.read_cal(B[i])["g"]), axis=(0, 2)), "o-", color=COL[c], label="interpolated")
    ax[1].plot(f, np.nanmedian(np.abs(wt.read_cal(BATT[c])["g"]), axis=(0, 2)), "o-", color=COL[c], label=f"this notebook {CH[c]}")
    ax[1].plot(f, np.nanmedian(np.abs(wt.read_cal(f"{PIPE_O}/calibrators/caltables/calibrator_1133236576_ch_{c}.bcal.att14.0")["g"]), axis=(0, 2)),
               "x--k", label="pipeline" if c == 76 else None)
ax[0].set_title("Median bandpass amplitude before and after interpolation"); ax[1].set_title("Median bandpass amplitude × 0.224 (attenuation)")
for a in ax:
    a.legend(fontsize=7); a.set_xlabel("frequency (MHz)")
plt.tight_layout()

# %% [markdown]
# ### B3.7 Check: an image of Cen A (not a pipeline step)
# P-AIRCARS never makes an image of the calibrator. We make one here, to see whether the Cen A calibration
# (B3.5) makes sense. The imaging program wsclean images three things:
# * the calibrated data (the column CORRECTED_DATA) with all baselines;
# * the same data, only on the baselines the model is valid for (36–973 wavelengths, B3.2);
# * the GLEAM-X model (the column MODEL_DATA) on the same baselines.
#
# The settings are: Stokes I (total intensity, A5), Briggs 0 weighting (a middle way between weighting all
# visibilities equally and favouring the sparse long baselines), 1600 × 1600 pixels of 1′ (27° across), and
# no primary-beam correction (no correction for the sensitivity of the tile beam across the field).
#
# What to look for. On 36–973 wavelengths the data should match the model. In the run described in the
# document they agree within 8 % at 97.28 MHz and within 3 % at 98.56 MHz, with peaks of 325–330 Jy/beam
# against 334 Jy/beam in the model. With all baselines, the large outer lobes of Cen A appear, with about
# 3000 Jy within 5° against about 680 Jy. The short baselines see these lobes, and the model leaves them out.
#
# The cell prints, for each coarse channel, the peak and the flux within 5° of the three images, the ratio of
# data to model, and the scatter (rms) of the residual image, the image of what is left after cleaning.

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
    print(f"Channel {c} ({CH[c]}): peak {pd:.0f} Jy/beam with all baselines, {pu:.0f} Jy/beam on 36-973 wavelengths, "
          f"{pm:.0f} Jy/beam in the model. Flux within 5°: {fd:.0f} Jy with all baselines, {fu:.0f} Jy on 36-973 wavelengths, "
          f"{fm:.0f} Jy in the model (data / model = {fu / fm:.3f}). The residual image scatters by {rms:.2f} Jy/beam (rms).")

# %% [markdown]
# ## B4. The data used for self-calibration
#
# **Self-calibration** improves the calibration using the target itself: one makes an image of the Sun, takes
# it as the model, solves for the tile gains against that model, and repeats (A7). This part prepares the data
# for it.
#
# ### B4.1 Five snapshots, one per minute (`do_target_split.py`, `ms_metadata.py:66`)
# Self-calibration does not use the 10 s that one asks the pipeline to image (option `--timerange`). It samples
# the whole observation instead. After the quack has removed the start and the end (B2.4), it takes **one
# 0.5 s time step every 60 s**, up to 240 s. 60 s is the solution interval of the gains, the time over which
# one gain solution is found. This gives 5 snapshots, from 03:50:05.75 to 03:54:05.75. The program `chgcentre`
# then moves the **phase centre**, the sky direction the visibilities refer to and the centre of the image,
# to the Sun (`move_to_sun`). The Sun's position is computed with astropy (the Sun in the GCRS frame) at the
# middle time.
#
# Reading the 4.3 GB measurement set takes several minutes. The cell prints the time ranges, the Sun's position
# and what each new file holds.

# %%
tr_sc = one_chunk(get_timeranges(SUN_MS, 60, 0.5, quack_timestamps=QUACK, max_time_chunk=240), "self-cal")
print(f"The self-calibration snapshots (CASA time ranges): {tr_sc}")
SC = {}
for c in CHANS:
    out = f"{WT}/{SCNAME.format(c=c)}.ms"
    shutil.rmtree(out, ignore_errors=True)
    t0 = time.time()
    mstransform(vis=SUN_MS, outputvis=out, spw=SPW[c], timerange=tr_sc, datacolumn="data",
                correlation="", timeaverage=True, timebin="2.0s", chanaverage=False, chanbin=1)
    initweights(vis=out, wtmode="ones", dowtsp=True)
    flagdata(vis=out, mode="clip", clipzeros=True, datacolumn="data", flagbackup=False)
    print(f"Channel {c} ({CH[c]}): copied the snapshots into a new file in {time.time() - t0:.0f} s. "
          f"The Sun's J2000 position at the middle of the data (RA and Dec, as text and in degrees): {radec_sun(out)}.")
    move_to_sun(out, ncpu=NCPU)
    SC[c] = out
    wt.describe_ms(out, f"This notebook's self-calibration file for channel {c} ({CH[c]})")

# %% [markdown]
# ### B4.2 Apply the Cen A tables (`do_apply_basiccal.py:171`)
# CASA `applycal` applies the two tables from Cen A to the Sun: the bandpass multiplied by 0.224 (B3.6) and
# the cross-hand phase (B3.5). The settings are
# `applycal(gaintable=[bandpass ×0.224, cross-hand phase], interp linear, applymode=calflag, calwt=False)`:
# the tables are interpolated linearly, data whose solution is flagged are flagged too (calflag), and the
# weights are not changed (`calwt=False`). The raw correlator counts become Jy, on the flux scale of Cen A in
# the GLEAM-X model. On short baselines the Sun then has about 24 kJy at both frequencies.
#
# P-AIRCARS has a second way to set the flux scale, from a reference bandpass of the MWA. It is **not** used
# here. The self-calibration file now carries the marker `.applied_sol`, so the switch `fluxscale_mwa` stays
# False (`do_selfcal.py:226`).
#
# The plots: (left) the Sun's Stokes I amplitude on baselines of 10–100 m, raw (multiplied by 45), after the
# Cen A tables, and the pipeline's values; (right) this notebook's values divided by the pipeline's. The cell
# also prints the Sun's flux after this step.

# %%
for c in CHANS:
    applycal(vis=SC[c], gaintable=[BATT[c], K[CHANS.index(c)]], gainfield=[], applymode="calflag",
             interp=["linear,linear", "linear,linear"], calwt=[False, False], flagbackup=False)
fig, ax = plt.subplots(1, 2, figsize=(11, 3.3))
for c in CHANS:
    f = wt.ms_summary(SC[c])["freq"]
    raw, cor = wt.stokes_i_short(SC[c], "DATA"), wt.stokes_i_short(SC[c], "CORRECTED_DATA")
    pipe = wt.stokes_i_short(f"{PIPE_W}/{SCNAME.format(c=c)}.ms", "CORRECTED_DATA")
    ax[0].plot(f, raw * 45, "o--", color=COL[c], alpha=0.5, label=f"raw × 45, {CH[c]}")
    ax[0].plot(f, cor, "o-", color=COL[c], label="after the Cen A tables")
    ax[0].plot(f, pipe, "x", color="k", label="pipeline" if c == 76 else None)
    ax[1].plot(f, cor / pipe, "o-", color=COL[c], label=CH[c])
    flux[c]["Sun after Cen A cal (short baselines)"] = float(np.nanmedian(cor[1:5]))
ax[0].set_title("Sun, Stokes I amplitude (Jy), baselines 10-100 m"); ax[0].legend(fontsize=7); ax[1].set_title("This notebook / pipeline"); ax[1].legend(fontsize=7)
for a in ax:
    a.set_xlabel("frequency (MHz)")
plt.tight_layout()
print("\n".join(f"Channel {k} ({CH[k]}): after the Cen A tables the Sun has {flux[k]['Sun after Cen A cal (short baselines)'] / 1e3:.1f} kJy "
                f"on baselines of 10-100 m (median of the four middle fine channels)." for k in CHANS))

# %% [markdown]
# ## B5. Intensity self-calibration (`do_selfcal.py:73`, `selfcal_utils.py:1239 selfcal_round`)
#
# "Intensity" means that this step uses only Stokes I, the total intensity, and treats the X and Y feeds
# separately, with one gain each. There are 10 rounds of self-calibration (A7) per coarse channel.
#
# ### B5.1 Imaging settings
# The data with the Cen A tables applied (CORRECTED_DATA) are copied into a new measurement set, so that its
# column DATA now holds the calibrated data. The image is 224 × 224 pixels. A pixel is one third of the
# **PSF**, the point spread function, the image that the array makes of a point source (A2): 88.3″ at
# 97.28 MHz and 87.1″ at 98.56 MHz. The image covers a field of 2 × 9600″. Cleaning, the step that turns the
# image into a model made of components, uses blobs of several sizes (multiscale clean); here the sizes are 0,
# 3, 9 and 13 (97.28 MHz) or 14 (98.56 MHz) pixels, and the largest is capped at the solar radius. The gains
# are solved on baselines from 10 wavelengths up to 3000 m expressed in wavelengths, which is 972.8 wavelengths
# at 97.28 MHz and 985.6 wavelengths at 98.56 MHz.
#
# The cell prints these settings, the start of the wsclean command the pipeline used in round 0, and the
# schedule of the 10 rounds as the pipeline logged it (B5.4).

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
    print(f"Channel {c} ({CH[c]}): the PSF is {calc_psf(INT[c])}″ wide, a pixel is {cell}″, the field of view is "
          f"{calc_field_of_view(INT[c])}″, and the gains are solved on baselines {UVR_SC[c]} (CASA notation).")
    print(f"   The pipeline's wsclean command in round 0 began: {CMDS_INT[c][0][:160]} ...")
print("\nThe schedule of the self-calibration rounds, as the pipeline logged it for channel 77 (98.56 MHz):")
for r in SCHED[77]:
    print(f"   Round {r['round']}: solve {'phase only' if r['calmode'] == 'p' else 'amplitude and phase'} (calmode {r['calmode']}), "
          f"clean down to {r['threshold']}σ" + ("; wsclean continues the previous round's clean (-continue)." if "-continue" in CMDS_INT[77][r["round"]] else "."))

# %% [markdown]
# ### B5.2 Starting model and position: a Gaussian disc (`selfcal_utils.py:199, 251`)
# Self-calibration does not know by itself where the source should be (A7). The first step therefore starts
# from a model instead of an image. The model is a round Gaussian at the phase centre (the Sun's optical
# position). Its full width at half maximum (FWHM) is the diameter of the radio Sun, and its flux comes from a
# formula (a polynomial in frequency) for the flux of the quiet Sun, about 28 kJy here. CASA `gaincal` then
# solves for the phases only, on baselines shorter than 100 wavelengths (`uvrange < 100 λ`) and with one
# solution for all the data (`solint = inf`). This shifts the data to match the model. It only places the
# first image and the **mask** on the Sun; round 0 then solves again from scratch.
#
# The mask is the region where cleaning is allowed: a 50′ circle centred on the brightest point of the dirty
# image, the image before any cleaning (`image_utils.py:19`). Cleaning outside it is not allowed, so noise far
# from the Sun does not enter the model.
#
# The plots show the amplitude against baseline length for each coarse channel: the data in grey and the
# Gaussian model in colour.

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
# ### B5.3 One round of self-calibration, written out
# Each round follows the schedule printed in B5.1, as the pipeline logged it, in these steps:
# 1. The model is cleared (CASA `delmod`), unless this round continues the clean of the previous round
#    (wsclean option `-continue`).
# 2. **wsclean** images CORRECTED_DATA and cleans inside the mask down to the round's threshold
#    (`-auto-threshold`, first 5σ, then 4σ, then 3σ, where σ is the noise of the image). It writes the clean
#    model into MODEL_DATA. In phase-only rounds, negative model components are not allowed (`-no-negative`).
#    The flags that the previous round set in step 8 are still in place during this imaging.
# 3. From round 5 on, after the imaging, the flags saved before the previous round's step 8 are put back, so
#    that the gains are solved without the flags of step 8 (`selfcal_utils.py:1667`).
# 4. **gaincal** solves the gains against that model. It always starts from DATA, so the solutions do not
#    build on each other: each round's table is complete on its own. The settings are `solint = 60s` (one
#    solution per snapshot) and `solnorm = True`. The mode (`calmode`) is phase only (p) in rounds 0–3, and
#    amplitude and phase (ap) after that.
# 5. CASA `rflag` flags outliers in the gain table (at 5σ). Then **each feed's gains are divided by their median
#    amplitude** (`selfcal_utils.py:1820`). This keeps the flux scale of Cen A: self-calibration may change the
#    shape of the image, but not its total flux.
# 6. In amplitude-and-phase rounds, a **bandpass** is solved too (`solint = inf`, `solnorm = True`), with the
#    same flagging and the same division by the median.
# 7. `applycal` (in the mode calonly, which does not flag data) writes the corrected data into CORRECTED_DATA.
#    Visibilities that are exactly zero are then flagged (`clip`).
# 8. From round 4 on, the residual (data minus model) is flagged in the **uv plane** (`selfcal_utils.py:154`).
#    The baselines are grouped by length into bins spaced evenly in the logarithm. Within each bin, and for each
#    time step, fine channel and correlation, points far from the typical value are flagged. "Far" is measured in
#    **MAD**, the median absolute deviation, a measure of scatter that outliers do not inflate. The flagger runs
#    three times, at 10, 7 and 5 MAD.
#
# The pipeline decides when to switch from phase-only to amplitude-and-phase, and when to lower the threshold,
# from the **dynamic range** of the image (the peak divided by the noise; `do_selfcal.py` 418–776). Here the
# logged schedule is replayed, so that both runs make the same choices.
#
# The cell prints, after every round, the flux within 2 solar radii and the peak of this notebook's image, next
# to the pipeline's.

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
        print(f"Channel {c} ({CH[c]}), round {r} (calmode {SCHED[c][r]['calmode']}, clean to {SCHED[c][r]['threshold']}σ): "
              f"flux within 2 solar radii {st['flux'] / 1e3:.2f} kJy (pipeline {pst['flux'] / 1e3:.2f} kJy), "
              f"peak {st['peak']:.0f} Jy/beam (pipeline {pst['peak']:.0f} Jy/beam). This round took {time.time() - t0:.0f} s.")
    flux[c]["after intensity self-cal (image, 4 min)"] = wt.image_stats(INT_IMG[c][-1])["flux"]

# %%
fig, ax = plt.subplots(2, 5, figsize=(17, 7))
for i, c in enumerate(CHANS):
    for j, r in enumerate((0, 3, 4, 6, 9)):
        wt.show_image(ax[i, j], INT_IMG[c][r], vmin=0, vmax=700, title=f"{CH[c]}, round {r}")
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
print(f"After the intensity self-calibration, the flux at 98.56 MHz divided by the flux at 97.28 MHz is "
      f"{flux[77]['after intensity self-cal (image, 4 min)'] / flux[76]['after intensity self-cal (image, 4 min)']:.3f}.")

# %% [markdown]
# ## B7. Polarisation self-calibration: round 0 in full (`do_selfcal.py:788`, `selfcal_utils.py`)
#
# The aim of this step is to get Stokes Q, U and V right (A5). It corrects the **leakage**, the part of
# Stokes I that shows up in Q, U and V because of the instrument, and other errors of the beam model (A7).
# It uses the fact that the quiet Sun is almost unpolarised.
#
# The data after the intensity self-calibration are copied into a new measurement set, so that its column DATA
# holds them. Each round then does the following:
# 1. wsclean images Stokes I, Q, U and V, cleaned down to 3σ (`-auto-threshold 3`).
# 2. The image and the cube of clean models are corrected for the **primary beam**, the sensitivity of the tile
#    beam across the sky, with the FEE beam model (program `run-mwa-singlepbcor`).
# 3. **Leakage.** On the solar disc, in the pixels where I is above 10σ and the brightness temperature T_B is at
#    most 1 MK, the medians of Q/I, U/I and V/I are taken as the instrumental leakage (`calc_leakage`, `:344`).
#    They are subtracted from Q, U and V, in the image and in the model (`correct_leakage`, `:455`). Stokes I is
#    not changed. Model Q, U and V below the noise are set to 0, so the model of the quiet Sun is almost pure
#    Stokes I.
# 4. The beam is put back (`--restore`), the four planes are written into wsclean's model files, and
#    **wsclean `-predict`** computes the model visibilities in MODEL_DATA, in all 4 correlations.
# 5. **QuartiCal** (a calibration program) solves a term `D` of type `complex` for each tile. This is a full
#    **Jones matrix**, a 2 × 2 complex matrix that describes how a tile changes the signals of its two feeds
#    (A7). There is one per 240 s and per 160 kHz channel, solved on baselines of 30.8–3000 m. This is a complete
#    gain solution, not only a leakage correction, so it can also change amplitudes.
# 6. `flag_quartical_table`: solutions more than 10σ above the median are replaced by the identity matrix (no
#    correction).
# 7. **`quartical_matrix_normalize`** (`calibration.py:977`, Kansabanik et al. 2022, eq. 21) finds the one
#    2 × 2 matrix A that makes Σ‖g_i A − 1‖² smallest, where g_i is the Jones matrix of tile i and 1 is the
#    identity, and multiplies every tile's Jones matrix by A. This sets the *average* Jones matrix to the
#    identity, in the sense of least squares. It does not keep the median gain at 1: if the gains scatter in
#    phase or in amplitude, the normalised |g| come out below 1.
# 8. QuartiCal applies the table, J⁻¹ V J⁻ᴴ, where V is the 2 × 2 matrix of visibilities of a baseline, and
#    writes the result into CORRECTED_DATA. A median gain below 1 therefore makes the Sun brighter.

# %% [markdown]
# ### B7.1 One round: image, beam, leakage, model visibilities (steps 1–4)
# The first cell copies the data into the new measurement set, makes the mask, and prints the wsclean command
# and the QuartiCal command that the pipeline logged for round 0. The second cell runs steps 1–4 and prints the
# leakage it measures. The third cell shows the images: Stokes I, Q and V, Q after the beam correction, Q after
# the leakage correction, and the model of Stokes I that is used to compute the model visibilities.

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
    wt.show_image(ax[i, 0], cu["img"], 0, vmin=0, vmax=700, title=f"{CH[c]}, Stokes I (round 0)")
    for j, (k, s) in enumerate(((cu["img"], 1), (cu["img"], 3), (cu["pbcor"], 1), (cu["leakcor"], 1))):
        wt.show_image(ax[i, j + 1], k, s, vmin=-20, vmax=20, cmap="coolwarm",
                      title=["Stokes Q", "Stokes V", "Q, corrected for the beam", "Q, corrected for leakage"][j])
    wt.show_image(ax[i, 5], cu["model_final"], 0, cmap="inferno", title="Model of Stokes I used for the\nmodel visibilities (-predict)")
plt.tight_layout()

# %% [markdown]
# ### B7.2 The QuartiCal solve, the flagging of the table, the normalisation and the apply (steps 5–8)
# The table is copied after each stage (after the solve, after the flagging, after the normalisation), so that
# one can see what each stage does to the gains. For each stage the cell prints the median gain amplitude of the
# X feed (|g_xx|) and of the Y feed (|g_yy|), the median amplitude of the off-diagonal term (|d_xy|, which mixes
# the two feeds), and the factor by which applying the table would multiply XX and YY. It then applies the table
# and prints the real part of the XX and YY visibilities on baselines of 10–100 m before and after.
#
# The figure shows the distribution of the gain amplitudes after each stage, and the change of XX and YY made by
# the apply.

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
    ax[3].bar(np.arange(2) + (0.2 if c == 77 else -0.2), np.array(J[c]["corr_xx_yy"]) / np.array(J[c]["data_xx_yy"]),
              0.4, color=COL[c], label=CH[c])
ax[3].set_xticks([0, 1], ["XX", "YY"]); ax[3].axhline(1, color="k", lw=0.7); ax[3].set_title("Corrected / uncorrected data,\nbaselines 10-100 m")
ax[3].legend()
plt.tight_layout()

# %% [markdown]
# ### B7.3 An experiment (not part of P-AIRCARS): normalise without changing the median amplitude
# The table gets the same normalisation as in B7.2, and then each feed's gains are divided by their median
# amplitude |g|, as the intensity self-calibration does (B5.3, step 5). If the rise in flux comes from the
# normalisation, applying this table should leave the flux as it is. The cell prints the factor by which XX and
# YY change on baselines of 10–100 m, and then applies the P-AIRCARS table again for the rest of the notebook.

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
# ### B7.4 Rounds 1–7 (from the files the pipeline kept)
# The notebook does not redo these rounds; it shows them from the pipeline's kept files. Rounds 1 and 2 repeat
# round 0, with one Jones matrix per tile. When the dynamic range settles, the pipeline copies CORRECTED_DATA
# into DATA (`transfer_cor_to_data`). Rounds 3–7 then solve one Jones matrix shared by all tiles
# (`D.solve_per=array`). Each round computes its model visibilities from the image of the already brightened
# data, so the raised level stays. The final table is the round-1 table (one Jones matrix per tile) multiplied
# by the round-7 table (one Jones matrix for the whole array).
#
# Not confirmed (from reading the code): the round-2 per-tile table is the one applied to the data, but the
# round-1 table is the one kept for the final image.
#
# The plots: (left) the Stokes I flux of the pipeline's image in each polarisation round; (right) the leakage
# into Q and U that the pipeline measured in each round.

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
#
# All the tables found so far are applied to the whole observation, averaged to 2 s, and then one image of 10 s
# is made per coarse channel.
#
# ### B8.1 Select the data, averaged to 2 s (`do_target_split.py`)
# The data of the Sun (the target) are again copied into a new file for the whole observation, not only for
# the 10 s that are imaged. They are averaged to 2 s, keep the same 6 fine channels per coarse channel, and have
# their phase centre moved to the Sun. The pipeline cuts long observations into pieces of at most 240 s
# (`max_time_chunk = 240`). This one has 282 s of data, and int(282 // 240) = 1, so it stays one piece and one
# measurement set (03:50:05–03:54:47). The cell prints what each new file holds.

# %%
tr_tg = one_chunk(get_timeranges(SUN_MS, -1, -1, quack_timestamps=QUACK, max_time_chunk=240), "target")
print(f"The data of the final image (CASA time range): {tr_tg}")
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
    wt.describe_ms(out, f"The data of the final image, channel {c} ({CH[c]})")

# %% [markdown]
# ### B8.2 Apply the Cen A tables, then the self-calibration tables (`do_apply_basiccal.py`, `do_apply_selfcal.py`)
# 1. The Cen A bandpass multiplied by 0.224 and the cross-hand phase are applied (in the mode calflag, B4.2).
#    The corrected data are copied into a new measurement set, so that its column DATA holds the data
#    calibrated on Cen A.
# 2. The gain table of the intensity self-calibration (one solution per 60 s, interpolated linearly in time
#    between the snapshots) and its bandpass are applied, in the mode calonly. The self-calibration bandpasses
#    of the two coarse channels are first joined and interpolated, as for Cen A (B3.6).
# 3. QuartiCal applies the final D table (the Jones matrices of B7) to CORRECTED_DATA, overwriting it.
#
# Here step 2 uses this notebook's own tables from round 9. Step 3 uses the pipeline's final D table, because
# B7 redid only round 0. A copy of the data is kept before step 3, so that it can also be imaged without the
# polarisation correction. The cell prints the Sun's Stokes I amplitude on short baselines after each step.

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
        print(f"Channel {c} ({CH[c]}), {({'Cen A cal': 'after the Cen A tables', '+ self-cal, no D': 'after the self-calibration tables, without D', '+ D (final)': 'after the D table as well (final)'})[name]}: Stokes I amplitude on baselines of 10-100 m "
              f"{np.nanmedian(wt.stokes_i_short(ms, col)[1:5]) / 1e3:.1f} kJy (median of the four middle fine channels)")

# %% [markdown]
# ### B8.3 Mark bad data in the calibrated Sun data: flagging (`flows.py:1779`, `pipeline/flagging.py`, `uvflagger.py:239`)
# Four kinds of flagging are applied, to both copies of the data:
# * The broken tiles of the Sun's metafits are flagged, again only in the rows where the tile is ANTENNA1
#   (see B3.2).
# * The quack flags 4 s at the start and at the end (B2.4).
# * Visibilities that are exactly zero are flagged (`clip`).
# * The uv-plane flagger runs on CORRECTED_DATA. It groups the baselines by length into bins (in metres) spaced
#   evenly in the logarithm, and within each bin, time step, fine channel and correlation it flags points far
#   from the typical value. "Far" is measured in MAD, the median absolute deviation (B5.3). It runs three times,
#   at 20, 15 and 10 MAD.
#
# The cell prints the flagged share of the data after these steps.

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
    print(f"Channel {c} ({CH[c]}): {100 * wt.ms_summary(TG2[c])['flag_chan'].mean():.1f} % of the data of the final image are flagged.")

# %% [markdown]
# ### B8.4 The 10 s image (`do_imaging.py`)
# The notebook uses the wsclean command that the pipeline logged. Its settings are:
# * 294 × 294 pixels of 65.3″, which is 4 pixels per PSF;
# * Briggs 0 weighting (B3.7);
# * baselines from 10 wavelengths (`-minuv-l 10`) up to the longest baseline (`-maxuv-l`), and a Tukey taper
#   (a smooth roll-off of the weights with baseline length);
# * `-interval 70 75`, which is 5 time steps of 2 s, from 03:52:25.5 to 03:52:35.5;
# * all 6 fine channels together in one image;
# * `-pol IQUV` without `-join-polarizations`, so each Stokes parameter is cleaned on its own;
# * no mask, and cleaning down to 1σ (`-auto-threshold 1`).
#
# The same image is also made from the copy without the D correction. The cell prints the peak, the flux within
# 2 solar radii and the size of the restoring beam (the PSF fitted with an ellipse) of both images, next to the
# pipeline's image.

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
        print(f"Channel {c} ({CH[c]}), image {'with' if tag == 'final' else 'without'} the D correction: peak {st['peak']:.0f} Jy/beam, "
              f"flux within 2 solar radii {st['flux'] / 1e3:.2f} kJy, restoring beam {st['bmaj']:.0f}″ × {st['bmin']:.0f}″.")
    pimg = glob.glob(f"{PIPE_O}/1133236216_target/imagedir_*_iquv/images/*freq_{CH[c].split()[0]}_*.fits")[0]
    print(f"   The pipeline's image: peak {wt.image_stats(pimg)['peak']:.0f} Jy/beam, flux within 2 solar radii {wt.image_stats(pimg)['flux'] / 1e3:.2f} kJy.")
    flux[c]["final 10 s image"] = wt.image_stats(FINAL[c]["final"])["flux"]
    flux[c]["final 10 s image, without the D correction"] = wt.image_stats(FINAL[c]["no D"])["flux"]

# %% [markdown]
# ### B8.5 Correct for the primary beam (`single_image_mwapbcor.py:35 get_pbcor_image`)
# The **primary beam** is the sensitivity of a tile across the sky (A7). The correction divides it out of the
# image. The beam comes from the FEE model (computed with the library hyperbeam) for the standard pointing
# ("sweet spot") given by `GRIDNUM` in the metafits, with all dipole gains set to 1, at the start time in the
# metafits. It is interpolated over the sky (`--interpolated`) and applied as a full Jones matrix in each pixel:
# B = J⁻¹ (instrumental Stokes) J⁻ᴴ. The leakage is not corrected again in the image, because the polarisation
# self-calibration has already done it (POLSELF = TRUE). The beam gain at the Sun is about 0.96 at both
# frequencies, so this step barely changes the ratio of the two frequencies.
#
# The cell prints the peak before and after the correction, and the beam gain at the peak that follows from
# them. It also makes the helioprojective map of B8.6.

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
    print(f"Channel {c} ({CH[c]}): the peak goes from {a['peak']:.0f} Jy/beam to {b['peak']:.0f} Jy/beam with the beam correction, "
          f"so the beam gain at the peak is about {a['peak'] / b['peak']:.3f}.")
    flux[c]["beam-corrected"] = b["flux"]
    os.makedirs(f"{WT}/hpc", exist_ok=True)
    HPC[c] = save_in_hpc(out, outdir=f"{WT}/hpc")   # B8.6: helioprojective, solar north up

# %% [markdown]
# ### B8.6 Solar coordinates: the helioprojective map (`make_data_products.py`, `mwa_ploting_utils.py:708, 814`)
# The image header gives positions in RA and Dec. It is turned into a header in **helioprojective**
# coordinates, the angles Tx and Ty from the centre of the Sun as seen by the observer: the reference pixel gets
# its Tx and Ty as seen from the MWA. The map is rotated by the solar P angle (the angle between celestial north
# and solar north) so that solar north is up, and it is saved as `*_HPC.fits`, in Jy/beam.
#
# The figure shows, for each coarse channel, the image without D, with D (as the pipeline makes it), after the
# beam correction, and the helioprojective map in pixels.

# %%
fig, ax = plt.subplots(2, 4, figsize=(15, 7.2))
for i, c in enumerate(CHANS):
    wt.show_image(ax[i, 0], FINAL[c]["no D"], 0, vmin=0, vmax=950, title=f"{CH[c]}, without the D correction")
    wt.show_image(ax[i, 1], FINAL[c]["final"], 0, vmin=0, vmax=950, title="With the D correction (as the pipeline)")
    wt.show_image(ax[i, 2], FINAL[c]["pbcor"], 0, vmin=0, vmax=950, title="Corrected for the primary beam")
    d, h = wt.load_image(HPC[c], 0)
    ax[i, 3].imshow(d, origin="lower", cmap="inferno", vmin=0, vmax=950); ax[i, 3].set_title("Helioprojective map (axes in pixels)")
plt.tight_layout()

# %% [markdown]
# ## B9. Summary: the flux of both channels after every step
#
# The table lists, for each step, the flux in Jy at 97.28 MHz and at 98.56 MHz, and their ratio (98.56 MHz divided
# by 97.28 MHz). The values marked "short baselines" are medians of the visibilities on baselines of 10–100 m;
# the others are the flux within 2 solar radii in an image. The plot shows the ratio after each step.

# %%
rows = list(flux[76])
print(f"{'step':58s} {'97.28 MHz (Jy)':>15s} {'98.56 MHz (Jy)':>15s} {'98.56 / 97.28':>14s}")
for k in rows:
    a, b = flux[76][k], flux[77].get(k, np.nan)
    print(f"{k:58s} {a:15.0f} {b:15.0f} {b / a:14.3f}")
fig, ax = plt.subplots(figsize=(10, 3.5))
ax.plot([flux[77][k] / flux[76][k] for k in rows], "ko-")
ax.axhline(1, color="0.5", lw=0.7); ax.set_xticks(range(len(rows)), [k[:30] for k in rows], rotation=30, ha="right")
ax.set_ylabel("flux at 98.56 MHz / flux at 97.28 MHz"); plt.tight_layout()
