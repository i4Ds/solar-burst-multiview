# Deep dive: 17 September 2014 (1094959208), step by step

Follows [deep-dive-template.md](deep-dive-template.md), in the form of the
[4 December 2015 walkthrough](paircars-walkthrough-dec4.md).
Started 25 December 2026, last updated 31 December 2026.

The notebook `walkthrough/paircars_walkthrough_sep17.py` repeats every P-AIRCARS step and plots what it changes.
Its section numbers are the same as here.
All figures in this document come from its last run (calculon job 437669, 28 December 2026), except the two
in section B10, which read the reference run directly.

The pipeline is described in Kansabanik, Bera, Oberoi & Mondal 2023, ApJS (arXiv:2209.06666), called "the paper" below.

**The main finding.**
We image two frequencies 0.7 % apart, 177.91 and 179.20 MHz.
The Sun should be about equally bright at both.
In the final P-AIRCARS image, 179.20 MHz is 1.51 times brighter than 177.91 MHz, and both are about twice as bright
as before the polarisation step.
Up to the polarisation step the two channels agree within 6 % (ratio 0.94–0.97).
Without the polarisation table (called D below) the final image has ratio 0.94.
So both the doubling and the channel difference come from the D table.
The difference is instrumental, not solar: the raw data of the two channels differ by 4 % only (B2.3).
Why the D table raises the Y feed instead of keeping Stokes I fixed is **not confirmed**.

**What was tracked.** The Sun's flux at 179.20 MHz divided by the flux at 177.91 MHz, after each step (B9).

---

# Part A. Background

## A1. The observation

| | Sun | Calibrator |
|---|---|---|
| observation | 1094959208 | 1094949488 (Hydra A, "Hyd A") |
| time (UT) | 03:19:52, 296 s | 00:37:52, 112 s (2.7 h earlier) |
| archive conversion | ASVO job 1152282, AOFlagger off | ASVO job 1152688, AOFlagger off |
| time and frequency steps | 0.5 s, 40 kHz | 0.5 s, 40 kHz |
| receiver attenuation | 14 dB | 1 dB |
| broken tile (metafits) | Tile054 | Tile054 |

We use the coarse channels 139 and 140 (177.91 and 179.20 MHz).
Each coarse channel is 1.28 MHz wide and holds 32 fine channels of 40 kHz.

The Sun shows a noise storm on this day: a compact bright source south-west of disk centre (B10).
NOAA does not list it ([12 July and 17 September deep dive](deepdive-jul12-sep17-2014.md)).

## A2. Terms

- **Visibility.** What one pair of tiles (a baseline) measures in one time step and one channel.
  Short baselines see the whole Sun; long baselines see only small features.
- **XX, YY, XY, YX.** Each tile has two feeds, X and Y, at right angles. XX is the product of the two X feeds of a
  baseline, YY of the two Y feeds. Stokes I = (XX + YY) / 2 is the total brightness.
  Stokes Q is half the difference XX − YY.
- **Flag.** A mark that a data point is bad. Flagged data are not used.
- **Gain.** The factor by which a tile multiplies the signal. Calibration finds the gains and divides them out.
- **Bandpass.** The gains as a function of frequency, one set per tile and feed.
- **Cross-hand phase.** The phase difference between the X and Y feeds, needed for polarisation.
- **Self-calibration.** Finding the gains from the Sun itself: image, predict the data from the image, solve for
  the gains that make data and prediction agree, and repeat.
- **D table (polarisation self-calibration).** A full 2 × 2 matrix per tile, solved with QuartiCal, that corrects the
  X and Y feeds together and the leakage between them.
- **Primary beam.** The sensitivity of a tile across the sky. It is different for X and Y.
- **Jy, kJy.** Flux unit (1 Jy = 10⁻²⁶ W m⁻² Hz⁻¹). "Flux" below is the total within 2 solar radii, unless said otherwise.
- **MK.** Brightness temperature in million kelvin.

Every term is explained at more length in Part A of the [4 December walkthrough](paircars-walkthrough-dec4.md).

