# %% [markdown]
# # Rapthor, step by step
#
# **3 December 2015, quiet Sun, MWA coarse channel 84 (107.5 MHz), run raw_A5 (the run of Highlight 1).**
#
# This notebook follows the run from the raw MWA data to the map of the Sun and plots what each step does.
# It reads the run's own files (sky models, gains, images, logs) and 6 time steps of each data file; it runs no pipeline program.
# The explanations are in `docs/rapthor-walkthrough-dec3.md`; the section numbers are the same.
#
# Before the first run: `bash walkthrough/get_rapthor_data.sh` (copies about 250 MB from calculon).
# Kernel: *solar-burst-multiview*.

# %%
%load_ext autoreload
%autoreload 2
import os, sys
import numpy as np
import matplotlib.pyplot as plt
from matplotlib_inline.backend_inline import set_matplotlib_formats
set_matplotlib_formats("svg")                 # vector plots: text stays sharp when zoomed
plt.rcParams["svg.fonttype"] = "none"
sys.path.insert(0, os.path.abspath("."))
import warnings
from astropy.wcs import FITSFixedWarning
warnings.simplefilter("ignore", FITSFixedWarning)   # harmless header fixes by astropy
import rwt
SAVE = False                                   # True: also write the document's figures (SVG)
def out(name):
    return rwt.FIGDIR / f"{name}.svg" if SAVE else None
def show_command(op, step, keep=()):
    """Print the command rapthor ran for one step, read from the run's log (only the options in `keep`)."""
    prog, args = rwt.run_log_command(op, step)
    pairs, i = [], 0                           # WSClean logs an option and its values on separate lines
    while i < len(args):
        a = args[i]; i += 1
        while a.startswith("-") and i < len(args) and not args[i].startswith("-"):
            a += " " + args[i]; i += 1
        pairs.append(a)
    shown = [a for a in pairs if any(a.split()[0] == k or a.startswith(k + "=") or a.startswith(k + ".") for k in keep)] if keep else pairs
    print(f"{prog} " + "\n    ".join(shown))
print("data:", rwt.B)

# %% [markdown]
# ## Why use rapthor for the Sun?
# Our current P-AIRCARS maps (calibrated on Cen A) against the rapthor maps of the same scan, measured the same way.
# Look at the emission around the Sun below 125 MHz, at 217.6 MHz, and at the noise (right plot).

# %%
from IPython.display import Image, display
for f in ("C1_maps_vs_paircars.png", "C2_spectra_vs_paircars.png"):
    display(Image(filename=str(rwt.FIGDIR / f)))

# %% [markdown]
# ## A2. From raw data to a map
# The cell draws the whole chain: our calibration steps before rapthor, then rapthor.

# %%
rwt.fig_A1_chain(out("A1_chain"));

# %% [markdown]
# ## A3. Self-calibration in rounds
# The cell draws one rapthor round.

# %%
rwt.fig_A2_round(out("A2_round"));

# %% [markdown]
# ## A4. Directions and facets
# Left: this run, all sources in one calibration patch. Right: the test with up to 8 directions (raw_B); look where the patches fall.

# %%
rwt.fig_A3_directions(out("A3_directions"));

# %% [markdown]
# ## A5. The data
# The cell prints the size and resolution of the three data files the notebook reads (6 time steps each) and the receiver attenuation of the two scans.

# %%
for name, ms in (("Sun, raw", rwt.SUN_RAW), ("3C444, raw", rwt.CAL_RAW), ("Sun, calibrated", rwt.SUN_CAL)):
    i = rwt.ms_info(ms)
    print(f"{name}: {len(i['times'])} time steps of {i['dt']:.0f} s, {len(i['freq'])} channels of "
          f"{1e3 * np.diff(i['freq']).mean():.0f} kHz from {i['freq'][0]:.2f} to {i['freq'][-1]:.2f} MHz, "
          f"{len(i['names'])} tiles; phase centre RA {i['phase_dir'][0]:.3f}°, Dec {i['phase_dir'][1]:.3f}°")
print(f"receiver attenuation: Sun {rwt.atten(rwt.SUN_META):.0f} dB, 3C444 {rwt.atten(rwt.CAL_META):.0f} dB")

# %% [markdown]
# ## B1. The raw data
# Amplitude against baseline length for the Sun and for 3C444, one 2 s step, and the median amplitude of each tile.
# Look for the Sun's drop from short to long baselines, the flat 3C444, and Tile015 at exactly 0.

# %%
rwt.fig_B1_raw(out("B1_raw"));

# %% [markdown]
# ## B2. A sky model for 3C444
# The 300 catalogue sources used to calibrate on 3C444, all in one patch.

# %%
s = rwt.read_skymodel(rwt.SKY_3C444)
print(f"{len(s['i'])} sources, {s['i'].sum():.0f} Jy at 200 MHz; 3C444 {s['i'].max():.1f} Jy; "
      f"{(s['type'] == 'GAUSSIAN').sum()} extended; patches: {set(s['patch'])}")
