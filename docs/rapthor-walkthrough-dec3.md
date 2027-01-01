# Rapthor walkthrough, 3 December 2015

This document follows one rapthor run step by step, from the raw MWA data to a map of the Sun.
The run is **raw_A5** on **coarse channel 84 (107.5 MHz)** of the Sun scan of 3 December 2015, 03:39–03:44 UT (observation 1133149192).
It is the run shown in Highlight 1.
The notebook `walkthrough/rapthor_walkthrough.ipynb` makes every figure here from the run's own files; its sections have the same numbers.
An online copy with the figures is at https://claude.ai/artifact/6hgq2uLCeWLRkBPqABEtZQ; keep it in step with this file.

The background on interferometers (visibilities, baselines, cleaning, flux units) is in Part A of the [P-AIRCARS walkthrough](paircars-walkthrough-dec4.md) and is not repeated here.

# Why use rapthor for the Sun?

For our maps there is no reason to: P-AIRCARS is better on this scan, and rapthor is no longer part of the quiet-Sun pipeline.
The comparison below uses the P-AIRCARS maps of 22–23 December 2026 and the rapthor maps of 4–5 December, measured in the same way.

![Maps](../figures/quiet2015/rapthor_walkthrough/C1_maps_vs_paircars.png)

*Top: our current P-AIRCARS pipeline, calibrated on Cen A. Bottom: rapthor, calibrated on 3C444. Same scan, same colour scale. White line: 12 % of the peak; black: 80 %. Rapthor shows false emission around the Sun below 125 MHz and a patchy, too faint Sun at 217.6 MHz.*

![Spectra](../figures/quiet2015/rapthor_walkthrough/C2_spectra_vs_paircars.png)

*Flux, peak, and peak divided by the noise outside the Sun, for all 24 channels. The noise is 1.7 to 25 times lower, relative to the peak, with P-AIRCARS. P-AIRCARS has its own steps to explain: the flux jumps by a third between 97.3 and 98.6 MHz, and the noise is higher at 178–179 MHz.*

- **What rapthor is made for does not help here.** Its strength is to calibrate many directions separately, over a wide field of small sources. The Sun fits inside one direction, and we used one.
- **What we need it did not do in our runs:** 10 s images and polarisation. We ran it for one Stokes I map per scan and channel.
- **The comparison is not of the programs alone.** The calibration source differs, P-AIRCARS also corrects amplitudes, and its mean is over 28 images of 10 s. Which of these makes the difference was not tested.
- **The 3C444 data carry interference flags from the archive (AOFlagger on)**, which our pipeline does not accept. The rapthor maps are therefore not results to publish.

What the exercise gave: an independent program agrees with P-AIRCARS on the general shape of the Sun, and on the flux within 20 % in 15 of 24 channels.
Rapthor could be worth another look for faint sources away from the Sun, or for data where the ionosphere differs across a wide field. Neither was tried.

# Part A. Background

## A1. What rapthor is

Rapthor is a self-calibration pipeline written for the European LOFAR telescope by David Rafferty and colleagues at ASTRON and the University of Hamburg.
It takes data that are already calibrated in a simple way, and improves the calibration in rounds, using the sky it sees.
It can calibrate different parts of the sky separately ("directions"), because the ionosphere bends the radio waves differently in different directions.

Rapthor does not do the work itself.
It runs three programs, in the order its settings ask for:

| program | what it does in rapthor |
|---|---|
| **DP3** | reads and writes the data, fits the gains, subtracts sources |
| **WSClean** | makes the images and cleans them |
| **PyBDSF** | finds the sources in an image and writes them as a list, the **sky model** |

We use a version built for the MWA by d3v-null (`rapthor-mwa`), which adds the MWA tile beam to DP3 and WSClean.

**Reference paper.**
Rapthor has no paper of its own: its documentation names the developers but asks for no citation.
The method it implements, calibration in many directions with facets, is described in van Weeren et al. (2016), *LOFAR facet calibration*.
The programs it runs have their own references (list at the end).

## A2. From raw data to a map

Rapthor expects data that are already calibrated on a known source.
On LOFAR another pipeline, LINC, does this.
On the MWA we did it ourselves with DP3, the same program rapthor uses inside (B2–B5).
P-AIRCARS and our CASA remake do the same job with CASA.

![A1](../figures/quiet2015/rapthor_walkthrough/A1_chain.svg)

*Figure A1. The whole chain. Blue: our steps before rapthor. Orange: rapthor. Green: conversion of the map to brightness temperature. Section numbers in brackets.*

## A3. Self-calibration in rounds