## A3. The reference run

One full P-AIRCARS run that keeps every intermediate file (`--keep_backup --keep_calibrated_ms --make_msplot`),
with its own tag `wt_1094959208_ch139-140`, its own copy of the data, and the version of P-AIRCARS used for all
our runs (upstream ddd88cb plus our patches, including the one that keeps calibrator flags).
Images every 10 s over the whole scan, Stokes I, Q, U, V.
The notebook compares each of its steps with this run's files.

---

# Part B. The calibration, step by step

## B2. The raw data

### B2.1 The setup files (metafits)

![B2.1](../figures/quiet2014/sep17_wt/nb/B2_1_1.svg)

*Figure B2.1. What P-AIRCARS reads from the two metafits files: tile positions with the broken tile (054),
the beam-steering delays, and header values.*

- One tile is marked broken in both files: Tile054.
- The Sun was observed with 14 dB attenuation, Hyd A with 1 dB. The difference, 13 dB, is corrected in B3.6.
- The Sun is at 58° altitude, Hyd A at 70°.

### B2.2 The data files (measurement sets)

![B2.2](../figures/quiet2014/sep17_wt/nb/B2_2_1.svg)

*Figure B2.2. (a) One baseline of the Sun data, all 64 fine channels and 4 correlations. (b) When the two
files were taken. (c) Table shape. (d) Flagged share per fine channel as it came from the archive.*

- Sun: 582 steps of 0.5 s, 64 fine channels (177.29–179.81 MHz), 4.8 million rows.
  17.4 % of the data are flagged in the archive. Ten channels are fully flagged: the edges of each coarse channel
  and its centre channel (177.94 and 179.22 MHz).
- Hyd A: 214 steps of 0.5 s, 1.8 million rows, 3.1 % flagged. Only 177.90 and 179.18 MHz are fully flagged.
- XX and YY are about 3,000 correlator units on this short baseline, XY and YX about 300.

### B2.3 Raw spectra on short baselines

![B2.3](../figures/quiet2014/sep17_wt/nb/B2_3_1.svg)

*Figure B2.3. Raw Stokes I amplitude on baselines of 10–100 m, Sun (left) and Hyd A (right). Shaded: the fine
channels the pipeline keeps.*

- The raw Sun is 2,140–2,200 units at 177.91 MHz and 2,080–2,120 at 179.20 MHz: 179.20 MHz is about 4 % fainter.
  This is the uncalibrated starting point of the tracked ratio.
- Both spectra fall at the edges of each coarse channel. This is the shape of the polyphase filter, and the
  bandpass removes it.

### B2.4 Averaging and the ends of the observation

![B2.4a](../figures/quiet2014/sep17_wt/nb/B2_4_1.svg)

*Figure B2.4a. (a) The uv plane for one 0.5 s step. (b) The longest baseline moves 13 wavelengths in the whole scan.
(c, d) How much peak brightness survives averaging in time and in frequency, for a source 76′ from the centre.*

![B2.4b](../figures/quiet2014/sep17_wt/nb/B2_4_2.svg)

*Figure B2.4b. A point source 41′ from the centre, imaged with this observation's baselines. Top: averaging over
frequency. Bottom: averaging over time. Middle columns: what is used and the P-AIRCARS limit; right: an
exaggerated value.*

![B2.4c](../figures/quiet2014/sep17_wt/nb/B2_4_3.svg)

*Figure B2.4c. The first and last seconds of the Sun scan. Red: steps the archive flagged. Orange: the 4 s that
P-AIRCARS cuts at each end ("quack").*

- P-AIRCARS allows up to 62.5 s and 2.96 MHz before smearing costs 10 %. It uses 2 s and 160 kHz, far below.
- At each end it cuts 8 steps of 0.5 s. The first step of the scan is higher than the next ones and is flagged
  by the archive anyway.
- At 5.25 s after the start the Sun is 9 % brighter for one step. It may be a short burst from the noise storm
  (solar, not checked); it falls into the 2 s average and has no visible effect.

### B2.5 All flags are removed at the start

