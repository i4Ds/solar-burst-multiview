# Tests of a P-AIRCARS calibration

Written by `python -m solarburst.qa catalogue` from the test code; do not edit by hand.

Each test measures one thing in a finished P-AIRCARS run and compares it with a limit in [configs/qa/limits.yaml](../configs/qa/limits.yaml). A **calibration** test finds a problem in the data or in its calibration; a **software** test finds a bug in the pipeline. The step is the section of the [P-AIRCARS walkthrough](paircars-walkthrough-dec4.md) that explains what is tested; the fix is the entry of the fix library that applies when the test fails.

The tests look for instrumental and software effects, never for solar ones. Bursts, noise storms and other real solar sources are kept in every product. A test either measures something they do not change (I01 takes the quiet-Sun level, not the brightest pixel) or gives a warning, never a failure, in a frame with a burst (I07); the pair tests clip compact sources to the disk level (I05, I06). No test or fix removes or flags data of the Sun.

No test names a source, a day or a frequency. The calibrator, its position and size come from the calibrator metafits and [configs/qa/calibrators.yaml](../configs/qa/calibrators.yaml); the Sun's position and radius from the ephemeris at the image time; the channels, frequencies and time range from the run.

Run on calculon (through `srun -M calc-cpu -n 1`, never on the login node):

```bash
python -m solarburst.qa run <TAG>
```

