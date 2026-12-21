# P-AIRCARS calibration walkthrough, 4 December 2015

This document explains how the P-AIRCARS pipeline turns raw MWA data of the quiet Sun into a calibrated image.
The notebook `walkthrough/paircars_walkthrough.ipynb` runs the same steps one at a time and plots what each step changes.
Its section numbers are the same as here.
Part A gives the background, Part B the calibration step by step.

The pipeline is described in Kansabanik, Bera, Oberoi & Mondal 2023, ApJS (arXiv:2209.06666), called "the paper" below.

Online copy of this document: https://claude.ai/artifact/2shXZ8iUBdvNvzx5SaBpS2

Gallery page of this observation, with all images, movies and the AIA 193 Å comparison: https://jubilant-dollop-5y88y7y.pages.github.io/o/1133236216.html

**The main finding.**
We use two frequencies only 1.3 % apart, 97.28 and 98.56 MHz.
The quiet Sun should be equally bright at both.
With P-AIRCARS as released, 98.56 MHz came out 27 % brighter than 97.28 MHz.
The cause: P-AIRCARS removed the flags we had set on four Cen A fine channels with FM radio interference (B3.4).
The Cen A calibration of two of them, 98.80 and 98.96 MHz, was then computed from the interference, and the polarisation self-calibration made these two channels far too bright.
We fixed this with a one-line change in P-AIRCARS and confirmed it with full pipeline runs (B9).

**This walkthrough follows the fixed P-AIRCARS.**
With it, the ratio of the two frequencies stays between 0.99 and 1.02 through every step (B9).
How we found the bug is kept as a note in B3.4 and B9, with figures from the run before the fix.

---

# Part A. Background

## A1. The telescope

The Murchison Widefield Array (MWA) is a radio telescope in Western Australia that observes between 70 and 300 MHz.
In 2015 it had 128 **tiles**.
A tile is a flat grid of 4 × 4 small antennas (dipoles) on the ground.
It does not move: it is steered by delaying the signals of its dipoles so that they add up for one direction of the sky.
Each dipole has two arms, **X** (east–west) and **Y** (north–south), called the two **feeds**.

![A1](../figures/quiet2015/dec4_walkthrough/A1_array.svg)

*Figure A1. The positions of the 128 tiles.
Most stand in a core about 100 m across; the others reach out to about 1.5 km.
Red crosses: tiles the observatory marked as broken (B2).*

## A2. How an interferometer makes an image

One tile sees a patch of sky about 20° wide, far too blurred for an image.
The MWA therefore combines the signals of every pair of tiles.
For each pair, the **correlator** multiplies the two signals and averages the product over a short time.
The result is a complex number called a **visibility**.
Its amplitude is the strength of the signal the two tiles share, and its phase is the delay between them.

A pair of tiles is called a **baseline**; 128 tiles give 8128 baselines.
A baseline of length B, at wavelength λ, responds to structure about λ/B in angular size.
Short baselines therefore see large structures, such as the whole Sun, and long baselines see fine detail.
For this reason baseline lengths are often given in wavelengths: at 97 MHz, where λ = 3.1 m, a baseline of 112 m is 36 λ long.
A plot of the baselines measured in wavelengths is called the **uv plane**.

Each tile has two feeds, so each baseline gives four visibilities: **XX**, **YY**, **XY** and **YX**.
XY and YX, which combine different feeds, are called the cross-hand correlations.

The Fourier transform of all visibilities gives the **dirty image**.
It is the sky blurred by the **PSF**, the image the array makes of a single point source.
The width of the PSF sets the resolution, here about 5′.
**Cleaning** removes the blur.
It builds a model of the sky, the **clean model**, that reproduces the dirty image once blurred by the PSF.
What is left over is the **residual**.
Cleaning stops when the residual falls below a threshold, given in units of the image noise **σ**.
The **dynamic range** is the peak of the image divided by σ; the higher it is, the cleaner the image.
P-AIRCARS makes its images with the program **wsclean**.

![A2](../figures/quiet2015/dec4_walkthrough/A2_baselines.svg)

*Figure A2a. The baselines of one 0.5 s time step.
Left: the uv plane.
Middle: how many baselines there are of each length.
Right: the raw amplitude of the Sun against baseline length.
Baselines shorter than about 30 λ see the whole Sun and have a high amplitude; by about 100 λ the Sun is resolved.*

![A2b](../figures/quiet2015/dec4_walkthrough/A2b_clean.svg)

*Figure A2b. Cleaning, on the final image at 98.56 MHz: the image, the clean model and the residual.
The dashed circle is the optical Sun.
The radio Sun is larger, because at 98 MHz we see the corona high above the surface.*

## A3. Coarse and fine channels

The MWA records 30.72 MHz of bandwidth, cut into 24 **coarse channels** of 1.28 MHz.
Coarse channel n lies at n × 1.28 MHz, so channel 76 is at 97.28 MHz and channel 77 at 98.56 MHz.
In the 2015 solar observations the 24 channels were placed in 12 pairs of neighbours between 79 and 241 MHz.
This is why the data come in pairs; this walkthrough uses the pair 76–77.

Each coarse channel is divided into **fine channels**, here 8 of 160 kHz each.
Fine channels let the pipeline remove only the narrow piece of a channel hit by interference, and correct the instrument's response across the coarse channel.
The outermost fine channel on each side is weak, because the filter that cuts out the coarse channel loses sensitivity at its edges.
P-AIRCARS drops these two and keeps the 6 inner fine channels.

![A3](../figures/quiet2015/dec4_walkthrough/A3_channels.svg)

*Figure A3. Top: the 24 coarse channels of 2015, in 12 pairs; our pair is red.
Bottom: the raw spectrum of the Sun in channels 76 and 77, one bar per fine channel; grey bars are the dropped edge channels.
Contrary to what the filter suggests, the edge and centre channels are about 35 % higher, not lower.
We have not checked why.*

## A4. Units

**Flux density** is measured in jansky: 1 Jy = 10⁻²⁶ W m⁻² Hz⁻¹.
Near 100 MHz the quiet Sun gives about 25 000 Jy, written 25 kJy.
Image pixels are in **Jy per beam**, the flux density within the area of one PSF.

**Brightness temperature** (T_B) is the temperature a black body would need to be as bright.
The quiet Sun at these frequencies has about 1 MK (one million kelvin), the temperature of the corona.
The **quiet Sun** means the Sun without radio bursts.

![A4](../figures/quiet2015/dec4_walkthrough/A4_units.svg)

*Figure A4. The final image at 97.28 MHz in Jy/beam (left) and in T_B (middle), and a cut through the peak (right).
The peak is 758 Jy/beam, or 1.06 MK.
The total flux within two solar radii is 28.1 kJy.*

## A5. Polarisation

The **Stokes parameters** describe the polarisation of the radio waves.
**I** is the total intensity, **Q** and **U** the linear polarisation, **V** the circular polarisation.
They are computed from the four correlations:
I = ½ (XX + YY), Q = ½ (XX − YY), U = ½ (XY + YX), V = ½ i (YX − XY).