![B2.5](../figures/quiet2014/sep17_wt/nb/B2_5_1.svg)

*Figure B2.5. Flagged share before and after P-AIRCARS's reset, per tile (left) and per time step (right).*

- P-AIRCARS removes all flags of the Sun data, including those of the broken tile 054 (17.4 % → 0 %).
- The Hyd A file carries the `.reset` marker, so its archive flags are kept (our patch).
- The broken tile comes back in the Sun data. It is flagged again later only where the flagging steps find it.

## B3. The flux scale from Hyd A (paper §4.1.5)

### B3.1 Select the Hyd A data used for calibration

![B3.1](../figures/quiet2014/sep17_wt/nb/B3_1_1.svg)

*Figure B3.1. (a) The whole Hyd A scan, 64 fine channels × 214 steps. Boxes: the 24 fine channels per coarse
channel that are kept. Dashed: the 10 s averages. (b, c) The two new files, 24 channels × 10 steps of 10 s.*

- The pipeline keeps fine channels 4–27 and 36–59 (24 of 32 per coarse channel) and averages to 10 s.
- Bright vertical stripes: single 0.5 s steps where all channels jump, the brightest at 00:38:57.
  Interference or a correlator glitch (instrumental, not checked which).
- The pipeline's own file has only 6 channels of 160 kHz; it averaged 4 fine channels into one.
  After all its flagging, 40 % (177.91 MHz) and 49 % (179.20 MHz) of it are flagged.

### B3.2 Mark bad Hyd A data (flagging)

![B3.2](../figures/quiet2014/sep17_wt/nb/B3_2_1.svg)

*Figure B3.2. After the five flagging passes: (left) share of each tile's baselines flagged, (middle) per fine
channel, (right) against baseline length.*

- Tile054 is flagged in full.
- Every baseline shorter than 66.4 wavelengths (112 m) is flagged: the sky model of Hyd A is valid only above that.
  This alone flags 17 % of the data.
- The centre channels 177.90 and 179.18 MHz are fully flagged; all other channels 17 %.
- In total 20.6 % of each file is flagged.

### B3.3 The sky model of Hyd A

![B3.3](../figures/quiet2014/sep17_wt/nb/B3_3_1.svg)

*Figure B3.3. (left, middle) Raw XX amplitude of Hyd A (grey) and the model (colour) against baseline length,
fine channel 2. (right) Median Stokes I on baselines of 112–3000 m: model and raw data × 2.*

- hyperdrive computes the model from the GGSM sky catalogue and the tile beam, in about 3 minutes per channel.
- The model is flat at about 145 Jy across both channels.
- The raw data jump by 15 % at 177.94 and 179.22 MHz, the fine channel just above the flagged centre channel.
  The Hyd A archive flags 177.90 and 179.18 MHz, but the Sun archive flags 177.94 and 179.22 MHz.
  So the Hyd A centre channel seems to be flagged one channel too low, as on 12 July
  ([12 July and 17 September deep dive](deepdive-jul12-sep17-2014.md)). Its effect on the bandpass is not checked.

### B3.4 Compute the bandpass, first round

![B3.4](../figures/quiet2014/sep17_wt/nb/B3_4_1.svg)

*Figure B3.4. (left) Flagged share per fine channel before and after the flagging that follows the first
bandpass. (right) Median first-round bandpass amplitude.*

- The flagging after the first bandpass raises the flagged share from 20 % to 33–40 % (177.91 MHz) and
  38–43 % (179.20 MHz). It flags on the residuals, data minus model.
- With our patch, the existing flags are kept (on 4 December, P-AIRCARS as released removed them).
- The median bandpass is 1.04–1.11, smooth enough; at fine channel 11 the solve fails for lack of tiles.

### B3.5 Compute the bandpass again, and the phase between X and Y

![B3.5](../figures/quiet2014/sep17_wt/nb/B3_5_1.svg)

*Figure B3.5. (1) Bandpass amplitude of the X feed, every 9th tile. (2) Median bandpass, this notebook (24 fine
channels) and the pipeline (6 averaged channels). (3) Cross-hand phase. (4) Calibrated Hyd A over its model,
baselines 112–3000 m.*