| Id | Kind | Step | Test | Fix |
|---|---|---|---|---|
| [D01](#d01) | calibration | B2.2 | Conversion made without AOFlagger | F14 |
| [D02](#d02) | calibration | B2.2 | Time and channel resolution of the conversion |  |
| [D03](#d03) | software | B2.4 | Requested time range inside the data | F1 |
| [D04](#d04) | software | B2.5 | Tiles flagged in the metafits stay flagged |  |
| [C01](#c01) | calibration | B3.3 | Calibrator identified |  |
| [C02](#c02) | software | B3.4 | Calibrator flags kept in the bandpass | F11 |
| [C03](#c03) | calibration | B3.2 | Interference in the calibrator data | F11 |
| [C04](#c04) | calibration | B3.4 | Bandpass solutions flagged |  |
| [C05](#c05) | calibration | B3.4 | Bandpass amplitude smooth across fine channels | F11 |
| [C06](#c06) | calibration | B3.5 | Cross-hand phase smooth across fine channels |  |
| [C07](#c07) | calibration | B3.7 | Calibrator imaged with its own solutions | F9 |
| [S01](#s01) | software | B5 | Self-calibration finished |  |
| [S02](#s02) | calibration | B9 | Pair flux ratio through the self-calibration | F11 |
| [S03](#s03) | calibration | B7.2 | Flux change in the polarisation self-calibration | F11 |
| [S04](#s04) | calibration | B7.4 | Solved leakage small and converged |  |
| [S05](#s05) | calibration | B5 | Quiet disk seen by the self-calibration |  |
| [S06](#s06) | calibration | B7.2 | Leakage table leaves brightness and V/I alone | F27 |
| [I01](#i01) | calibration | B8.4 | Quiet-Sun brightness temperature |  |
| [I02](#i02) | calibration | B8.5 | Total flux against a quiet-Sun disk |  |
| [I03](#i03) | calibration | B8.4 | Dynamic range |  |
| [I04](#i04) | calibration | B8.4 | Polarisation leakage in the final maps |  |
| [I05](#i05) | calibration | B9 | Flux ratio of the two channels of a pair | F11 |
| [I06](#i06) | calibration | B9 | Same picture in the two channels of a pair |  |
| [I07](#i07) | calibration | B8.6 | Emission centred on the Sun | F9 |
| [I08](#i08) | software | B8.4 | Image time after the settling seconds of the scan |  |
| [I09](#i09) | software | B8.4 | Image size as requested |  |
| [I10](#i10) | software | B8.5 | Beam-corrected map aligned with the map |  |
| [I11](#i11) | software | B8.6 | Solar radius in the solar-coordinate maps |  |
| [I12](#i12) | calibration | B8.4 | Circular polarisation not above intensity at the brightest point |  |
| [I13](#i13) | software | B8.4 | Image frames of 10 s |  |

## B2. The input data

### D01

**Conversion made without AOFlagger**  
calibration test · walkthrough B2.2 · fix F14

**What.** the HISTORY of every input measurement set (Sun and calibrator)
shows that Birli ran with --no-rfi.

**Why.** AOFlagger flags the bright, variable Sun as interference. Data
converted with it lose real signal, and the quiet-Sun maps are then made from
what the flagger left.

**Passes when.** --no-rfi (or no_rfi=true) is in the HISTORY of each MS. If
the HISTORY names AOFlagger, the test fails.

**Walkthrough.** B2.2 (the data files), A8 (interference).

Code: [src/solarburst/qa/tests/data.py:24](../src/solarburst/qa/tests/data.py#L24)

### D02

**Time and channel resolution of the conversion**  
calibration test · walkthrough B2.2

**What.** the integration time and fine-channel width of each input MS.

**Why.** the recipe fixes one resolution for the Sun (and accepts a list for
calibrators). A different conversion would change the time range, the
smearing and the flags, so results would not be comparable between days.

**Passes when.** the Sun data have data.integration_s and data.channel_kHz, and the
calibrator data one of data.calibrator_resolutions (1 % tolerance); for Phase III
(MWAX) observations the values under data.mwax. An
observation listed in configs/quiet/controller.yaml resolution_exceptions
with that resolution (André's decision, per observation) gives a warning,
not a pass.

**Walkthrough.** B2.4 (averaging and the ends of the observation).

Code: [src/solarburst/qa/tests/data.py:48](../src/solarburst/qa/tests/data.py#L48)

### D03

**Requested time range inside the data**  
software test · walkthrough B2.4 · fix F1

**What.** the --timerange given to P-AIRCARS against the first and last time
stamps of the Sun data, after P-AIRCARS drops data.quack_s at each end.

**Why.** a range that reaches past the ends makes the imaging stop with "Please
provide valid time range", after the whole calibration has run.

**Passes when.** the requested start and end both lie inside the usable data.

**Walkthrough.** B2.4 (the ends of the observation).

Code: [src/solarburst/qa/tests/data.py:93](../src/solarburst/qa/tests/data.py#L93)

### D04

**Tiles flagged in the metafits stay flagged**  
software test · walkthrough B2.5

**What.** in the calibrated Sun data the pipeline images, the share of
flagged data of every tile the metafits marks as flagged.

**Why.** a broken tile left in the data adds noise and errors to every map.
P-AIRCARS (flag_badants in paircars/utils/flagging.py, at ddd88cb and
f49ba16) flags a broken tile only in the rows where it is the first
antenna of the baseline (ANTENNA1), not where it is the second. A tile
with index i out of n is then flagged in about (n - i) / n of its data.
Found by this test on 4 December 2015: 10 broken tiles, flagged 14-87 %.

**Passes when.** every tile flagged in the metafits has at least
calibrator.channel_flagged_fraction of its data flagged.

**Walkthrough.** B2.5 (all flags are removed at the start), B3.2, B8.3.

Code: [src/solarburst/qa/tests/data.py:119](../src/solarburst/qa/tests/data.py#L119)

## B3. The calibrator

### C01

**Calibrator identified**  
calibration test · walkthrough B3.3

**What.** the calibrator's name in its metafits is found in
configs/qa/calibrators.yaml.

**Why.** the calibrator tests need the source's position and size. A calibrator
that is not in the list is never compared against anything, so this is
reported first.

**Passes when.** the name or one of its aliases matches an entry.

**Walkthrough.** B3.3 (the sky model of the calibrator).

Code: [src/solarburst/qa/tests/calibrator.py:20](../src/solarburst/qa/tests/calibrator.py#L20)

### C02

**Calibrator flags kept in the bandpass**  
software test · walkthrough B3.4 · fix F11

**What.** every fine channel that is flagged in the calibrator data given to
P-AIRCARS must be flagged in the calibrator bandpass of every solving
round (the round tables in the work folder).

**Why.** P-AIRCARS as released removed the existing flags before the second
bandpass round, including flags set on purpose (interference) and broken
tiles. The bandpass of those channels was then computed from the
interference and, after polarisation self-calibration, made 98.56 MHz 27 %
brighter than its neighbour 97.28 MHz on 4 December 2015. This test finds
that bug, or any later one that loses flags, without imaging anything.
The final table in out/ cannot be used: P-AIRCARS fills its flagged
channels from their neighbours, so it has no flags left.

**Passes when.** in each round, each bandpass channel that falls inside a
flagged input fine channel has at least calibrator.channel_flagged_fraction
of its solutions flagged.

**Walkthrough.** B3.4 (bandpass; the lost flags), B9.

Code: [src/solarburst/qa/tests/calibrator.py:39](../src/solarburst/qa/tests/calibrator.py#L39)

### C03

**Interference in the calibrator data**  
calibration test · walkthrough B3.2 · fix F11

**What.** the median Stokes I amplitude of the calibrator per fine channel,
over baselines of calibrator.baseline_m, against the median of its
neighbouring channels (calibrator.interference_window_channels).

**Why.** narrow-band interference (FM radio near 98 MHz, for example) adds
power in a few fine channels. If those channels are not flagged, the
calibrator bandpass is computed from the interference.

**Passes when.** no unflagged fine channel lies more than
calibrator.interference_sigma robust sigma from its neighbours.

**Walkthrough.** B3.2 (mark bad calibrator data), A8 (interference).

Code: [src/solarburst/qa/tests/calibrator.py:86](../src/solarburst/qa/tests/calibrator.py#L86)

### C04

**Bandpass solutions flagged**  
calibration test · walkthrough B3.4

**What.** the share of flagged solutions in the calibrator bandpass of each
coarse channel, over the tiles that are not flagged altogether.

**Why.** a bandpass with many flagged solutions leaves those tiles and channels
uncalibrated on the Sun.

**Passes when.** the share is at most calibrator.bandpass_flagged_fraction.

**Walkthrough.** B3.4, B3.5.

Code: [src/solarburst/qa/tests/calibrator.py:118](../src/solarburst/qa/tests/calibrator.py#L118)

### C05

**Bandpass amplitude smooth across fine channels**  
calibration test · walkthrough B3.4 · fix F11

**What.** the median bandpass amplitude over tiles, per fine channel, against
the median of its neighbouring channels, as a fraction.

**Why.** the instrument's bandpass changes slowly across a coarse channel. A
channel that stands out was solved from bad data (interference, a lost
flag) and passes that error to the Sun.

**Passes when.** no channel differs from its neighbours by more than
calibrator.bandpass_step.

**Walkthrough.** B3.4, B3.5 (Figure B3.4: the last channels of 98.56 MHz).

Code: [src/solarburst/qa/tests/calibrator.py:143](../src/solarburst/qa/tests/calibrator.py#L143)

### C06

**Cross-hand phase smooth across fine channels**  
calibration test · walkthrough B3.5

**What.** the phase between the X and Y feeds solved on the calibrator, per
fine channel; the largest change between neighbouring channels.

**Why.** the cross-hand phase is set by the instrument and varies smoothly with
frequency. A jump means a bad solution, which then turns Stokes I into Q,
U or V on the Sun.

**Passes when.** no step exceeds calibrator.crossphase_step_deg, and no
channel's solutions are all flagged.

**Walkthrough.** B3.5 (the phase between the X and Y feeds).

Code: [src/solarburst/qa/tests/calibrator.py:178](../src/solarburst/qa/tests/calibrator.py#L178)

### C07

**Calibrator imaged with its own solutions**  
calibration test · walkthrough B3.7 · fix F9

**What.** the calibrator imaged with the bandpass P-AIRCARS solved from it:
where its brightest pixel lies, and the peak over the rms of the map.

**Why.** if the bandpass is right, the calibrator appears where the catalogue
puts it, and the map is clean. A wrong sky model moved Cen A by 256″ (and
the Sun with it) on 1 December 2015. The image is centred on the
catalogue position, not on the metafits delay centre, which can lie
degrees away.

**Passes when.** the brightest pixel lies within
calibrator.peak_offset_extent x the source's extent_arcsec of its position,
and peak/rms is at least calibrator.peak_to_rms.

**Needs.** images in <out>/<date>/calibrators/selfcheck/*.fits (made by the
calibrator self-check stage). Skipped when there are none.

**Walkthrough.** B3.7 (check: an image of the calibrator).

Code: [src/solarburst/qa/tests/calibrator.py:219](../src/solarburst/qa/tests/calibrator.py#L219)

## B5–B7. Self-calibration on the Sun

### S01

**Self-calibration finished**  
software test · walkthrough B5

**What.** the marker files P-AIRCARS writes when the intensity (and, for full
Stokes, the polarisation) self-calibration of a channel succeeded.

**Why.** when self-calibration fails, P-AIRCARS goes on and images with the
calibrator solutions only, and the run still ends "Successful". The map then
looks plausible but is not self-calibrated.

**Passes when.** every channel has its intensity marker, and its polarisation
marker when the run asked for Stokes Q, U, V. A rerun that reused the
self-calibration tables of an earlier attempt (P-AIRCARS logs "Self-
calibration solutions exist") passes when those tables are in the products
(27 Aug 2014, 79-99 MHz, imaged again after the calc_uvtaper patch).
When the quiet disk was not detected, P-AIRCARS does not apply a
polarisation solution (it would not be reliable): a channel with the
"skipped" marker (patched P-AIRCARS) or, in older runs, the "disk not
detected" warning in its log passes, with a note (18 Dec 2024: applying the
solution anyway raised the flux of 88 MHz by a factor 5.5).

**Walkthrough.** B5 (intensity self-calibration), B7 (polarisation).

Code: [src/solarburst/qa/tests/selfcal.py:14](../src/solarburst/qa/tests/selfcal.py#L14)

### S02

**Pair flux ratio through the self-calibration**  
calibration test · walkthrough B9 · fix F11

**What.** the flux within quiet_sun.flux_radius_rsun of the Sun, for the two
coarse channels of each pair, after every self-calibration round and in the
final image; their ratio at each step.

**Why.** the two channels are only 1.3 % apart, so the quiet Sun has almost the
same flux in both, whatever the calibration does to the absolute scale.
A step that changes one channel and not the other shows where the
calibration goes wrong. On 4 December 2015 the ratio was 0.99-1.02 through
every step with the fixed P-AIRCARS, and jumped from 0.99 to 1.26 in the
first polarisation round as released.

**Passes when.** the ratio never moves more than steps.ratio_change (fraction)
from its value at the first step.

**Walkthrough.** B9 (the flux ratio through the pipeline).

Code: [src/solarburst/qa/tests/selfcal.py:108](../src/solarburst/qa/tests/selfcal.py#L108)

### S03

**Flux change in the polarisation self-calibration**  
calibration test · walkthrough B7.2 · fix F11

**What.** the flux of each channel in the last polarisation round against the
first, as a fraction.

**Why.** the polarisation self-calibration corrects leakage between the Stokes
parameters; it should hardly change Stokes I. As released, P-AIRCARS raised
the flux of one channel by 56 % in this step, through the rescaling of its
solutions.

**Passes when.** the change is at most steps.pol_flux_change.

**Walkthrough.** B7.2 (why the rescaling makes the image brighter).

Code: [src/solarburst/qa/tests/selfcal.py:147](../src/solarburst/qa/tests/selfcal.py#L147)

### S04

**Solved leakage small and converged**  
calibration test · walkthrough B7.4

**What.** the leakage of Stokes I into Q, U and V that P-AIRCARS measured in
its last polarisation round (the .leakage table of the products).

**Why.** after polarisation self-calibration the remaining leakage should be
close to zero. A large value means the step did not converge, and the Q, U,
V maps are not reliable.

**Passes when.** the largest of |Q|, |U|, |V| leakage in the last round is at
most polarisation.solved_leakage_fraction. Skipped for a channel whose
polarisation self-calibration P-AIRCARS skipped (quiet disk not detected;
see S01): there is no solution to judge.

**Walkthrough.** B7.1, B7.4 (rounds of polarisation self-calibration).

Code: [src/solarburst/qa/tests/selfcal.py:176](../src/solarburst/qa/tests/selfcal.py#L176)

### S05

**Quiet disk seen by the self-calibration**  
calibration test · walkthrough B5

**What.** whether P-AIRCARS logged "Quiet sun disk is not detected in any of
the measurement set. Phase alignment and polarisation calibration may not be
reliable." during the self-calibration of the run.

**Why.** P-AIRCARS aligns the phases and solves the polarisation on the quiet
disk. When a noise storm is hundreds of times brighter than the disk, the
disk is lost in the noise; P-AIRCARS then skips the polarisation
self-calibration and the run still ends "Successful" (26 Nov 2024, every
channel). The warning was in the log only; it is now on the page.

**Passes when.** the warning is not in the logs. Otherwise a warning: the band is
not marked poor for it alone (the Sun, not a fault, can hide the disk), but
polarisation and absolute position of that band are to be read with care.

**Walkthrough.** B5 (intensity self-calibration), B7 (polarisation).

Code: [src/solarburst/qa/tests/selfcal.py:221](../src/solarburst/qa/tests/selfcal.py#L221)

### S06

**Leakage table leaves brightness and V/I alone**  
calibration test · walkthrough B7.2 · fix F27

**What.** how much the leakage table of each channel (the .dcal table of the
polarisation self-calibration) changes the brightness when it is applied, and
how much circular polarisation V/I it adds or removes. Both are read from the
table alone, not from the maps.

**Why.** the table should only move a little signal between I, Q, U and V. On
eight quiet-Sun days 34 of 169 tables did more: up to 9 times the brightness,
or the circular polarisation of a noise storm removed (27 Aug 2014). S04 does
not see it: it reports the leakage left after the table was applied, below
1 % for the worst tables. The effect is instrumental. The source on the Sun
is real and stays in the maps; this test does not look at it, so a burst
cannot make it fail.

**Passes when.** the brightness factor is inside polarisation.table_brightness_factor
and the change of V/I is at most polarisation.table_v_shift. Accuracy: the
factor agrees within about 11 % with four cases measured in the maps.
Skipped for a channel without a table.

**Walkthrough.** B7.2 (why the rescaling makes the image brighter).

Code: [src/solarburst/qa/tests/selfcal.py:249](../src/solarburst/qa/tests/selfcal.py#L249)

## B8. The final images

### I01

**Quiet-Sun brightness temperature**  
calibration test · walkthrough B8.4

**What.** the brightness temperature of the quiet Sun in each frame: the
quiet_sun.tb_ref_percentile percentile of the positive Stokes I pixels
within quiet_sun.tb_ref_radius_rsun of the Sun's centre (Rayleigh-Jeans,
with the map's restoring beam). The brightest pixel is reported too, but not
judged.

**Why.** the quiet Sun at metre wavelengths is about 0.5-1.5 million K. A level
far outside that range means a wrong flux scale (calibrator, attenuation)
or a bad map. A burst or noise storm is a real solar source and can be much
brighter (1 Dec 2015, 216 MHz, 03:49:44: 3.6 MK at the north-west limb); it
covers a few beams, so the percentile does not follow it.

**Passes when.** the level lies inside quiet_sun.tb_peak_K (warn and fail ranges).

Not measurable (INFO) when the quiet disk is not detected behind a bright
source; a map with neither disk nor source fails ("no Sun in the map"). In a burst
frame (peak at least quiet_sun.burst_peak_factor times the channel's median
frame) a level outside the range is a warning that names the burst: 26 Mar 2015,
160.00 and 161.28 MHz failed only in the burst frames (31 Dec 2026, André).

**Walkthrough.** A4 (units), B8.4 (make the image).

Code: [src/solarburst/qa/tests/image.py:94](../src/solarburst/qa/tests/image.py#L94)

### I02

**Total flux against a quiet-Sun disk**  
calibration test · walkthrough B8.5

**What.** the flux density within quiet_sun.flux_radius_rsun of the Sun's
centre, against a uniform disk of quiet_sun.disk_radius_rsun at the two
temperatures of quiet_sun.disk_tb_K.

**Why.** the peak can be right while the flux scale is wrong (or the reverse),
for example if the attenuation of the calibrator scan was not corrected.

**Passes when.** the measured flux lies between the two disk fluxes, widened
by quiet_sun.flux_factor. Not measurable (INFO) when the quiet disk is not
detected behind a bright source (18 Dec 2024 192-226 MHz, down to -21 700 kJy);
a map with neither disk nor source fails ("no Sun in the map").

**Walkthrough.** B3.6 (attenuation), B8.5 (primary beam).

Code: [src/solarburst/qa/tests/image.py:144](../src/solarburst/qa/tests/image.py#L144)

### I03

**Dynamic range**  
calibration test · walkthrough B8.4

**What.** the Stokes I peak over the rms of the map outside
dynamic_range.exclude_arcmin of the peak (as P-AIRCARS calc_solar_image_stat).

**Why.** residual calibration errors spread the Sun's flux over the whole map.
A dynamic range well below that of other channels at similar frequencies
marks a badly calibrated channel (98.56 MHz had the lowest, 175, on
4 December 2015 as released).

**Passes when.** the value is at least the warn limit of its frequency band in
dynamic_range.bands.

**Walkthrough.** B5.3 (what happens in one round), B8.4.

Code: [src/solarburst/qa/tests/image.py:180](../src/solarburst/qa/tests/image.py#L180)

### I04

**Polarisation leakage in the final maps**  
calibration test · walkthrough B8.4

**What.** two results per frame.
(1) "I to V": the median |V|/I over the solar disk (pixels within
polarisation.leakage_disk_rsun of the centre whose Stokes I is above half
the disk median).
(2) "V to Q/U": where the Sun has a circularly polarised source (a noise
storm or burst: pixels with |V| at least polarisation.source_v_fraction of
the I peak), the angle atan(hypot(slope_Q, slope_U)) from the slopes of Q
and U against V over those pixels. Without such a source, the median |Q|/I
and |U|/I over the disk instead.

**Why.** the tests look for instrumental effects, never solar ones. A
calibration error leaks part of Stokes I into V wherever the Sun is bright,
which raises the disk median; a polarised source covers a few beams and
leaves it unchanged. Linear polarisation does not reach us at these
frequencies (Faraday rotation in the corona removes it), so Q or U that
follows V on a source is a copy of V made by a wrong cross-hand phase (fix
F23). The angle is about that phase error and does not depend on how bright
or polarised the source is. (Before 24 Dec 2026 Q and U were judged by
their brightest pixel over the I peak, which grows with the source: 1 Dec
2015 196-241 MHz failed at 10-14 %, all from a noise storm whose U followed
its V at about 30 degrees.)

**Passes when.** the disk medians are at most polarisation.leakage_fraction and
the angle is at most polarisation.v_to_linear_deg.

Not measurable: when the quiet disk is lost in the noise (disk median of I
below polarisation.disk_detect_min times the off-disk rms), the disk
medians are noise over almost zero and the slopes are unstable; the frame
gets "info: disk not detected, leakage not measurable" and no value.
(Since 30 Dec 2026, André: 26 Nov 2024 202-239 MHz failed with "I to V"
0.48-357 from a disk at 0.09-0.22 times the noise. The fault there is
|V| > I at the storm itself, which test I12 checks.)

**Walkthrough.** A5 (polarisation), B7.

Code: [src/solarburst/qa/tests/image.py:206](../src/solarburst/qa/tests/image.py#L206)

### I05

**Flux ratio of the two channels of a pair**  
calibration test · walkthrough B9 · fix F11

**What.** the flux of the higher channel of a pair over the lower one, within
the flux radius, in the final beam-corrected maps, each map clipped at its
disk level first (quiet_flux_within).

**Why.** the two channels are 1.28 MHz apart. The quiet-Sun spectrum cannot
change much over that, so their ratio is known in advance from the
frequencies alone: (f_high / f_low) ** alpha with alpha in
pair.spectral_index. A ratio outside that range is a calibration error in
one of the two channels. This is how the lost calibrator flags were found
(ratio 1.27 on 4 December 2015, 0.99 after the fix).

**Passes when.** the ratio lies in the expected range widened by
pair.ratio_tolerance. The clipping keeps solar sources out of the verdict:
a noise storm or burst is a few beams wide and is cut to the disk level, and
its spectrum can change over 1.28 MHz while the quiet Sun's cannot. A scale
error on a whole channel still shows in full. (Before 29 Dec 2026 the maps
were not clipped: 27 Aug 2014 196 MHz failed in its burst map, 04:19:55; a
burst-frame warning then hid the instrumental 0.87 at 217 MHz in 11 of 28
maps, because the noise storm there varies by more than the burst limit.)

In a frame where either channel has a burst (peak at least
quiet_sun.burst_peak_factor times that channel's median frame) a ratio outside
the range is a warning that names the burst (31 Dec 2026, André: 26 Mar 2015,
160-161 MHz, the bursts differ between the two channels). The other frames
are judged as before, so a constant scale error still fails (0.80 there).

**Walkthrough.** B9.

Code: [src/solarburst/qa/tests/image.py:339](../src/solarburst/qa/tests/image.py#L339)

### I06

**Same picture in the two channels of a pair**  
calibration test · walkthrough B9

**What.** the correlation of the two beam-corrected maps of a pair over the
flux radius.

**Why.** 1.28 MHz apart, the Sun looks the same. A low correlation means one
channel shows a different picture (a calibration error that moves or
distorts emission), even if the fluxes agree.

**Passes when.** the correlation is at least pair.correlation. Each map is
clipped at its disk level first, so a noise storm or burst (which can look
different 1.28 MHz apart) does not decide the value. In a frame where either
channel has a burst a low correlation is a warning that names the burst, as
in I05 (26 Mar 2015, 160-161 MHz: lowest at the burst frames).

**Walkthrough.** B9.

Code: [src/solarburst/qa/tests/image.py:393](../src/solarburst/qa/tests/image.py#L393)

### I07

**Emission centred on the Sun**  
calibration test · walkthrough B8.6 · fix F9

**What.** the distance between the centroid of the disk emission and the
Sun's centre from the ephemeris, in solar radii.

**Why.** a phase error in the calibration shifts the whole map. Bright regions
can pull the centroid off-centre a little, but a large offset means the
position is wrong.

The map is clipped at the disk level first
(quiet_sun.centroid_ref_percentile), so a compact bright source such as a
noise storm does not pull the centroid.

**Passes when.** the offset is at most quiet_sun.centroid_offset_rsun. In a
burst frame (peak at least quiet_sun.burst_peak_factor times the channel's
median frame) a larger offset is a warning: the burst pulls the centroid
for that frame only, while a calibration error moves every frame. Not
measurable (INFO) when the quiet disk is not detected behind a bright source;
a map with neither disk nor source fails ("no Sun in the map").

**Walkthrough.** B5.2 (position of the Sun), B8.6 (solar coordinates).

Code: [src/solarburst/qa/tests/image.py:426](../src/solarburst/qa/tests/image.py#L426)

### I08

**Image time after the settling seconds of the scan**  
software test · walkthrough B8.4

**What.** the start time of each final image (DATE-OBS) against the start of the
Sun data plus data.quack_s, and against the end of the --timerange given to
P-AIRCARS.

**Why.** the first seconds of a scan are not usable while the instrument settles
(18 Dec 2024, 88 MHz: the first integration 10 times too high, steady after
3 s), and P-AIRCARS drops data.quack_s there. An image that starts earlier
holds those seconds. An image label off in time also places the map at the
wrong time against other instruments (walkthrough: 03:52:26.5 in the header,
03:52:25.5 in the logged command).

**Passes when.** every image starts at or after the data start plus data.quack_s,
and no later than the requested end. DATE-OBS is the centre of the image's
first time bin (8 Dec 2015: 03:36:46.5 for the bin 03:36:45.5-47.5), so the
image starts images.time_bin_max_s / 2 earlier at most (P-AIRCARS averages
the Sun data over at most 2 s). The data start is the first integration
of the Sun data (its centre minus half an integration), or the observation
start in the metafits (DATE-OBS) when the data are no longer kept. Before
31 Dec 2026 (André) the start was judged against the requested start, with
images.time_before_start_s of allowance: P-AIRCARS cuts the imaging data 2 s
before the requested start, so frame 1 of every 2024-2026 day (04:00:03.4 for
04:00:04) failed, although it starts after the settling seconds
(docs/deepdive-storm-days.md, part 2 step 4).

**Walkthrough.** B2.4, B8.4, open questions.

Code: [src/solarburst/qa/tests/image.py:464](../src/solarburst/qa/tests/image.py#L464)

### I09

**Image size as requested**  
software test · walkthrough B8.4

**What.** the pixel size of each final image against the -size given to
WSClean in the imaging log of that channel.

**Why.** the walkthrough found a final image with 290 pixels across where 294
were asked for. A different grid changes the pixel scale assumed later
(flux sums, helioprojective maps).

P-AIRCARS then cuts every final map to 2 x cutout_rsun solar radii
(16 arcmin each) around the centre (`cutout_image` in image_utils.py),
so a map larger than that is expected to come out smaller: 26 Mar 2015,
133.12 MHz, 376 pixels at 52.7 arcsec asked, 364 kept.

**Passes when.** NAXIS1 and NAXIS2 equal the requested size, or the
P-AIRCARS cutout of it (software.cutout_rsun).

**Walkthrough.** B8.4, open questions.

Code: [src/solarburst/qa/tests/image.py:565](../src/solarburst/qa/tests/image.py#L565)

### I10

**Beam-corrected map aligned with the map**  
software test · walkthrough B8.5

**What.** the centroid of the Sun (emission above half the peak) in each map
and in its primary-beam corrected version, both with the same grid header;
the difference in pixels.

**Why.** correcting for the primary beam divides by a pattern that hardly
changes across the Sun; it must not move anything. The walkthrough found
the beam-corrected maps shifted by one pixel. A shift with an unchanged
header misplaces the Sun by the pixel size (about an arcminute).

**Passes when.** the two grids have the same reference pixel and position, and
the centroids differ by at most software.pixel_shift pixels.

**Walkthrough.** B8.5 (correct for the primary beam), open questions.

Code: [src/solarburst/qa/tests/image.py:602](../src/solarburst/qa/tests/image.py#L602)

### I11

**Solar radius in the solar-coordinate maps**  
software test · walkthrough B8.6

**What.** the solar radius written in the helioprojective map headers
(RSUN_OBS, arcsec) against the ephemeris at the map time.

**Why.** the Sun's angular radius changes by 3 % over a year. Code that assumes
a fixed value (958″ instead of 973″ on 4 December 2015) misplaces the limb
and every radius-based measurement.

**Passes when.** the two agree within software.rsun_fraction.

**Walkthrough.** B8.6 (convert to solar coordinates), open questions.

Code: [src/solarburst/qa/tests/image.py:642](../src/solarburst/qa/tests/image.py#L642)

### I12

**Circular polarisation not above intensity at the brightest point**  
calibration test · walkthrough B8.4

**What.** per frame, V/I at the brightest Stokes I pixel on the Sun (within
quiet_sun.flux_radius_rsun), where that pixel is at least
polarisation.peak_min_snr times the off-disk rms.

**Why.** |V| can never be larger than I. A larger value is a fault in the
calibration or the software, whatever the Sun does: a fully polarised noise
storm gives |V/I| = 1 at most. 26 Nov 2024: -1.1 to -2.4 at 202-239 MHz at a
storm 80-230 times above the noise; the same on 10 of 11 days from 2024-2026
above 180 MHz and on none of 8 days from 2014-2015 (cause not confirmed;
docs/deepdive-storm-days.md). I04 cannot see it there, because the quiet disk
is below the noise.

**Passes when.** |V/I| is at most the warn limit of polarisation.peak_v_over_i
(1.0); fails above its fail limit (1.05). A frame whose brightest point is
below polarisation.peak_min_snr times the noise is not judged (info).

**Walkthrough.** A5 (polarisation), B7.

Code: [src/solarburst/qa/tests/image.py:276](../src/solarburst/qa/tests/image.py#L276)

### I13

**Image frames of 10 s**  
software test · walkthrough B8.4

**What.** the step between the start times (DATE-OBS) of consecutive final images
of each channel, against images.frame_step_s.

**Why.** the recipe asks P-AIRCARS for 10 s images, and the movies, bursts and
activity are read in those frames. On the 2024-2026 days P-AIRCARS made 13
frames of 12-14 s over the 167 s scan, not 16 of 10 s (31 Dec 2026, André:
"do 10s images only").

**Passes when.** every step lies within images.frame_step_s plus or minus one
integration of the Sun data (data.integration_s). Steps of 9.9-10.1 s pass
(8 Dec 2015); 12-14 s fail (18 Dec 2024).

**Walkthrough.** B8.4 (make the image).

Code: [src/solarburst/qa/tests/image.py:520](../src/solarburst/qa/tests/image.py#L520)