The quiet Sun is almost unpolarised, so its Q, U and V are close to zero.
The circular polarisation V of solar radio emission tells us about the magnetic field in the corona; measuring it is what P-AIRCARS was built for.
**Leakage** is an instrumental error: small differences between the X and Y feeds make part of I appear as false Q, U or V.

![A5](../figures/quiet2015/dec4_walkthrough/A5_stokes.svg)

*Figure A5. The four Stokes images of the final image at 98.56 MHz.
Q, U and V are shown on a scale of ±5 % of the peak of I.
They hold a few per cent of I.*

## A6. Data files

An **observation** is one continuous recording, named by its **obsid**, its start time in GPS seconds.
Its **metafits** file describes how it was set up: pointing, frequencies, receiver settings and broken tiles.

The visibilities are stored in a **measurement set (MS)**, a table with one row per baseline and time step.
It has three columns of visibilities:
**DATA**, the data as recorded;
**MODEL_DATA**, the visibilities predicted from a sky model;
**CORRECTED_DATA**, the data after calibration.
Each visibility has a **flag**.
To flag a visibility means to mark it as bad so that later steps ignore it; nothing is deleted.
Each visibility also has a **weight**, which says how much it counts.

P-AIRCARS uses many tasks of **CASA**, a standard radio-astronomy package, for example to copy, calibrate and flag data.

![A6](../figures/quiet2015/dec4_walkthrough/A6_timeline.svg)

*Figure A6. The two observations of 4 December 2015.
The Sun was observed from 03:49:59 to 03:54:55 UT, the calibrator Cen A one minute later, from 03:55:59 to 03:57:51 UT.
Top: the parts P-AIRCARS uses.
Bottom: the raw signal; the two levels cannot be compared, because the Sun's signal was weakened 20 times more (A8).*

## A7. Calibration

On its way, the signal of each tile is changed in strength and in phase: by the ionosphere, the amplifiers, the cables and the filters.
The change is different for each tile, feed and frequency, and it drifts with time.
For one tile and feed it is described by a complex number, the **gain**.
**Calibration** finds the gains and divides them out.
A set of gains for all tiles is a **calibration table**.
To **solve** for the gains means to find the gains that make the data match a model of the sky.
The part of the gains that varies with frequency is called the **bandpass**.

To put the data in janskys, one observes a **calibrator**, a source of known brightness.
Here it is **Centaurus A (Cen A)**, a bright radio galaxy.
Its model comes from the **GLEAM-X** catalogue of radio sources; the program **hyperdrive** computes the visibilities the catalogue predicts.

**Self-calibration** uses the target itself as the model.
It runs in rounds: make an image, take its clean model as the sky model, solve the gains against it, apply them, and image again.
This works because there are 8128 baselines but only 128 tiles.
A wrong gain spoils all 127 baselines of its tile in the same way, a pattern no real sky can produce.
The solve therefore puts this pattern into the gains and leaves the sky in the image.
Each new image is cleaner, so its model is better, and so is the next solve.
Self-calibration cannot set the absolute flux or the absolute position; these must come from elsewhere.
A **phase-only** round solves only the phases of the gains; an **amplitude-and-phase** round solves both.

For polarisation, one number per feed is not enough.
A tile is fully described by a 2 × 2 complex matrix, its **Jones matrix**.
The off-diagonal elements mix X and Y, so they describe the leakage.
P-AIRCARS solves these matrices with **QuartiCal**, a calibration program written for the South African telescope MeerKAT.

The **primary beam** is the sensitivity of one tile across the sky.
P-AIRCARS computes it from the standard model of the MWA tile, the **FEE model**, and divides the image by it.

![A7b](../figures/quiet2015/dec4_walkthrough/A7b_selfcal_rounds.svg)

*Figure A7b. Self-calibration of the Sun at 97.28 MHz, round by round (B5): image, clean model and residual.
The clean model of one round is the sky model of the next.
The dark band in the residual of round 0 is gone by round 5.
Right: the dynamic range rises from about 150 to about 230 by round 6, then stays.*

![A7c](../figures/quiet2015/dec4_walkthrough/A7c_quartical_jones.svg)

*Figure A7c. A QuartiCal table: the four elements of the Jones matrix for each tile and fine channel (B7).
The diagonal elements, the gains of X and Y, are about 0.95.
The off-diagonal elements, the leakage, are typically 2–3 %, and 15 % for some tiles (note the 10 times smaller colour scale).*

![A7](../figures/quiet2015/dec4_walkthrough/A7_gains.svg)

*Figure A7. Left and middle: the Cen A bandpass, one row per tile and one column per fine channel.
The tiles differ from each other; that difference is what calibration removes.
In channel 77 the channels with FM interference are flagged and have no values.
Right: the self-calibration gains of each tile over the five snapshots (B4.1); most change by less than 10 % in 4 minutes.*

## A8. Interference and attenuation

**Interference (RFI)** is man-made radio signals in the data, for example from FM radio between 87.5 and 108 MHz.
Data hit by it are flagged.

The receivers weaken the signal by a set amount before digitising it, the **attenuation**, given in decibels (dB).
10 dB is a factor 10 in power, 13 dB a factor 20.
The Sun is so bright that it is observed with more attenuation than a calibrator: here 14 dB for the Sun and 1 dB for Cen A.
The calibration from Cen A must therefore be corrected by a factor of 20 before it is applied to the Sun (B3.6).

![A8](../figures/quiet2015/dec4_walkthrough/A8_rfi_attenuation.svg)

*Figure A8. (a) The raw spectra of the Sun and of Cen A, each divided by the level of its clean channels.
Four fine channels of Cen A carry interference, the worst (98.16 MHz) 13 times the clean level.
The Sun, observed just before, shows none.
(b) The attenuation from the metafits files.
(c) P-AIRCARS multiplies every Cen A gain by 0.224, so every visibility of the Sun by 0.224², which is 1/20.*

## A9. The data of this walkthrough

|  | Sun | Calibrator |
| --- | --- | --- |
| Source | quiet Sun | Cen A |
| Obsid | 1133236216 | 1133236576 |
| Time (UT, 4 Dec 2015) | 03:49:59–03:54:55 | 03:55:59–03:57:51 |
| Attenuation | 14 dB | 1 dB |
| Time step | 0.5 s | 4 s |
| Fine channel | 160 kHz | 160 kHz |

**The check.**
The ratio of the Sun's total flux at 98.56 MHz to that at 97.28 MHz should stay close to 1.
In the run followed here it is
1.02 with the Cen A calibration alone,
1.01 after the intensity self-calibration,
and 0.99 in the final image, after the polarisation self-calibration.
The peak brightness temperature of the final images is 1.01 and 0.97 MK, as expected for the quiet Sun.
With P-AIRCARS as released the final ratio was 1.27 (B3.4, B9).

**Interference.**
In the Cen A observation four fine channels carry FM interference: 98.0, 98.16, 98.8 and 98.96 MHz.
We flagged them before running the pipeline.
P-AIRCARS as released removed these flags again (B3.4); the fixed version keeps them.

![Raw dynamic spectra of the Sun and Cen A, coarse channels 76-77](../figures/quiet2015/dec4_walkthrough/dec4_dynspec_76-77.svg)