- The notebook and the pipeline agree within 1–2 % (panel 2).
- Single tiles vary by ±40 % across the band (panel 1).
- The cross-hand phase turns by 100° (177.91 MHz) and 180° (179.20 MHz) within each coarse channel (panel 3).
  A phase that changes this fast with frequency is a delay between X and Y. It matters for Q, U and V, not for I.
- Calibrated Hyd A comes out 1.45–1.5 times its model, the same at both frequencies (panel 4).
  The image check in B3.7 gives 1.08 and 1.32 instead. The two measures differ (median amplitude of
  noisy visibilities against flux in an image); which one is right is not checked.

### B3.6 Join the two coarse channels and correct for the attenuation

![B3.6](../figures/quiet2014/sep17_wt/nb/B3_6_1.svg)

*Figure B3.6. (left) Median bandpass before and after P-AIRCARS's interpolation. (right) After multiplying by
0.224 for the attenuation difference, this notebook and the pipeline.*

- The 13 dB more attenuation on the Sun is corrected by multiplying the gains by 0.224.
- After the interpolation the median bandpass is 3–5 % lower than before, and it sits at exactly 1.00 at
  3 fine channels of 177.91 MHz and 9 of 179.20 MHz. Before, no channel was near 1.00.
  Why the interpolation does this is **not confirmed** (it may fill flagged solutions with 1, not checked in the code).
- The pipeline's table (crosses) shows the same.

### B3.7 Check: an image of Hyd A (not part of the pipeline)

![B3.7](../figures/quiet2014/sep17_wt/nb/B3_7_1.svg)

*Figure B3.7. Hyd A imaged from the calibrated data: whole field, zoom with all baselines, zoom with the
model's baselines only, the model, and the residual. Top 177.91 MHz, bottom 179.20 MHz. (The title says
36–973 λ, a label left from 4 December; the images use 66–1779 λ, i.e. 112–3000 m. The model comes from GGSM,
not GLEAM-X as the panel says.)*

- Hyd A is at the right place, and the residual is noise-like (1.4 and 1.6 Jy/beam rms).
- Peak 149 Jy/beam at both frequencies; the model peaks at 136 and 140 Jy/beam.
- Flux within 5°: 250 Jy (model 232 Jy, ratio 1.08) at 177.91 MHz and 294 Jy (model 223 Jy, ratio 1.32) at 179.20 MHz.
  So the flux scale from Hyd A may differ by up to 20 % between the two channels. The Sun after the Hyd A
  tables does not show this (B4.2, ratio 0.97). Not followed up.

## B4. The Sun data used for self-calibration (paper §4.1.2, §4.1.3)

### B4.1 Snapshots, one per minute

The pipeline takes 5 snapshots of 60 s (03:19:58 to 03:23:58 UT) for self-calibration.
The notebook makes the same file with 24 fine channels and moves the phase centre to the Sun.
No figure: the file is the same as the pipeline's except for the channel width.

### B4.2 Apply the Hyd A tables to the Sun

![B4.2](../figures/quiet2014/sep17_wt/nb/B4_2_1.svg)

*Figure B4.2. (left) The Sun's Stokes I on baselines of 10–100 m: raw × 10, after the Hyd A tables, and the
pipeline (crosses). (right) This notebook over the pipeline.*

- After the Hyd A tables the Sun has 21.1 kJy at 177.91 MHz and 20.5 kJy at 179.20 MHz (median of the middle
  four fine channels). **Ratio 0.970.**
- The notebook and the pipeline agree within a few %, except two single channels (10 % and 7 %).
- Inside the 177.91 MHz channel the calibrated Sun rises from 18.8 kJy (lower half) to 23.5 kJy (upper half),
  a 25 % step. The raw data are flat. The pipeline shows the same step.
  The median bandpass of B3.6 explains at most 6 % of it; the cause is **not confirmed**.

## B5. Intensity self-calibration (paper §3, §4.1.4, §6.1)