rwt.fig_B2_skymodel(out("B2_skymodel"));

# %% [markdown]
# ## B3. Gains from 3C444
# The gains DP3 fitted on 3C444: amplitude and phase per tile and channel. Look how smooth they are.

# %%
amp, w, axes, ax = rwt.read_h5(rwt.SOL_3C444, "amplitude000")
print(f"gain table axes {axes}, shape {amp.shape}; median amplitude {np.nanmedian(amp):.3f}; "
      f"{100 * np.isfinite(amp).mean():.1f} % of the gains are valid (Tile015 has none)")
rwt.fig_B3_gains(out("B3_gains"));

# %% [markdown]
# ## B4. Apply the gains to the Sun
# The Sun before and after calibration and the shift of the phase centre to the Sun.
# Look at the units on the left and middle axes, and at the short-baseline phases on the right.

# %%
rwt.fig_B4_apply(out("B4_apply"));

# %% [markdown]
# ## B5. Correct for the attenuation
# The factor, and rapthor's final map without and with it.

# %%
k = 10 ** ((rwt.atten(rwt.SUN_META) - rwt.atten(rwt.CAL_META)) / 10)
print(f"correction factor 10^((14 - 1) / 10) = {k:.2f}")
rwt.fig_B5_attenuation(out("B5_attenuation"));

# %% [markdown]
# ## B6. Rapthor's starting sky model
# The 16° WSClean image and its clean components, kept and dropped.

# %%
allc = rwt.read_skymodel(rwt.RUN / "skymodel/init-sources.txt")
kept = rwt.read_skymodel(rwt.RUN / "skymodel/init-filt-sources.txt")
r = rwt.sep_deg(kept["ra"], kept["dec"], rwt.SUN_RA, rwt.SUN_DEC)
print(f"{len(kept['i'])} of {len(allc['i'])} components kept, {kept['i'].sum():.0f} Jy as observed; "
      f"{kept['i'][r < 1].sum():.0f} Jy within 1° of the Sun, {kept['i'][r >= 1].sum():.0f} Jy in {(r >= 1).sum()} components further out")
rwt.fig_B6_start_model(out("B6_start_model"));

# %% [markdown]
# ## B7. Group the sources into patches (round 1)
# The calibration patch of round 1, and the clumps rapthor finds around the Sun. Look at the rings.

# %%
print(open(rwt.RUN / "logs/rapthor.log").read().split("Using a target flux density")[1].split("\n")[0][:110])
rwt.fig_B7_patches(out("B7_patches"));

# %% [markdown]
# ## B8. Calibrate: fit the phases (round 1)
# The command rapthor ran (only the main options), then the phases of rounds 1–3.

# %%
show_command("calibrate_1", "ddecal_solve", keep=("steps", "solve1.mode", "solve1.solint", "solve1.nchan",
                                                     "solve1.uvlambdamin", "solve2.mode", "solve2.solint"))
rwt.fig_B8_phases(out("B8_phases"));

# %% [markdown]
# ## B9. Subtract the sources outside the image (round 1)

# %%
show_command("predict_1", "predict_model_data", keep=("steps", "predict.operation", "predict.directions"))
rwt.fig_B9_outliers(out("B9_outliers"));

# %% [markdown]
# ## B10. Make the image (round 1)
# The main WSClean options, then the four images of round 1. Look at the structure left in the residual.

# %%
show_command("image_1", "wsclean_image_facets", keep=("-scale", "-auto-mask", "-auto-threshold", "-multiscale",
                                                        "-weight", "-niter", "-channels-out"))
rwt.fig_B10_image(out("B10_image"));

# %% [markdown]
# ## B11. Find the sources: a new sky model (round 1)

# %%
s1 = rwt.read_skymodel(rwt.RUN / "skymodels/image_1/sector_1.true_sky.txt")
print(f"PyBDSF: {len(s1['i'])} components, {s1['i'].sum() / 1e3:.1f} kJy; {(s1['i'] < 0).sum()} negative")
rwt.fig_B11_pybdsf(out("B11_pybdsf"));

# %% [markdown]
# ## B12. Rounds 2 and 3
# The images of the three rounds and their differences, and rapthor's own diagnostics.

# %%
print(open(rwt.RUN / "logs/diagnostics.txt").read().split("Image diagnostics")[1][:700])
rwt.fig_B12_rounds(out("B12_rounds"));

# %% [markdown]
# ## B13. Brightness temperature, and the other pipelines
# Our CASA remake, P-AIRCARS and rapthor on one temperature scale, with AIA 193 Å. The cell prints peak and flux of each map.

# %%
p = rwt.fig_B13_compare(rwt.FIGDIR / "B13_compare.svg" if SAVE else
                        rwt.Path(os.environ.get("TMPDIR", "/tmp")) / "B13_compare.svg")
from IPython.display import SVG, display
display(SVG(filename=str(p)))