*The raw data as dynamic spectra: brightness against time (horizontal) and frequency (vertical), before calibration.
Left: the Sun. Right: Cen A, with the bright bands of interference.
The faint stripes in the Sun repeat in both coarse channels, so they come from the instrument, not from the Sun.*

**The run we compare with.**
We ran the full pipeline on these data on calculon, the FHNW cluster, with the fixed P-AIRCARS, and kept every intermediate file (17 December 2026).
The notebook checks each of its steps against these files (folder `1133236216_ch76-77_cenaflag`).
The same run with P-AIRCARS as released is in folder `1133236216_ch76-77_keep` (11 December 2026); the figures marked "as released" come from it.

---

# Part B. The calibration, step by step

Each section names the section of the paper it follows and says where the code does something else.
The places in the code are listed at the end.
"Not confirmed" marks what the code suggests but nobody has tested.

## B1. What has to be calibrated (paper §3)

The paper writes what the instrument does to the visibility V of tiles i and j as

V′ᵢⱼ = Jᵢ Vᵢⱼ Jⱼ† + noise,

where V′ is what was measured and J is the Jones matrix of each tile (A7).
(† means: transpose and take the complex conjugate.)
The paper splits J into five factors:

| Factor | What it is | Where it is found |
| --- | --- | --- |
| G | gain drift with time | Cen A (B3), then intensity self-calibration (B5) |
| B | bandpass, the variation with frequency | Cen A (B3), then bandpass self-calibration (B6) |
| Kcross | phase difference between the X and Y paths, the same for all tiles | Cen A (B3.5) |
| E | primary beam | FEE model (B8.5) |
| D | errors of the beam model, including leakage | polarisation self-calibration (B7) |

The order in this run is: Cen A sets the flux scale, the bandpass and Kcross (B3).
Then the Sun is used to improve G and B (B5, B6) and to find D (B7).

![B1](../figures/quiet2015/dec4_walkthrough/B1_measurement_eq.svg)

*Figure B1. (a) The measurement equation as a diagram.
(b) Cen A at 97.19 MHz, amplitude against baseline length: raw data (grey), model (green) and calibrated data (blue).
Below 112 m (grey band) the model is not valid and these baselines are not used.
(c) On the longer baselines the raw data are 0.48 times the model and the calibrated data 1.03 times.*

## B2. Bad data and flags (paper §4.1.1, §5)

The paper finds bad data with its own measure and its own program.
The code we ran uses CASA's automatic flaggers instead; they are described where they are used (B3.2, B3.4, B5.3, B8.3).

### B2.1 The setup files

From the metafits files P-AIRCARS reads two things before it starts: the attenuation (A8) and the broken tiles.
The Sun's file marks 10 tiles as broken.
The Cen A file marks the same 10 and also Tile153.

![B2.1](../figures/quiet2015/dec4_walkthrough/B2_1_metafits.svg)

*Figure B2.1. What the metafits files contain.
(a, b) The tile positions; red: broken in both files, orange: broken only for Cen A.
(c, d) The delays that steer each tile: small for the Sun, which was almost overhead, large for Cen A.
(e) The header values, among them the attenuation (14 and 1 dB).*

### B2.2 The data files

![B2.2](../figures/quiet2015/dec4_walkthrough/B2_2_ms.svg)

*Figure B2.2. What is in the two measurement sets.
(a) One row: 16 fine channels and 4 correlations; XX and YY are much stronger than XY and YX.
(b) The Sun file has 582 time steps of 0.5 s, the Cen A file 27 steps of 4 s.
(c) Each time step has 8256 rows: 8128 baselines and 128 rows of a tile with itself.
(d) The Sun data arrive 15 % flagged: the broken tiles and the first and last time steps.
In the Cen A data only the four interference channels are flagged.*

### B2.3 Which baselines see the whole Sun

The raw amplitude of the Sun stays flat up to baselines of about 100 m, halves at about 180 m and reaches the noise beyond about 300 m (Figure B2.3c).
So baselines up to 100 m see the whole Sun and measure its total flux, which is why the notebook uses them to follow the flux.
Baselines of 100–300 m see the size and shape of the disc.
Longer ones see only small structures, such as the limb or active regions.
To see detail of size s, one needs a baseline of about λ/s: 1 km for 10′, 2.6 km for 4′.

This is also why arrays such as SKA-Low have a dense core of stations.
Many targets are large: the 21-cm signal from the early universe, the diffuse emission of our Galaxy, the Sun.
Only short baselines see such emission; without them it is missing from the image, not just blurred.

![B2.3](../figures/quiet2015/dec4_walkthrough/B2_3_raw_spectra.svg)

*Figure B2.3. The raw data, before calibration.
(a, b) The spectra of the Sun and of Cen A on the 10–100 m baselines.
The Sun's spectrum rises by 19 % across the two channels, probably because of the uncalibrated instrument.
(c) The Sun's raw amplitude against baseline length.
A uniform disc 45′ across fits this fall-off, but with uncalibrated data this is not a measurement of the Sun's size.*

### B2.4 The main program, averaging and the ends of the observation

**The main program.**
P-AIRCARS's main program is the function `master_control` in `master_flow.py`.
It reads the data and settings and then runs each step in turn: flagging, calibration, self-calibration and imaging.
It is written with **Prefect**, a general Python library that runs a series of steps, logs them and runs them in parallel.
The notebook calls the same functions directly, without Prefect.

**Averaging and smearing.**
Averaging the data over time or frequency makes them smaller, but it blurs sources away from the image centre.
This blurring is called **smearing**.

A baseline sees the sky through a pattern of parallel stripes, λ/B apart.
At the image centre, the phase centre, all stripe patterns line up.
A fine channel contains a small range of wavelengths, and so a small range of stripe spacings.
Think of rulers with slightly different tick spacings laid down from the same zero: they agree near zero and disagree far from it.
Averaging over the channel therefore weakens sources far from the centre and stretches them towards the centre.
This is **bandwidth smearing**.

As the Earth turns, the stripe pattern of each baseline rotates.
Averaging over time adds rotated patterns, which also agree only near the centre.
Sources far from the centre are stretched along a circle around it.
This is **time smearing**.

P-AIRCARS computes the longest averaging for which a source at twice the solar diameter from the centre loses less than 10 % of its peak.
For these data that is 98 s and 3 MHz.
It then caps these values at 2 s and 160 kHz.
So the data are not averaged in frequency, since they already have 160 kHz channels, and they are averaged to 2 s only for the final image (B8).

**Why average at all.**
Only to save storage and computing time.
These two coarse channels take 4.2 GB for 5 minutes; all 24 would take about 50 GB.
Each final image covers 10 s anyway, so averaging to 2 s first gives the same image from four times fewer data.
To follow bursts shorter than a second, one would image at the full 0.5 s.

![B2.4a](../figures/quiet2015/dec4_walkthrough/B2_4_smearing.svg)