### B5.1 Imaging settings

- Pixel 52″, 376 × 376 pixels, Briggs weighting 0, baselines from 10 wavelengths.
- 11 rounds: rounds 0–3 solve the phase only and clean to 5σ; rounds 4–7 solve amplitude and phase and clean to 4σ;
  rounds 8–10 clean to 3σ.

### B5.2 Starting model and position of the Sun

![B5.2](../figures/quiet2014/sep17_wt/nb/B5_2_1.svg)

*Figure B5.2. The data (grey) and the starting model (colour) against baseline length: a Gaussian disk.*

- The starting model is a Gaussian disk at the Sun's position. It falls to nothing beyond about 300 wavelengths.
- The data stay at a few tens of Jy on long baselines: that is the compact noise-storm source and noise.

### B5.3 The self-calibration rounds

![B5.3a](../figures/quiet2014/sep17_wt/nb/B5_3_1.svg)

*Figure B5.3a. Images after rounds 0, 3, 4, 6 and 10. Top 177.91 MHz, bottom 179.20 MHz. Dotted circle: the
optical disk.*

![B5.3b](../figures/quiet2014/sep17_wt/nb/B5_3_2.svg)

*Figure B5.3b. (left) Flux within 2 solar radii per round. (middle) Gain amplitudes of the last round, divided
by their median. (right) Median bandpass of the last round.*

- Flux stays at 36–41 kJy through the rounds. It dips by 25 % at round 5, the second amplitude round, and
  recovers by round 7. The pipeline shows the same dip (32.0 and 29.1 kJy).
- The notebook and the pipeline agree within 1–5 % in every round.
- The compact source south-west of disk centre and a smaller one at the west limb are there from round 0 (solar).
- After the last round: 38.8 kJy at 177.91 MHz and 36.4 kJy at 179.20 MHz. **Ratio 0.939.**
- Single-tile gains spread from 0.5 to 1.5 around their median; the median bandpass is flat within 2–4 %.

## B6. Bandpass self-calibration

The notebook does not repeat this step for this day. It is explained in the [4 December walkthrough](paircars-walkthrough-dec4.md), B6.

## B7. Polarisation self-calibration (paper §3)

### B7.1 Images, beam and leakage

![B7.1](../figures/quiet2014/sep17_wt/nb/B7_1_1.svg)

*Figure B7.1. Round 0 of the polarisation self-calibration. Stokes I, Q, V; Q after the primary-beam correction;
Q after the leakage correction; the model of Stokes I used to predict the data. Top 177.91 MHz, bottom 179.20 MHz.
Q and V in red (positive) and blue (negative).*

- Before the D step, Stokes Q covers the whole disk: 11.6 kJy at 177.91 MHz and 12.4 kJy at 179.20 MHz,
  about 30 % of Stokes I. So XX is well above YY.
- On short baselines XX is 1.85 times YY at 177.91 MHz and 2.0 times at 179.20 MHz.
- After the beam correction Q is negative, −9.3 and −11.0 kJy (−24 % and −30 % of I).
  The beam model's X/Y difference is larger than the one in the data.
- The leakage correction removes it: Q −0.1 and −0.3 kJy. Measured leakage of I into Q: −20 % and −25 %.
- The quiet Sun is not expected to be linearly polarised, so this Q is instrumental.

### B7.2 The solve and the rescaling

![B7.2](../figures/quiet2014/sep17_wt/nb/B7_2_1.svg)

*Figure B7.2. Gain amplitudes of the D table: raw solve, after flagging, after P-AIRCARS's normalisation. X feed
solid, Y feed dashed. Right: the data after applying the normalised table, over the data before, on baselines
of 10–100 m.*

- Raw solve: X gains 1.09–1.12, Y gains 0.88–0.91. Applying it would lower XX by 15–20 % and raise YY by
  14–23 %: it would even out the two feeds while keeping Stokes I about fixed.
- P-AIRCARS then normalises the table (`quartical_matrix_normalize`, paper eq. 21). After that the X gains are
  0.84–0.85 and the Y gains 0.54–0.56.