The first calibration (from 3C444, a bright source observed 3.4 hours after the Sun) is not perfect.
The ionosphere changes between the two observations and across the sky.
Self-calibration uses the target itself: it makes an image, takes the image as a model of the sky, fits the gains that make the data agree best with that model, and makes a better image with the new gains.
Each repetition is a **round**.

![A2](../figures/quiet2015/rapthor_walkthrough/A2_round.svg)

*Figure A2. One rapthor round. The sources outside the image are subtracted only in round 1. The new sky model from PyBDSF starts the next round.*

In our runs rapthor fits only **phases**, one per tile every 10 s and a second, slower one every 60 s, never amplitudes.
A phase error shifts and blurs the image but does not change the total flux.
An amplitude fit could absorb part of the Sun's flux into the gains, because our model of the Sun is never complete.

## A4. Directions and facets

When rapthor calibrates in several directions, it groups the sources of the sky model into **patches**.
Each patch gets its own gains.
The image is then cut into **facets**, one per patch, and each facet is made with the gains of its patch.

For a field of many faint sources this follows the ionosphere across the sky.
On the Sun it goes wrong: rapthor picks the brightest sources as patch centres, and the brightest "sources" are all pieces of the Sun.
In a test with up to 8 directions (run raw_B, 4 December 2026), 7 of the 8 patches fell on the Sun.
All the runs in this document use **one patch for the whole field**.

![A3](../figures/quiet2015/rapthor_walkthrough/A3_directions.svg)

*Figure A3. Left: the run of this document, all 552 sources in one patch. Right: the raw_B test, rapthor's own grouping into 8 patches; the patches crowd onto the Sun (black square: the 2° image). Direction-dependent calibration is left for later.*

## A5. The data

| | Sun | 3C444 (calibrator) |
|---|---|---|
| observation | 1133149192 | 1133161488 |
| time (UT) | 03:39–03:44 | 07:04–07:05 |
| coarse channels | 84–85 (106.9–109.4 MHz) | 84–85 |
| time step, channel width | 2 s, 80 kHz | 2 s, 80 kHz |
| receiver attenuation | 14 dB | 1 dB |
| interference flags from the archive (AOFlagger) | off | on (both copies on the NAS) |

Each coarse channel is 1.28 MHz wide and is split into 16 fine channels of 80 kHz.
Rapthor works on coarse channel 84 only, averaged to 8 channels of 160 kHz.

# Part B. Step by step

## B1. The raw data

Before any calibration the amplitudes are in arbitrary correlator units.
The Sun dominates its scan: short baselines, which see the whole Sun, are about 40 times stronger than long ones, which resolve it.
3C444 is a point-like source, so its amplitude is about the same on all baselines.

One tile, **Tile015**, gives no signal: every pair of tiles that includes it has an amplitude of exactly 0.
It is not marked as bad in the data or in the setup file, so we flag it ourselves in both scans.

![B1](../figures/quiet2015/rapthor_walkthrough/B1_raw.svg)

*Figure B1. Left and middle: raw amplitude of every pair of tiles against baseline length, one 2 s time step. Black: pairs with Tile015, all exactly 0 (drawn at the bottom). Right: the median amplitude of each tile in the 3C444 scan.*

## B2. A sky model for 3C444

To calibrate on 3C444, DP3 needs to know what the sky around it looks like.
We take it from GGSM, the MWA's catalogue of the radio sky, built mostly from the GLEAM survey.
We keep the 300 brightest sources within 20° of the pointing, 1039 Jy in total at 200 MHz.
3C444 is the brightest of them (57 Jy at 200 MHz), but the other 299 together hold 18 times more flux, so they must be in the model.
The catalogue gives each source's flux at 200 MHz and how it changes with frequency, so DP3 can compute it at 108 MHz.

All sources go into **one patch**.
Without that, DP3 treats each source as its own direction and fits 300 sets of gains; our first try did this and never converged.

![B2](../figures/quiet2015/rapthor_walkthrough/B2_skymodel.svg)

*Figure B2. Left: the 300 sources, size and colour by flux; red edges: extended sources. Dashed: 20° from the pointing. Right: how many sources of each flux.*

## B3. Gains from 3C444

DP3 now fits, for every tile and every 80 kHz channel, one complex **gain** per feed (X and Y): an amplitude and a phase that turn the raw numbers into janskys.
It compares the data with the sky model, predicted through the MWA tile beam, and adjusts the gains until they agree.
One set of gains is fitted for the whole 1.8 min scan, averaged to 8 s steps to keep it within memory.
Baselines shorter than 50 wavelengths are not used, because they see large-scale emission from the Galaxy that the catalogue does not contain.