*Figure B2.4a. Smearing for these data.
(a, b) The longest baseline (2.9 km, red) in the uv plane: during the 5 minutes, Earth rotation moves it by 9 wavelengths, 1 % of its length; one 2 s step moves it by only 0.06 wavelengths.
(c, d) How much of its peak a source keeps, against averaging time and channel width.
The 10 % line crosses the curves at P-AIRCARS's limits of 98 s and 3 MHz; the data use much less.*

![B2.4c](../figures/quiet2015/dec4_walkthrough/B2_4_smearing_sim.svg)

*Figure B2.4c. A simulated point source 41′ from the centre, imaged with the baselines of this observation.
Top: averaging over wider channels stretches it towards the centre.
Bottom: averaging over longer times stretches it along a circle.
At the settings used here (0.16 MHz, 2 s) it is not smeared at all.*

**The ends of the observation ("quack").**
The first and last data of an observation can be bad.
The metafits says the first 0.5 s are bad, and the archive has flagged the first time step and the last two.
P-AIRCARS flags 4 s at each end, and leaves out one more time step when it selects data.
CASA calls this flagging of the ends "quack".

![B2.4b](../figures/quiet2015/dec4_walkthrough/B2_4_quack.svg)

*Figure B2.4b. The raw amplitude at the start and at the end of the Sun observation.
Red: steps the archive flagged; they are clearly off.
Orange: the 4 s P-AIRCARS flags; light orange: the extra step it leaves out.*

### B2.5 All flags are removed at the start

Before calibrating, P-AIRCARS removes all flags from the Sun data and sets all weights to 1.
This also removes the flags of the 10 broken tiles.
They therefore take part in the whole self-calibration and are flagged again only for the final image, and then only partly (B8.3).
The Cen A file carries a marker file (`.reset`) that tells P-AIRCARS not to do this, so its flags are kept.

Does it matter?
In a first notebook run without this reset, the Sun's total flux was the same within 1 %.
But the PSF was 9 % wider and the peak 16 % higher, because fewer tiles give fewer long baselines.

![B2.5](../figures/quiet2015/dec4_walkthrough/B2_5_reset.svg)

*Figure B2.5. The flags of the Sun data before and after the reset, per tile (left) and per time step (right).
Before, the broken tiles and the first and last steps are flagged; after, nothing is.*

## B3. The flux scale from Cen A (paper §4.1.5)

Cen A was observed one minute after the Sun.
P-AIRCARS compares its data with the model and finds two tables for each coarse channel:
the **bandpass**, one complex gain per tile, fine channel and feed;
and the **cross-hand phase**, one phase per fine channel that lines up X with Y.
Applied to the Sun, they put the Sun's data in janskys.

The paper asks for a calibrator observed with the same attenuation as the Sun.
Here the attenuation differs (14 against 1 dB); P-AIRCARS corrects for this in B3.6.

![B3](../figures/quiet2015/dec4_walkthrough/B3_0_overview.svg)

*Figure B3. The steps of B3 as a diagram, with the share of flagged data after each step.*

### B3.1 Select the Cen A data used for calibration

P-AIRCARS copies part of the Cen A data into a new, smaller file for each coarse channel.
It keeps the 6 inner fine channels (A3).
It leaves out 9 time steps at each end.
This number is meant for the Sun's 0.5 s steps (4 s plus one step), but Cen A has 4 s steps, so 36 s are cut at each end.
Of the 108 s of data, only 32 s remain.
This is probably not intended; we have not asked the developers.
The 32 s are averaged into 3 steps of 12 s.

![B3.1](../figures/quiet2015/dec4_walkthrough/B3_1_split.svg)

*Figure B3.1. (a) The whole Cen A observation, fine channel against time; the colour is the raw amplitude.
Hatched: the interference channels.
The coloured boxes are the data kept for channel 76 (blue) and 77 (red); the pale areas at both ends are cut.
(b, c) The two new files: 6 fine channels and 3 time steps of 12 s.*

### B3.2 Mark bad Cen A data (flagging)

P-AIRCARS flags Cen A data in five passes:
the broken tiles from the metafits;
visibilities that are exactly zero, where nothing was recorded;
points far from a smooth curve along time or frequency, such as short bursts of interference;
the rest of any time step or channel that is already more than 80 % flagged;
and baselines outside 36–973 λ (112–3000 m), where the Cen A model is not valid.
The model is not valid on short baselines because they also see large, smooth emission, from our Galaxy and from Cen A's own outer lobes (B3.7), which the model lacks.

Checking against the data, we found three things:
- **Broken tiles are only partly flagged.**
  The file stores each baseline as a pair of tiles, always with the tile that comes earlier in the list first (in the file these two are called ANTENNA1 and ANTENNA2).
  P-AIRCARS flags a broken tile only on the baselines where it is the first tile of the pair.
  Tile034 comes early in the list, so it is the first tile on most of its baselines and ends up 86 % flagged.
  Tile166 comes near the end, so it is mostly the second tile and ends up only 11 % flagged.
  A broken tile should be 100 % flagged.
- Tile015 is not listed as broken, but its data are zero, so it is flagged.
- The flags of the baseline range are removed again at the next step. This does no harm, because the solver only uses 36–973 λ anyway.

![B3.2](../figures/quiet2015/dec4_walkthrough/B3_2_flag_cal.svg)

*Figure B3.2. What is flagged in channel 76.
(a) The share of each tile's data that is flagged, tiles in the order of the file.
The broken tiles (red) should be at 100 %, but the later a tile comes in the list, the less of it is flagged.
Tile015 (orange) is fully flagged because its data are zero.
(b) Every baseline as one grey point: first tile of the pair on the vertical axis, second tile on the horizontal.
A broken tile is flagged along its row (red), where it is the first tile, but not along its column (dotted), where it is the second.
(c) Baseline lengths: 16 % are shorter than 36 λ.
(d) Where the 6.5 % of flagged data come from: mostly broken tiles and Tile015.
In channel 77, 53 % is flagged, mostly the interference channels.*

### B3.3 The sky model of Cen A

hyperdrive takes the 1000 brightest sources of the GLEAM-X catalogue near Cen A and computes the visibilities they would give, as seen through the tile beam.
The result goes into MODEL_DATA.
It may be computed for the start of the whole observation rather than for the 32 s that are used (not confirmed).

![B3.3](../figures/quiet2015/dec4_walkthrough/B3_3_model.svg)

*Figure B3.3. (a, b) Raw data (grey) and model (colour) against baseline length.
Beyond 36 λ the data follow the model at about half its value, because they are not yet calibrated.
On shorter baselines the data are above the model.
(c) The model in the four correlations; XY and YX are not zero because of the tile beam.*

### B3.4 Compute the bandpass, first round

The bandpass is solved by comparing the data with the model on the baselines of 36–973 λ, using all 32 s at once.
This first round serves only to find bad data.
P-AIRCARS subtracts the model from the calibrated data and flags outliers in what is left.
The flags set before, on the broken tiles and on our four interference channels, are kept.

The three interference channels inside the kept part of channel 77 (98.16, 98.80 and 98.96 MHz) have no solution, because they are fully flagged.
The outlier search adds flags in every channel: the flagged share rises from 6.5 to 21.8 % in channel 76 and from 53 to 61 % in channel 77.