- Applying the normalised table multiplies XX by 1.31–1.41 and YY by 3.35–3.56.
  XX goes from 42.6 to 55.9 kJy and YY from 23.1 to 82.1 kJy at 177.91 MHz; at 179.20 MHz XX from 40.8 to
  57.5 kJy and YY from 20.3 to 68.0 kJy.
- So Stokes I roughly doubles, and YY ends up above XX: the imbalance is overcorrected.
- XX after the D step: 55.9 and 57.5 kJy. **Ratio 1.029.**
- The pipeline's own round-0 table agrees with the notebook at 177.91 MHz (XX × 1.23, YY × 3.06), but not at
  179.20 MHz (XX × 1.81, YY × 6.12). Why the two differ there is not checked.

### B7.3 An experiment: rescale by the median instead

No figure. The same table, normalised so that the median gain stays at 1, multiplies XX by 0.94 and 0.98 and
YY by 1.04. Stokes I then stays the same within a few %, and the two feeds come closer.
This is the same experiment as in the [4 December walkthrough](paircars-walkthrough-dec4.md), B7.3.
It has not been tried in a full pipeline run on this day.

### B7.4 Rounds 1–7 (pipeline)

![B7.4](../figures/quiet2014/sep17_wt/nb/B7_4_1.svg)

*Figure B7.4. The pipeline's polarisation rounds: (left) Stokes I flux per round, (right) the measured leakage
into Q and U per round.*

- Round 1 doubles Stokes I at 177.91 MHz (39 → 74 kJy) and triples it at 179.20 MHz (35 → 115 kJy).
  The later rounds add a little: 81 and 131 kJy at the end.
- The leakage into Q changes sign: −18 % and −30 % in round 0, then +29–31 % (177.91 MHz) and +34–47 %
  (179.20 MHz) in rounds 1–3. After round 4 it is near 0.
- So the channel difference appears in round 1, in the D table.

## B8. The final 10 s image (paper §4.2, §6.2)

### B8.1 Select the data

The whole scan, 03:19:59–03:24:39 UT, in 2 s steps, 24 fine channels, phase centre on the Sun. No figure.

### B8.2 Apply the calibration

Stokes I on baselines of 10–100 m, median over fine channels:

| | 177.91 MHz | 179.20 MHz |
|---|---|---|
| after the Hyd A tables | 21.4 kJy | 20.1 kJy |
| after the self-calibration tables, without D | 33.3 kJy | 30.6 kJy |
| after the D table as well (final) | 68.1 kJy | 110.5 kJy |

### B8.3 Mark bad data (flagging) (paper §5)

The flagger marks 7.4 % (177.91 MHz) and 8.5 % (179.20 MHz) of the final data as bad.
P-AIRCARS's `flagger()` crashes when called without a memory figure (see "Found in the code" below); the
notebook passes 8 GB, as the pipeline does.

### B8.4–B8.6 The image, the beam and solar coordinates

![B8.6](../figures/quiet2014/sep17_wt/nb/B8_6_1.svg)

*Figure B8.6. The final 10 s image: without the D correction, with it (as the pipeline), corrected for the
primary beam, and the pipeline's helioprojective map. Top 177.91 MHz, bottom 179.20 MHz. Same colour scale
within each row.*

- Without D: 38.3 kJy and 36.0 kJy. **Ratio 0.941.**
- With D (as the pipeline): 78.1 kJy and 117.7 kJy. **Ratio 1.507.** The pipeline's own images: 79.1 and 121.4 kJy.
- Corrected for the primary beam: 94.4 and 141.9 kJy. The beam gain at the peak is 0.82 and 0.85.
- The restoring beam is 213″ × 199″ at both frequencies.
- The helioprojective map is the pipeline's product (P-AIRCARS's `final_hpcs`), in Jy/beam.

## B9. The ratio through the pipeline

![B9](../figures/quiet2014/sep17_wt/nb/B9_1.svg)

*Figure B9. Flux at 179.20 MHz over flux at 177.91 MHz after each step.*