The result is smooth: the amplitude changes little across the band, and each tile's phase is nearly constant.
The amplitude dips at the boundary of the two coarse channels (108.2 MHz), at the edges of the receiver's filters.

![B3](../figures/quiet2015/rapthor_walkthrough/B3_gains.svg)

*Figure B3. Gains of six tiles and the median of all tiles, for the X feed (left) and the Y feed (right). Top: amplitude. Bottom: phase relative to Tile011. Grey line: boundary between coarse channels 84 and 85. Tile015 has no gains (flagged).*

## B4. Apply the gains to the Sun

DP3 applies the 3C444 gains to the Sun scan.
In the same pass it does three more things:

1. It keeps coarse channel 84 and flags its two edge channels and its centre channel, which the receiver spoils.
2. It moves the **phase centre** from the telescope pointing to the Sun, 0.57° away. The phase centre is the direction where all baselines have phase zero; it becomes the centre of the image.
3. It averages pairs of channels to 160 kHz.

After this step the amplitudes are in janskys.
Short baselines now see about 30 000 Jy, the Sun's total flux, and their phases gather near zero, as they should for a bright source at the phase centre.

![B4](../figures/quiet2015/rapthor_walkthrough/B4_apply.svg)

*Figure B4. Left: raw Sun data. Middle: the same after calibration, in janskys. Right: phase of the short baselines (under 60 wavelengths); grey before, orange after calibration and the shift to the Sun.*

## B5. Correct for the attenuation

The MWA can weaken its signal before digitising it, so that a bright source does not overload the receiver.
For the Sun scan this **attenuation** was 14 dB; for 3C444 it was 1 dB.
Gains fitted on 3C444 therefore leave the Sun 13 dB too faint, a factor of 10^1.3 = 19.95 in power.
We multiply the calibrated Sun data by 19.95.
P-AIRCARS makes the same correction.

Without it, the final map came out 19 times too faint (1.5 kJy instead of 29.9 kJy).

![B5](../figures/quiet2015/rapthor_walkthrough/B5_attenuation.svg)

*Figure B5. Left: receiver attenuation of the two scans. Middle and right: rapthor's final map without and with the correction, on one colour scale. White circle: the visible Sun.*

The data are now ready for rapthor.

## B6. Rapthor's starting sky model

Rapthor needs a first sky model to start from.
Its own way of making one assumes LOFAR's resolution, so we make it ourselves with WSClean: an image of the whole field, 16° across, cleaned, with the list of its clean components.
A **clean component** is one point of the clean model with its flux.

We keep every component on the Sun and, elsewhere, only positive components where the tile beam is at least 0.2 of its peak.
552 of 687 components are kept, 41 kJy in total as observed.
32.5 kJy of it lies within 1° of the Sun.
The other 8.6 kJy is spread over 170 components further out.
The catalogue (GGSM) lists only about 2 kJy of real sources within 10° of the Sun, so most of these are probably sidelobes of the Sun, not real sources (not confirmed).

![B6](../figures/quiet2015/rapthor_walkthrough/B6_start_model.svg)

*Figure B6. Left: the 16° image with its clean components, green kept, red dropped. Right: the flux of the components against distance from the Sun.*

## B7. Group the sources into patches (round 1)

Rapthor first groups sources that lie close together into clumps; around the Sun it finds 339 clumps.
It then forms the calibration patches.
To stay within the one direction we allowed, it raises its flux threshold until only one patch is left (11 383 Jy here), so every source ends up in the same patch.
The clumps around the Sun lie on rings about 0.25° and 0.5° from its centre; this too looks like sidelobes rather than real sources (not confirmed).

![B7](../figures/quiet2015/rapthor_walkthrough/B7_patches.svg)

*Figure B7. Left: the whole field, one patch. Right: the 2° around the Sun, each clump in its own colour. Orange circle: the visible Sun. Black square: the image.*

## B8. Calibrate: fit the phases (round 1)

DP3 predicts the visibilities of the sky model through the tile beam and fits **one phase per tile every 10 s**, the same for both feeds and all 8 channels.
It then fits a second phase per tile every 60 s on top of the first, which catches slower changes with less noise.
Baselines shorter than 20 wavelengths are left out of both fits.
These phases are applied on top of the 3C444 gains.
The figure shows the 10 s phases.

In round 1 the phases stay within about 10° of zero: the 3C444 calibration was already close.
In rounds 2 and 3 the outer tiles, more than 500 m from the centre of the array, take a fixed offset that grows from round to round (Tile121, 1.4 km out: −10°, −30°, −60°).
Within each round the phases move by only 1–7° over the 5 minutes, more for the outer tiles.
A fixed phase offset on the long baselines shifts fine structure in the image; it may be what moves brightness between rounds in B12 (not confirmed).