![B3.4](../figures/quiet2015/dec4_walkthrough/B3_4_bandpass1.svg)

*Figure B3.4. (a) The first-round bandpass, one line per tile; the flagged channels have no solution.
(b) The flagged share after each stage: it rises after this round, because the outlier search adds flags to the ones already set.
(c) Flags per fine channel at the start and at the end: the interference channels stay 100 % flagged.
(d) What is left after subtracting the model: about 0.3 of the model in every good channel.*

**The bug we found here.**
P-AIRCARS as released removes all existing flags before this outlier search.
Then our hand-set flags on the interference channels are lost: 98.80 MHz goes from 100 % flagged to 4 %, and its interference stays in the data.
The second bandpass round (B3.5) then solves 98.80 and 98.96 MHz from interference, for 127 and 13 tiles.
This error follows the Sun through the whole pipeline and makes 98.56 MHz 27 % too bright in the final image (B9).
The call also loses the flags of the broken tiles.

The code history on calculon shows where it comes from.
Until 29 July 2026 the flagging function never removed flags.
A change by the P-AIRCARS developer that day ("Flagging stuck is solved") made it remove all flags first, unless the caller says otherwise.
The main flagging calls were changed to say so; this older call, written in February, was not.
So it looks like an oversight in P-AIRCARS, not a choice.

The fix is one line: this call now also says to keep the existing flags (`restore_flag=False`), as the main flagging calls already do.
On calculon this is the default P-AIRCARS since 17 December 2026.
A report for the P-AIRCARS developers is drafted ([paircars-upstream.md](paircars-upstream.md)) and not yet sent.

![B3.4, as released](../figures/quiet2015/dec4_walkthrough/B3_4_bandpass1_original.svg)

*Figure B3.4b. The same step with P-AIRCARS as released.
(b) The flagged share drops, because all flags are removed first.
(c) 98.80 MHz goes from 100 % to 4 % flagged.
(d) The residual is more than 1 × the model at 98.80 and 98.96 MHz: the interference.*

### B3.5 Compute the bandpass again, and the phase between the X and Y feeds

The bandpass is solved again in the same way, from the original data; the first table is discarded.

Then P-AIRCARS measures the **cross-hand phase**, a small phase shift between the X and Y signal paths, the same for all tiles.
It matters for polarisation: U and V both come from XY and YX, and an uncorrected phase turns part of U into V.
False circular polarisation would then appear.
It does not affect XX and YY, so it does not change Stokes I or the flux ratio.

![B3.5](../figures/quiet2015/dec4_walkthrough/B3_5_bandpass2_kcross.svg)

*Figure B3.5. (a, b) The second-round bandpass: flat in the good channels; the three flagged channels of channel 77 have none.
(c) The cross-hand phase: −2° to −4° in every good channel.
(d) After this correction the phase of XY and YX is zero.
(e) Calibrated Stokes I divided by the model: 1.02 in every good channel.*

With P-AIRCARS as released, 98.80 and 98.96 MHz had a bandpass and a cross-hand phase (−21° and +119°) solved from interference (B3.4).

### B3.6 Join the two coarse channels and correct for the attenuation

The bandpass tables of the two coarse channels are joined into one of 12 fine channels.
Missing values are filled in from a straight line through their neighbours in frequency.
The three flagged channels of channel 77 are filled in for all tiles.
98.80 and 98.96 MHz have no solved neighbour above, so their values are extended from the two channels below, 98.48 and 98.64 MHz.
After the Cen A calibration the Sun at 98.96 MHz is within 2 % of its neighbours (B4.2).

Then all gains are multiplied by 0.224.
This corrects for the 13 dB more attenuation on the Sun.
Each visibility is divided by two gains, so the Sun's data go up by 1/0.224² = 20.

![B3.6](../figures/quiet2015/dec4_walkthrough/B3_6_join_att.svg)

*Figure B3.6. (a) The gains of a few tiles across the 12 channels; open circles are filled in.
(b) How many tiles are filled in per channel: all 128 in the three flagged channels.
(c, d) Every gain is multiplied by exactly 0.224.
(e) This raises the Sun's data by a factor of 20.*

### B3.7 Check: an image of Cen A (not part of the pipeline)

P-AIRCARS never images the calibrator.
We imaged the calibrated Cen A data with wsclean to check the calibration.
On the baselines of 36–973 λ the image matches the model: the flux within 5° is 8 % above it at 97.28 MHz and 3 % above at 98.56 MHz.
With all baselines, Cen A's large outer lobes appear, about 8° long, and the flux rises to about 3000 Jy.
The model lacks these lobes, which is why the calibration uses only 112–3000 m.
This image was made with the Cen A tables of P-AIRCARS as released; with the fix, 98.80 and 98.96 MHz would be flagged in it (not redone).

![B3.7](../figures/quiet2015/dec4_walkthrough/B3_7_cena_image.svg)

*Figure B3.7. Cen A at 97.28 MHz (top) and 98.56 MHz (bottom).
From left: the whole 27° field from all baselines; a zoom from all baselines; the zoom from 36–973 λ only; the model on the same baselines; the residual.*

## B4. Choose the Sun data used for self-calibration (paper §4.1.2, §4.1.3)

The paper looks for the best time and frequency to start the self-calibration.
The code does not; it uses five fixed **snapshots**, single 0.5 s time steps one minute apart.
The Sun is quiet throughout, so any snapshot is suitable.

### B4.1 Take five snapshots, one per minute

After the ends are cut off (B2.4), P-AIRCARS takes one 0.5 s step every 60 s.
Since the gains are solved once per 60 s (B5), each solution uses exactly one snapshot.

Then the **phase centre**, the direction that becomes the centre of the image, is moved to the Sun.
In the raw data it lies 34′ from the Sun; why is not confirmed.

![B4.1](../figures/quiet2015/dec4_walkthrough/B4_1_snapshots.svg)

*Figure B4.1. Left: the Sun's raw signal through the observation, with the cut ends (red) and the five snapshots (circles).
Right: the phase centre of the raw data, the new one at the Sun, and the pointing of the tiles.*

### B4.2 Apply the Cen A tables to the Sun

The Cen A bandpass with the attenuation correction and the cross-hand phase are applied to the Sun.
The Sun's data are now in janskys, about 24 kJy on short baselines.
This is the only absolute flux reference in the run.

![B4.2](../figures/quiet2015/dec4_walkthrough/B4_2_apply_cenA.svg)

*Figure B4.2. The five snapshots before (left) and after (middle) the Cen A tables, on short baselines.
The data rise from about 550 raw units to about 24 kJy.
All six channels of each coarse channel agree within 2 %.
Right: after calibration the baselines of equal length agree better with each other.*

## B5. Correct the gains on the Sun itself (intensity self-calibration; paper §3, §4.1.4, §6.1)

Self-calibration (A7) now improves the gains with the Sun as the model, in 10 rounds per coarse channel.
"Intensity" means that it uses only Stokes I, with one gain per feed.
After this step the flux ratio of the two frequencies is 1.01.

### B5.1 Imaging settings