| step | 177.91 MHz (Jy) | 179.20 MHz (Jy) | ratio |
|---|---|---|---|
| raw data, short baselines (B2.3, correlator units) | | | 0.96 |
| Sun after Hyd A tables, short baselines (B4.2) | 21,124 | 20,483 | 0.970 |
| after intensity self-calibration, image (B5.3) | 38,799 | 36,443 | 0.939 |
| after polarisation round 0, short baselines, XX (B7.2) | 55,896 | 57,513 | 1.029 |
| final 10 s image (B8.4) | 78,054 | 117,662 | 1.507 |
| final 10 s image without D (B8.4) | 38,262 | 36,023 | 0.941 |
| corrected for the primary beam (B8.5) | 94,389 | 141,859 | 1.503 |

The ratio stays at 0.94–0.97 until the D table is applied. With it, 1.51.

## B10. The reference run

![Reference run maps](../figures/quiet2014/sep17_wt/ref_run_maps.svg)

*Figure B10a. The reference run's final maps, mean of 28 images of 10 s, Stokes I in brightness temperature
(0–1.6 MK). Contours at 30, 50, 70 and 90 % of the peak. Dashed circles: 1 and 2 solar radii.*

- The noise-storm source peaks at 3.7 MK (177.91 MHz) and 5.1 MK (179.20 MHz), at (+190″ to +230″, −340″).
- The disk is about 0.7 MK at 177.91 MHz and 1.2–1.4 MK at 179.20 MHz. The quiet Sun should be about the same
  at both; the difference is the D table (B9).

![D tables per round](../figures/quiet2014/sep17_wt/dtable_rounds.svg)

*Figure B10b. The D tables the reference run stored, per round: (left) median gain amplitude over tiles,
(right) how much the phases of the tiles agree (1 = same phase on every tile).*

- In rounds 0–2 the Y gains are 0.55 (177.91 MHz) and 0.36–0.40 (179.20 MHz), the X gains 0.90 and 0.75–0.82.
  Lower gains mean a larger correction, so 179.20 MHz is raised more.
- We tested whether tiles with different phases shrink the normalised gains. The phases agree well
  (0.71–0.96), so this does not explain the low gains. **Hypothesis not supported.**
- Rounds 3–6 have Y gains of 1.15–1.22 and phases that agree exactly (1.00). These may be the leakage tables,
  not D tables (not confirmed).

---

## Trial: D table with the brightness restored

Run on 31 December 2026 on a copy of the data (`scripts/calculon/deepdive/leakage_scale_trial.py`).
Each D table gets one factor for the whole scan (0.49 at 177.91 MHz, 0.31 at 179.20 MHz) that gives back the
Sun's flux from before the D step.

![Flux of the quiet disk and ratio, 27 August and 17 September 2014](../figures/quiet2014/aug27_dd/leakscale/flux_ratio.svg)

![Brightness without the D table, as now, and in the trial](../figures/quiet2014/aug27_dd/leakscale/sep17_brightness.svg)

- The ratio of the quiet disk goes from 1.48 to 0.92, the same as without the D table.
- The disk is then 0.4 MK. Whether that is the true brightness is not tested.

![Polarisation without the D table, as now, and in the trial](../figures/quiet2014/aug27_dd/leakscale/sep17_polarisation.svg)

- The polarisation is not repaired. At 179.20 MHz the D table gives the quiet disk V/I = −8 %, at 177.91 MHz 0 %.
  **Instrumental.**
- The noise storm has opposite circular polarisation in the two channels (+40 % and −56 %) already without the
  D table, so an earlier step is wrong too. The cause is not confirmed.

---

## Found in the code, not confirmed by a test

- The normalisation of the D table (`quartical_matrix_normalize`) does not keep Stokes I fixed; on this day it
  doubles it (B7.2). Whether this is intended is not confirmed.
- The bandpass interpolation sets the median gain to exactly 1.00 at several fine channels (B3.6); the cause is not confirmed.
- All flags of the Sun data are removed at the start, including the broken tile's (B2.5).

## Bugs found