![B8](../figures/quiet2015/rapthor_walkthrough/B8_phases.svg)

*Figure B8. Top: the phase of six tiles every 10 s, relative to Tile011, in rounds 1–3. Bottom: how much each tile's phase varies during the scan, against the tile's distance from the array centre.*

## B9. Subtract the sources outside the image (round 1)

The image covers only 2° around the Sun.
Sources outside it would leave their sidelobes in the image, so DP3 predicts them with the new phases and subtracts them from the data.
In round 1 this removes 167 sources, 17 % of the model flux.
Rapthor does this only in the first round.

![B9](../figures/quiet2015/rapthor_walkthrough/B9_outliers.svg)

*Figure B9. Red: the sources outside the image, subtracted. Green: the sources inside the image, kept. Black square: the image.*

## B10. Make the image (round 1)

WSClean makes the image of the 2° around the Sun with 40″ pixels, from the calibrated data.
It cleans with several scales at once (**multiscale cleaning**), which suits extended emission like the Sun.
It cleans only inside a **mask**, the region where the image is at least 3 times the noise.
The resolution, the size of the clean beam, is 250″ × 233″.

The cleaned image peaks at 492 Jy per beam.
The residual still shows ±40 Jy per beam around the limb: the clean model does not hold all of the Sun.
In earlier runs with a shallower clean, this missing faint corona made a false bulge appear below the south limb (Highlight 1); cleaning until the noise and with a 3σ mask (run A5) removed it.

![B10](../figures/quiet2015/rapthor_walkthrough/B10_image.svg)

*Figure B10. Round 1: the dirty image, the cleaned image, the clean model and the residual. Dashed circle: the visible Sun. Offsets from the Sun in arcminutes, east to the left.*

## B11. Find the sources: a new sky model (round 1)

PyBDSF looks for islands of emission in the image and fits each with Gaussians.
On the Sun it finds one island and describes it with 34 Gaussians, 27.5 kJy in total.
This list replaces the starting model for the next round.
Five components are negative, the largest −999 Jy, probably because Gaussians fit a shape this smooth only roughly.

![B11](../figures/quiet2015/rapthor_walkthrough/B11_pybdsf.svg)

*Figure B11. Left: the components of the new sky model over the round 1 image. Right: their fluxes.*

## B12. Rounds 2 and 3

Rounds 2 and 3 repeat B8, B10 and B11 with the new sky model.
The peak grows from 492 to 507 Jy per beam.
Between rounds 1 and 2 brightness moves from the northern half of the disc onto the southern ridge; between rounds 2 and 3 little changes.
The 80 % contour therefore loses its northern part.
The noise in the image stays at about 4.6 Jy per beam, so the dynamic range (peak / noise) is about 110.

![B12](../figures/quiet2015/rapthor_walkthrough/B12_rounds.svg)

*Figure B12. Top: the image after rounds 1, 2 and 3 on one scale, cyan: 80 % of each peak. Bottom: the differences between rounds; red brighter, blue fainter.*

## B13. Brightness temperature, and the other pipelines

The final image is corrected for the tile beam and converted from janskys per beam to **brightness temperature** with the Rayleigh–Jeans law, using the clean beam from the image header.
It is then rotated to solar north and compared with our CASA remake, P-AIRCARS, and the Sun in extreme ultraviolet (SDO/AIA 193 Å).

| 107.5–108.1 MHz | peak T_B | flux within 2 R☉ |
|---|---|---|
| our CASA remake | 0.89 MK | 29.4 kJy |
| P-AIRCARS, no self-calibration | 0.83 MK | 28.3 kJy |
| P-AIRCARS, self-calibration | 0.82 MK | 27.5 kJy |
| rapthor, round 1 | 0.89 MK | 29.9 kJy |
| rapthor, round 3 | 0.92 MK | 29.9 kJy |

The flux agrees within about 10 %.
These are the P-AIRCARS maps of November, calibrated on 3C444 like rapthor, so only the CASA flux scale is independent; the current P-AIRCARS maps are shown at the top of this document.
After round 3, rapthor's brightest emission is a ridge south of disc centre, as in our CASA remake; P-AIRCARS also has a northern patch, which rapthor shows after round 1 and loses in rounds 2 and 3.

![B13](../figures/quiet2015/rapthor_walkthrough/B13_compare.svg)

*Figure B13. Top: our CASA remake, P-AIRCARS without and with self-calibration, rapthor after rounds 1 and 3, on one temperature scale; black lines at 70–95 % of each peak. Bottom: AIA 193 Å with each map's 50 % (dashed) and 80 % (cyan) contours.*