Each round makes an image of 224 × 224 pixels of about 88″, a third of the PSF.
Cleaning uses blobs of several sizes, which suits an extended source like the Sun.
Baselines shorter than 10 λ are left out, because they see the glow of our Galaxy; the paper uses 3 λ.

![B5.1](../figures/quiet2015/dec4_walkthrough/B5_1_imaging.svg)

*Figure B5.1. Left: the baselines used (white) and the ones left out below 10 λ (red).
Middle: the whole image, 5.5° across.
Right: a zoom with the PSF and the blob sizes used for cleaning.*

### B5.2 Starting model and position of the Sun (paper §4.1.4)

Self-calibration cannot tell where the Sun should be, because the gains can shift the whole image.
The paper fixes the position at the end, by moving the radio disc onto the optical Sun.
The code fixes it at the start instead.
It begins with a model: a round blob at the optical position of the Sun, 41′ wide and 28 kJy.
A first, phase-only solve on short baselines shifts the data to match this blob.

Cleaning is then allowed only inside a **mask**, a circle of 50′ around the brightest point, so that noise far from the Sun does not enter the model.

![B5.2](../figures/quiet2015/dec4_walkthrough/B5_2_start_model.svg)

*Figure B5.2. Left: the starting model compared with the data.
Middle and right: the first image with the mask (green).
The white diamond is where the paper's method would put the centre, 2′ from the optical Sun.*

### B5.3 What happens in one round

1. wsclean makes an image from the corrected data and cleans it inside the mask; the clean model goes into MODEL_DATA.
2. CASA solves the gains against this model, once per snapshot. It always starts from the original data, so each round's table stands on its own.
3. Outlying gains are flagged. Then the gains of each feed are divided by their median amplitude. This keeps the flux scale from Cen A: self-calibration may change the shape of the image but not its total flux.
4. From round 4 on, the bandpass is solved as well (B6).
5. The tables are applied to the data.
6. From round 4 on, outliers are searched in the data minus the model, among baselines of similar length, and flagged. From round 5 on, these flags are used only for imaging and removed before the next solve.

In our first notebook version these flags were removed before the imaging instead of after.
Channel 77 then came out 10 % too bright.

![B5.3](../figures/quiet2015/dec4_walkthrough/B5_3_one_round.svg)

*Figure B5.3. Left: the steps of one round.
Middle top: although each round solves from scratch, the phases settle within a few rounds.
Middle bottom: after the division, the median gain is 1.
Right: the data minus the model; red points were flagged as outliers.*

### B5.4 The order of the rounds (paper §6.1)

The pipeline decides from the dynamic range when to switch to amplitude-and-phase rounds and when to clean deeper.
The notebook replays the order the pipeline logged:

| Rounds | Solve | Clean down to | Outlier flagging |
| --- | --- | --- | --- |
| 0–3 | phase only | 5σ | no |
| 4–6 | amplitude and phase | 4σ | yes |
| 7–9 | amplitude and phase | 3σ | yes |

The paper cleans less deep, from about 10σ down to about 7σ.
The tables of round 9 are used for the final image (B8).

![B5.4](../figures/quiet2015/dec4_walkthrough/B5_4_schedule.svg)

*Figure B5.4. Top: the order of the rounds.
Middle: the dynamic range after each round, rising from about 150 to about 225 at 97.28 MHz.
Bottom: the flux of each round; it stays at 25.4 kJy (97.28 MHz) and 25.7–26.0 kJy (98.56 MHz).*

## B6. Correct the bandpass on the Sun itself (paper §3)

The paper assumes the Sun's flux is the same across one coarse channel, and uses this to refine the bandpass.
In the code this happens inside the amplitude-and-phase rounds of B5.
The bandpass is solved over all snapshots and divided by its median, like the gains.

This keeps the median gain at 1, but not exactly the flux.
On short baselines the flux drops by 2.2 % at 97.28 MHz and by 3.1 % at 98.56 MHz.

![B6](../figures/quiet2015/dec4_walkthrough/B6_bandpass_selfcal.svg)

*Figure B6. Left and middle: the bandpass solved on the Sun, one line per tile.
It is flat to 1 % at both frequencies.
The last fine channel of each coarse channel has the fewest solutions (91 and 92 tiles, against about 110 in the others).
Right: the Sun's spectrum before and after this step.*

## B7. Polarisation self-calibration (paper §3)

This step aims to make Q, U and V correct by finding D, the leakage and other beam errors (B1).
It uses two properties of the quiet Sun: it has almost no linear polarisation, and little circular polarisation.

This step raises the flux at both frequencies by about 10 % in its first round, equally, so the ratio stays at 1.01 (B7.2, B9).
With P-AIRCARS as released, this was the step where 98.56 MHz jumped: the ratio went from 0.99 to 1.26, because of the bad Cen A calibration of two channels (B3.4).

### B7.1 One round of polarisation self-calibration

1. wsclean images I, Q, U and V.
2. The images are divided by the primary beam.
3. On the solar disc, P-AIRCARS measures the median of Q/I, U/I and V/I. Since the quiet Sun should be unpolarised, these are taken to be leakage.
4. The leakage is subtracted from Q, U and V, so the model is almost pure Stokes I.
5. The model is turned back into visibilities.
6. QuartiCal solves a full Jones matrix per tile and fine channel. A full matrix also contains the gain of each feed, so in effect this is a complete new gain solution, not just a small leakage correction.
7. Bad solutions are replaced by "no correction".
8. The table is rescaled (B7.2).
9. The table is applied.

Rounds 1–2 solve one matrix per tile; rounds 3–7 one matrix shared by all tiles.

![B7.1](../figures/quiet2015/dec4_walkthrough/B7_1_round_flow.svg)

*Figure B7.1a. The steps of one round as a diagram.*

![B7.1](../figures/quiet2015/dec4_walkthrough/B7_1_round0_leakage.svg)

*Figure B7.1b. Round 0. Left: I, Q, U and V; the contour marks the disc pixels used to measure the leakage.
Right: Q/I, U/I and V/I of these pixels; the leakage is about 1–2.5 %.
Measured before and after dividing by the beam, the values differ by up to 4 %, which is why the beam is divided out first.*

### B7.2 Why the rescaling makes the image brighter

Self-calibration cannot tell a brighter Sun from larger gains, so the overall scale of the gains must be fixed.
The intensity self-calibration does this by dividing the gains by their median (B5.3), which keeps the flux.
The polarisation step does it differently.
It finds the one matrix A that brings all tile matrices gᵢ, multiplied by A, as close as possible to "no correction" (the identity 𝟙):

```latex
A = \arg\min_A \sum_i \left\| g_i A - \mathbb{1} \right\|^2
```

This makes the gains right on average, but not their typical size.
For single numbers instead of matrices it gives A = mean(g*) / mean(|g|²).
When the gains scatter, mean(|g|²) is larger than |mean(g)|², and the rescaled gains come out below 1.
Dividing the data by gains below 1 makes the Sun brighter.

The gains scatter about equally at both frequencies, so both rise by the same amount:

|  | 97.28 MHz | 98.56 MHz |
| --- | --- | --- |
| mean gain after rescaling | 0.931 | 0.935 |
| change in flux | ×1.10 (XX), ×1.09 (YY) | ×1.10 (XX), ×1.09 (YY) |

Later rounds keep the higher flux, because each builds its model from the already brighter image.

**As released.**
With P-AIRCARS as released, the gains scattered much more at 98.56 MHz, mostly at 98.80 and 98.96 MHz, whose Cen A calibration had been computed from interference (B3.4).
Before this step the Sun was too faint there (22.4 and 14.9 kJy, against 24.4 kJy in the other channels); after it, far too bright (35.6 and 58.3 kJy).
So 98.56 MHz rose by ×1.22 (XX) instead of ×1.09.
Why the solve overshoots in these two channels instead of bringing them back to the level of the others is not confirmed.

![B7.2](../figures/quiet2015/dec4_walkthrough/B7_2_normalisation.svg)

*Figure B7.2. The round-0 polarisation gains.
(a) In the complex plane: they scatter about equally at both frequencies.
(b) Their amplitudes after rescaling: the median is below 1.
(c) The resulting change in flux for each baseline.*

![B7.2, as released](../figures/quiet2015/dec4_walkthrough/B7_2_normalisation_original.svg)

*Figure B7.2b. The same with P-AIRCARS as released: the gains at 98.56 MHz scatter much more.*

### B7.3 An experiment: rescale by the median instead

The notebook redoes round 0 and then tries a change that is not in P-AIRCARS: dividing the gains by their median, as in B5.
If the rescaling is the cause, the flux should then stay the same.

![B7.3](../figures/quiet2015/dec4_walkthrough/B7_3_experiment.svg)

*Figure B7.3. The predicted change in flux with P-AIRCARS's rescaling (coloured) and with the median (grey).
With the median the flux does not change.
This is computed from the table; the notebook step that measures it on the data has not been run yet.*

### B7.4 Rounds 1–7

The notebook shows rounds 1–7 from the files the pipeline kept.

![B7.4](../figures/quiet2015/dec4_walkthrough/B7_4_rounds.svg)

*Figure B7.4. (a) The flux of each round: at both frequencies it rises from 25.3 to about 28 kJy in round 1 and settles at 27.1 kJy by round 7; the ratio stays between 1.00 and 1.01.
(b) The measured leakage in each round.
(c) The typical gain of each round's table.*

## B8. Make the final image (paper §4.2, §6.2)