- `flagger()` in `utils/uvflagger.py` leaves `nchunk` unset when called without a memory figure (`absmem` ≤ 0,
  the default is −1), and crashes with an `UnboundLocalError`. `do_uvsub_flag` has the same default and crashes
  the same way. The pipeline itself always passes a memory figure, so pipeline runs are not affected.
  Not yet written up for the developers; André reviews it first.

## Where the code differs from the paper

- The calibrator has a different attenuation; the code corrects for it (B3.6).
- The code flags with CASA tools, not the paper's own method (B3.2).
- The code uses five fixed snapshots instead of searching for the best time (B4).
- The code cleans deeper (5σ to 3σ) and uses baselines from 10 λ (B5).
- The code solves D as a full matrix, so D also contains the gains (B7).

## Open questions

- Why does the normalised D table raise the Y feed instead of keeping Stokes I fixed (B7.2)?
- Why are the D gains lower at 179.20 MHz than at 177.91 MHz (B10b)?
- Does the median normalisation of B7.3 give a ratio near 1 in a full pipeline run?
- What causes the 25 % step inside the 177.91 MHz channel after the Hyd A tables (B4.2)?
- Is the Hyd A centre channel flagged one channel too low, and does it matter (B3.3)?
- Why does Hyd A come out 1.08 times its model at 177.91 MHz but 1.32 times at 179.20 MHz in the image (B3.7)?
- Why do the pipeline's and the notebook's round-0 D tables differ at 179.20 MHz (B7.2)?

---

## Where it is in the code

P-AIRCARS as used for all our runs (upstream ddd88cb plus our patches), files under `paircars/` on calculon.
Line numbers are those of the [4 December walkthrough](paircars-walkthrough-dec4.md) where unchanged.

| Step | Code |
| --- | --- |
| Main program | `pipeline/master_flow.py` (`master_control`) |
| Averaging limits (B2.4) | `utils/calibration.py` (`calc_time_smearing_timewidth`) |
| Reset of flags (B2.5) | `master_flow.py`, `casatasks.py` |
| Select data (B3.1, B4.1, B8.1) | `do_target_split.py`, `casatasks.py`, `ms_metadata.py` |
| Flag Hyd A (B3.2) | `flows.py`, `utils/flagging.py`, `basic_cal.py` |
| Hyd A model (B3.3) | `import_model.py` (hyperdrive, GGSM) |
| Bandpass, cross-hand phase (B3.4, B3.5) | `basic_cal.py`, `crossphasecal.py` |
| Join, interpolation, attenuation (B3.6) | `utils/calibration.py` (`interpolate_bpass`) |
| Apply Hyd A (B4.2) | `do_apply_basiccal.py`, `do_selfcal.py` |
| Intensity self-calibration (B5) | `do_selfcal.py`, `selfcal_utils.py` |
| Polarisation self-calibration (B7) | `do_selfcal.py`, `selfcal_utils.py`, `utils/calibration.py` (`quartical_matrix_normalize`) |
| Final image (B8) | `do_apply_selfcal.py`, `flows.py`, `utils/uvflagger.py` (`flagger`), `do_imaging.py`, `single_image_mwapbcor.py` |

| Our files | What |
| --- | --- |
| `walkthrough/paircars_walkthrough_sep17.py` | the notebook (cells `# %%`) |
| `walkthrough/wt.py`, `walkthrough/wt_figs.py` | shared helpers and figures |
| `scripts/calculon/deepdive/sep17_wt_ref.sbatch` | the reference run |
| `scripts/calculon/deepdive/sep17_wt_nb.sbatch` | runs the notebook on calculon |
| `scripts/calculon/deepdive/sep17_dtable.py` | reads the stored D tables (B10b) |
| `scripts/deepdive/sep17_ref_maps.py`, `scripts/deepdive/sep17_dtable_fig.py` | Figures B10a and B10b |

Data on calculon: `/scratch/andre_csillaghy/qs/deepdive/1094959208/wt/`; reference run under
`/scratch/andre_csillaghy/paircars/out/wt_1094959208_ch139-140/`.