# What we had to change, and why

| problem | what we saw | what we did |
|---|---|---|
| hyperdrive, the MWA's own calibration program, could not calibrate these 2015 files | only the lowest 0.3 MHz of each band converged | calibrated with DP3 instead (B3); cause not confirmed |
| no patch in the 3C444 sky model | DP3 fitted 300 directions and never converged | one patch for all sources (B2) |
| compressed data files | rapthor's subtraction step (B9) failed when its input used DP3's compressed storage | write the calibrated Sun data uncompressed (B4) |
| attenuation | map 19 times too faint | multiply the Sun data by 19.95 (B5) |
| false bulge below the south limb | the clean model held only 76 % of the Sun's flux | clean deeper with a 3σ mask (B10) |
| directions | rapthor put 7 of 8 directions on the Sun | one direction (A4) |
| higher frequencies (all 24 channels, 5 December) | the 3C444 fit diverged at 132–146 and 178–241 MHz | ignore baselines under 300 wavelengths there; cause not confirmed |

# Open questions

- The starting model's flux after the beam correction is 2.1 times its flux as observed (86.9 against 41.2 kJy), although the Sun is near the centre of the beam. The final images agree with the other pipelines, so this does not reach the map, but it is not understood.
- The clumps on rings around the Sun (B7) and the 8.6 kJy away from it (B6) are probably the Sun's sidelobes. Not confirmed.
- The phase offsets of the outer tiles grow from round to round (B8). Whether this converges with more rounds was not tested.
- The rapthor run at all 24 coarse channels (5 December) gives 26.0 kJy at channel 84, 13 % less than this run, from the same raw data at a different time and frequency resolution. Not explained.
- The 3C444 data carry the archive's interference flags (AOFlagger on); the Sun data do not. Whether this matters for the calibration was not tested. Our quiet-Sun pipeline now calibrates 3 December on Cen A instead.
- Direction-dependent calibration on the Sun: postponed.

# References

| | |
|---|---|
| rapthor | no paper. Documentation: [rapthor.readthedocs.io](https://rapthor.readthedocs.io/en/latest/); code: git.astron.nl/RD/rapthor. Developers: D. Rafferty, M. Loose, A. Offringa, A. G. Dijkstra, T. J. Dijkema, M. de Wever, F. Sweijen, S. Yatawatta |
| method (facet calibration) | van Weeren, R. J., et al. 2016, ApJS 223, 2 ([arXiv:1601.05422](https://arxiv.org/abs/1601.05422)) |
| WSClean | Offringa, A. R., et al. 2014, MNRAS 444, 606; multiscale cleaning: Offringa & Smirnov 2017, MNRAS 471, 301 |
| DP3 | van Diepen, Dijkema & Offringa 2018, Astrophysics Source Code Library, ascl:1804.003 |
| PyBDSF | Mohan & Rafferty 2015, Astrophysics Source Code Library, ascl:1502.007 |
| GLEAM (behind GGSM) | Hurley-Walker, N., et al. 2017, MNRAS 464, 1146 |

# Where it is in the code

| step | file |
|---|---|
| B2–B5 (our calibration before rapthor) | `scripts/calculon/rapthor-raw-prep.sbatch`, `scripts/calculon/ggsm_to_dp3.py` |
| B6 starting model, rapthor run | `scripts/calculon/rapthor-quiet.sbatch`, `scripts/calculon/rapthor_filter_skymodel.py` |
| rapthor settings | `configs/rapthor/quiet_1133149192_ch84_raw_A5.parset`, `configs/rapthor/strategy_sun_phaseonly_mask3.py` |
| B13 comparison figure | `scripts/pipelines/rapthor.py` |
| comparison with our current P-AIRCARS | `scripts/pipelines/rapthor_vs_paircars.py` |
| all 24 channels | `scripts/calculon/raw24/`, `scripts/pipelines/rapthor_spectrum.py` |
| this walkthrough's figures | `walkthrough/rwt.py`, `walkthrough/rapthor_walkthrough.py` |

# Running the notebook

The notebook runs on the Mac, in the project's conda environment; it reads and plots, and calls no pipeline program.

Once, to copy the data (about 250 MB) from calculon:

```bash
bash walkthrough/get_rapthor_data.sh
```

Then open `walkthrough/rapthor_walkthrough.ipynb` in VS Code and choose the kernel **Python 3.14.6 (solar-burst-multiview)**.
The raw-data figures (B1, B4) read 6 time steps from the middle of each scan, cut on calculon; everything else reads the run's own files.