All tables are applied to the whole observation, averaged to 2 s.
Then one 10 s image is made per coarse channel, at the time of an AIA 193 Å image of the Sun, 03:52:26.5 UT.
(AIA is the ultraviolet imager on NASA's Solar Dynamics Observatory.)

### B8.1 Cut out the data for the final image

The pipeline takes the observation without its ends, 03:50:05 to 03:54:47, averages it to 2 s, keeps the 6 inner fine channels and moves the phase centre to the Sun.

![B8.1](../figures/quiet2015/dec4_walkthrough/B8_1_cut.svg)

*Figure B8.1. (a) The Sun's signal through the observation, averaged to 2 s (black); orange: the cut ends; green: the 10 s of the final image.
(b) The phase centre moves to the Sun.*

### B8.2 Apply the calibration

Three sets of tables are applied in turn:
the Cen A tables (B3);
the round-9 gains and bandpass of the intensity self-calibration (B5), interpolated between the snapshots;
and the final polarisation table (B7).

![B8.2](../figures/quiet2015/dec4_walkthrough/B8_2_apply.svg)

*Figure B8.2. (a) The three sets of tables.
(b) The gains of a few tiles, interpolated between the snapshots.
(c) The polarisation table raises the flux by 4–8 % at 97.28 MHz and by 2–7 % at 98.56 MHz.*

### B8.3 Mark bad data for the final image (flagging) (paper §5)

The flagging is the same as for Cen A (B3.2): broken tiles (again only partly), the ends of the observation, zeros, and outliers among baselines of similar length.

![B8.3](../figures/quiet2015/dec4_walkthrough/B8_3_flag.svg)

*Figure B8.3. (a) Per tile: the broken tiles are only partly flagged; Tile015 fully.
(b) Per time step: three 2 s steps at each end are flagged.
(c) The outlier search adds 0.1–0.5 %.*

### B8.4 Make the image (paper §6.2)

wsclean makes the image from the corrected data, using all 6 fine channels and 5 time steps of 2 s.
The pixels are 65″, a quarter of the PSF.
The longest baselines are given gradually less weight.

![B8.4](../figures/quiet2015/dec4_walkthrough/B8_4_image.svg)

*Figure B8.4. The final images, before the beam correction.
98.56 MHz: peak 694 Jy/beam (0.97 MK), flux 26.6 kJy.
97.28 MHz: peak 726 Jy/beam (1.01 MK), flux 26.9 kJy.
Also shown: Q, U and V, the clean model and the residual.*

### B8.5 Correct for the primary beam

The image is divided by the primary beam from the FEE model.
At the Sun the beam is 0.96 at both frequencies, so the ratio does not change.

![B8.5](../figures/quiet2015/dec4_walkthrough/B8_5_pbcor.svg)

*Figure B8.5. The beam at the Sun: 0.958 and 0.957.
The flux rises to 28.0 and 27.7 kJy; the ratio stays 0.99.
The corrected images are shifted by one pixel from the uncorrected ones; we do not know which is right.*

### B8.6 Convert to solar coordinates

The image is converted from sky coordinates to arcseconds from the Sun's centre and rotated so that solar north is up.

![B8.6](../figures/quiet2015/dec4_walkthrough/B8_6_hpc.svg)

*Figure B8.6. (a) The image in sky coordinates; solar north is 15° to the east.
(b) The same in solar coordinates; the dotted circle is the optical limb.*

## B9. The flux ratio through the pipeline

| After | 98.56 / 97.28 MHz | as released |
| --- | --- | --- |
| Cen A tables only | 1.02 | 1.06 |
| Intensity self-calibration | 1.01 | 0.99 |
| Polarisation self-calibration, round 0 | 1.01 | 0.99 |
| Polarisation self-calibration, round 1 | 1.01 | 1.26 |
| Final image (26.55 / 26.85 kJy) | 0.99 | 1.27 |

The notebook prints the same table from its own run.

**How we found the cause.**
With P-AIRCARS as released the ratio jumped in the first polarisation round, and most of the jump came from the fine channels at 98.80 and 98.96 MHz, which carry interference in Cen A (B7.2).
We tested this with two full pipeline runs on calculon, each with one change and everything else the same:

| Final image, flux within 2 R☉, beam-corrected | 97.28 MHz | 98.56 MHz | ratio |
| --- | --- | --- | --- |
| P-AIRCARS as released | 28.14 kJy | 35.63 kJy | 1.27 |
| as released, the two channels flagged in the Sun (15 Dec 2026) | 28.16 kJy | 29.07 kJy | 1.03 |
| fixed P-AIRCARS, which keeps our Cen A flags (17 Dec 2026) | 28.07 kJy | 27.78 kJy | 0.99 |

97.28 MHz does not change; 98.56 MHz drops to the same level.
So the brightening of 98.56 MHz was caused by the lost Cen A flags.

![Final images, as released and fixed](../figures/quiet2015/dec4_aia24/dec4_keepflag_compare.svg)

*Figure B9a. The final images of both runs on the same colour scale. Top: P-AIRCARS as released. Bottom: fixed.*

**All 24 channels.**
Two earlier runs over all 24 coarse channels, with P-AIRCARS as released, gave a ratio of 1.47 with the polarisation self-calibration and 1.01 without it.
In those runs the polarisation self-calibration raised the flux most at 98.56 MHz (×1.56).
We then reran all 24 channels over the whole scan with the fixed P-AIRCARS (17–20 December 2026), pair 76-77 with the hand-flagged Cen A.
98.56 MHz now matches 97.28 MHz: the median peak over the 28 images of 10 s is 1.09 and 1.08 million K.
The polarisation self-calibration now raises the flux at 98.56 MHz by ×1.15, close to 97.28 MHz (×1.11).
It still raises the flux by 1–15 % at the other channels below 170 MHz, and changes it by less than 4 % above, except at 240.63 MHz (×1.10). Why it raises the flux at all is not confirmed.
The hand flags only survive if P-AIRCARS is started without its flag reset (option `--do_forcereset_weightflag`), because that reset also clears the Cen A flags. Our first rerun of pair 76-77 had the reset on and gave exactly the old images.
The movie of all 24 channels is Highlight 2 on the [project page](https://github.com/i4Ds/solar-radio-imaging-spectroscopy#readme).
It is also on the [gallery page of this observation](https://jubilant-dollop-5y88y7y.pages.github.io/o/1133236216.html).

![B9](../figures/quiet2015/dec4_walkthrough/B9_two_frequencies.svg)

*Figure B9b. (a) The flux of both channels after each step, and their ratio (fixed run).
(b) All 24 channels: flux with the polarisation self-calibration over flux without it, with the Cen A flags cleared (as released, orange) and kept (fixed, green).*

---

## Found in the code, not confirmed by a test

- All flags of the Sun data are removed at the start, including those of the broken tiles (B2.5).
- Broken tiles are flagged only in the rows where they are listed first (B3.2, B8.3).
- The Cen A cut-off at the ends is computed for 0.5 s steps, but Cen A has 4 s steps (B3.1).
- The Cen A model may be computed for the wrong start time (B3.3).
- The polarisation step may keep the round-1 table for the final image, not the round-2 table it applied.
- The test for when the leakage has converged appears to be inverted.

## Fixed in our P-AIRCARS

- The first Cen A bandpass round removed all existing flags, including the hand-set interference flags and the broken tiles (B3.4). Confirmed by full runs (B9); fixed with one line; report to the developers drafted, not sent.

## Where the code differs from the paper

- The calibrator may have a different attenuation; the code corrects for it (B3.6).
- The code flags with CASA tools, not with the paper's own method (B2).
- The code uses five fixed snapshots instead of searching for the best time (B4).
- The code fixes the Sun's position at the start, not at the end (B5.2).
- The code cleans deeper (5σ to 3σ instead of about 10σ to 7σ) and uses baselines from 10 λ instead of 3 λ (B5).
- The code solves D as a full matrix, so D also contains the gains (B7.1).

## Open questions

- With P-AIRCARS as released, why did the polarisation solve make 98.80 and 98.96 MHz far too bright instead of correcting them (B7.2)?
- Does rescaling by the median remove the brightening on the real data (B7.3)?
- Does the 24-channel rerun with the fix give a ratio near 1 at 98.56 MHz, and how much of the polarisation step's rise at the other channels remains (B9)?
- Stokes Q looks negative over the disc in Figure A5 but positive in Figure B8.4.
- The beam-corrected images are shifted by one pixel (B8.5).
- The final image time is given as 03:52:26.5 in the header but 03:52:25.5 in the logged command.
- The final 97.28 MHz image has 290 pixels across, although 294 were asked for.
- The notebook helpers use a solar radius of 958″; on 4 December it is 973″.

---

## Where it is in the code

P-AIRCARS 3.0.7, commit bb30cde59 (fd52fd4ce plus the fix of B3.4), files under `paircars/` on calculon.

| Step | Code |
| --- | --- |
| Main program | `pipeline/master_flow.py` (`master_control`) |
| Averaging limits (B2.4) | `utils/calibration.py` 670–762 |
| Ends of the observation (B2.4) | `master_flow.py` 875–950, `pipeline/flagging.py` 156–191 |
| Reset of flags (B2.5) | `master_flow.py:954`, `casatasks.py:39` |
| Select data (B3.1, B4.1, B8.1) | `do_target_split.py`, `casatasks.py:196`, `ms_metadata.py:66` |
| Flag Cen A (B3.2) | `flows.py` 337–380, `utils/flagging.py:123`, `basic_cal.py:702` |
| Cen A model (B3.3) | `import_model.py:51` |
| Bandpass, cross-hand phase (B3.4, B3.5) | `basic_cal.py` 112–163, 296–482; `crossphasecal.py:168` |
| The fix (B3.4) | `basic_cal.py:289`, `run_postcal_flag` calls `single_ms_flag(..., restore_flag=False)` |
| Join, attenuation (B3.6) | `utils/calibration.py:154`, `:1089` |
| Apply Cen A (B4.2) | `do_apply_basiccal.py:171`, `do_selfcal.py:226` |
| Intensity self-calibration (B5, B6) | `do_selfcal.py` 73, 418–776; `selfcal_utils.py:199`, `:251`, `:1239` |
| Polarisation self-calibration (B7) | `do_selfcal.py:788`, `selfcal_utils.py:344`, `:455`, `utils/calibration.py:977` |
| Final image (B8) | `do_apply_selfcal.py`, `flows.py:1779`, `uvflagger.py:239`, `do_imaging.py`, `single_image_mwapbcor.py:35`, `make_data_products.py` |

## Running the notebook

P-AIRCARS needs Linux.
On the Mac it runs in a container called `paircars`, inside a virtual machine started with Colima ([paircars-mac.md](paircars-mac.md)).
VS Code on the Mac connects to a Jupyter server in the container, which runs the notebook code.

Once, to install:

```bash
cd ~/Projects/solar-burst-multiview
bash walkthrough/mac/setup_nb.sh      # about 10 minutes, ends with NB_ENV_OK
```

Each time, to start the server:

```bash
bash walkthrough/mac/jupyter.sh       # prints http://127.0.0.1:8890/?token=…
bash walkthrough/mac/jupyter.sh stop  # to stop it
```

In VS Code, open `walkthrough/paircars_walkthrough.ipynb`, click **Select Kernel** → **Existing Jupyter Server…**, paste the printed address, and choose **P-AIRCARS walkthrough (paircars_nb)**.
To load a new version of the notebook: ⇧⌘P → **File: Revert File**, then **Restart** the kernel and **Run All**.

A full run takes a few hours, mostly for the self-calibration.
The notebook reads the data from `~/Projects/P-AIRCARS-data/walkthrough/paircars` and never changes them.
