# P-AIRCARS calibration walkthrough, 4 December 2015

This document belongs with the notebook `walkthrough/paircars_walkthrough.ipynb`.
Together they take apart, one step at a time, how the P-AIRCARS pipeline turns raw MWA data of the Sun into a calibrated image.
The notebook runs each step and plots what the step changed.
This document explains in words what each step does and why.

Part A explains the terms you need, in an order where each builds on the ones before.
Part B goes through the calibration itself, in the order of the paper that describes P-AIRCARS.
Every technical term is explained either in Part A or where it first appears in Part B.
The list of terms at the end says where.

The paper is: Kansabanik, Bera, Oberoi & Mondal 2023, *Tackling the Unique Challenges of Low-frequency Solar Polarimetry with the Square Kilometre Array Low Precursor: Pipeline Implementation*, ApJS, arXiv:2209.06666.
Below it is called "the paper".

Online copy of this document: https://claude.ai/artifact/2shXZ8iUBdvNvzx5SaBpS2

---

# Part A. Background

## A1. The telescope (the MWA)

The **Murchison Widefield Array (MWA)** is a radio telescope in Western Australia.
It observes between 70 and 300 MHz, that is, radio waves 1 to 4 m long.
In 2015 it had 128 **tiles**.
A tile is a flat 4 × 4 grid of 16 small antennas (dipoles) lying on the ground.
A tile does not move.
Instead it is "pointed" electronically: small delays are added to the signals of its 16 dipoles, so that the signals from one direction of the sky arrive in step and add up.
The MWA can only use a fixed set of such delay settings, which are called **sweet-spot pointings**.

Each dipole has two arms at right angles to each other: one points east-west and is called **X**, the other points north-south and is called **Y**.
The two arms are called the **feeds**.
Each picks up one of two perpendicular components of the incoming radio wave.

![A1](../figures/quiet2015/dec4_walkthrough/A1_array.svg)

*Figure A1. Where the 128 tiles stood on 4 December 2015, read from the measurement set of the Sun.
Most tiles sit in a dense core about 100 m across.
The rest spread out to about 1.5 km, and these set the longest baselines (A2).
The red crosses are the 11 tiles that the observatory marked as broken (B2).
Ten of them are marked in the Sun's metafits file; the eleventh, Tile153, is marked only in the Cen A metafits.
P-AIRCARS does not keep the broken tiles out of the self-calibration (B2, "reset"); it flags them only for the final image (B8.3).*

## A2. How an interferometer measures: visibilities and baselines

A single tile sees a large patch of sky, about 20° across at 100 MHz, and on its own it cannot make a sharp image.
The MWA, like most radio telescopes of its kind, is therefore an **interferometer**: it combines the signals of every pair of tiles.

For every pair of tiles, the **correlator**, a computer at the telescope, multiplies the two signals and averages the product over a short time.
The result is a complex number called a **visibility**.
Its **amplitude** says how strong the signal common to both tiles is.
Its **phase** is the time shift between the two tiles, expressed as an angle.

The line between two tiles is called a **baseline**.
With 128 tiles there are 128 × 127 / 2 = 8128 baselines.
Each baseline measures the sky at one angular scale.
Short baselines see large structures, such as the whole Sun.
Long baselines see fine detail.

The length of a baseline is often counted in **wavelengths (λ)** rather than in metres, because what matters is the length divided by the wavelength.
At 97 MHz the wavelength is 3.1 m, so a baseline of 112 m is 36 λ long.
The plane in which baselines are drawn, measured in wavelengths, is called the **uv plane**, and the length of a baseline in it is its **uv distance**.

Because every tile has two feeds, each baseline gives four visibilities, which are called **correlations**.
**XX** combines the X feed of one tile with the X feed of the other.
**YY** combines the two Y feeds.
**XY** and **YX** combine the X feed of one tile with the Y feed of the other; they are called the **cross-hand** correlations.

An **image** of the sky is made by Fourier-transforming the visibilities of all baselines.
The raw result is called the **dirty image**.
It is the true sky blurred by the pattern that the array makes from a single point source.
That pattern is called the **point spread function (PSF)**, or the **synthesised beam**.
The width of its central peak sets the resolution, here about 5′ (300″) at 97 MHz.

**Deconvolution**, also called **cleaning**, removes the side lobes of the PSF from the image.
It looks for the sky model that, once blurred by the PSF, gives the dirty image.
That model is a list of components and is called the **clean model**.
Cleaning stops when what is left falls below a **threshold**.
The threshold is given in units of **σ**, the noise level of the image: the standard deviation of the pixel values away from the Sun.
**Multiscale** cleaning builds the model from blobs of several sizes, which suits an extended source like the Sun.
What is left after the model has been removed is called the **residual**.

The **dynamic range** of an image is its peak divided by σ.
The higher the dynamic range, the cleaner the image.

![A2](../figures/quiet2015/dec4_walkthrough/A2_baselines.svg)

*Figure A2a. The baselines of one 0.5 s snapshot (a single time step; here 03:50:13 UT, 97.28 MHz), before any calibration.
Left: the uv plane. Each dot is one baseline, and each baseline appears twice, once seen from each of its two tiles.
Middle: how many baselines there are of each length, with the limits used later: 10 λ (B5.1), 36.3–972.8 λ for the Cen A model (B3.2), and 100 λ (B5.2).
Right: the raw amplitude of the Sun against baseline length.
Baselines shorter than about 30 λ see the whole disc and have a high amplitude.
By about 100 λ the disc is resolved out, and only its finer structure and noise remain.
This is why the notebook uses the short baselines to follow the Sun's total flux (B2).
Red: baselines that involve a broken tile.*

![A2b](../figures/quiet2015/dec4_walkthrough/A2b_clean.svg)

*Figure A2b. Cleaning, shown on the final 10 s image at 98.56 MHz (B8.4).
Left: the image.
Middle: the clean model, that is, the components that cleaning found, in Jy per pixel.
Right: the residual, what is left over.
The image is the clean model blurred with a smooth version of the central peak of the PSF, plus the residual.
The dashed circle is the optical Sun.
The radio Sun is larger, because at 98 MHz we see the corona above the visible surface.*

The imaging program that P-AIRCARS uses is called **wsclean**.

## A3. Frequencies: coarse channels and fine channels

The MWA records 30.72 MHz of bandwidth at a time.
The receivers split this into 24 **coarse channels** of 1.28 MHz each.
A coarse channel is named by a number, and its centre frequency is that number times 1.28 MHz.
Channel 76 is at 76 × 1.28 = 97.28 MHz, and channel 77 is at 98.56 MHz.

The 24 coarse channels do not have to lie next to each other.
For the 2015 solar observations they were placed as **12 pairs of neighbouring channels**, spread from 79 to 241 MHz:
79.36 / 80.64, 88.31 / 89.59, 97.28 / 98.56, and so on up to 239.35 / 240.63 MHz.
In this way only 24 channels give a wide view of the spectrum.
This is why the data come in pairs, and why we process one pair at a time.
This walkthrough uses the pair 76-77.

Each coarse channel is divided further into **fine channels**.
In these data there are 8 fine channels of 160 kHz in each coarse channel.
They were recorded at 40 kHz and then averaged to 160 kHz.
The first and the last fine channel of each coarse channel are weak and unreliable.
The reason is the filter that cuts the coarse channel out of the full band: it loses sensitivity towards its edges, which is called **filter roll-off**.
P-AIRCARS drops these two channels, which leaves 6 fine channels per coarse channel.

**Why there are coarse channels at all.**
The reason is technical.
The receiver digitises the whole band at once and then cuts it into coarse channels with a digital filter bank.
Each coarse channel is then a data stream of manageable size, and separate pieces of hardware can process the streams in parallel.
The coarse channels are also what makes it possible to pick 24 channels spread over 80–300 MHz, instead of one block of 30.72 MHz.

**Why there are fine channels.**
The correlator divides each coarse channel further, for four reasons.
- **Smearing.** The length of a baseline in wavelengths changes with frequency: across 1.28 MHz at 98 MHz it changes by 1.3 %. Averaging over the whole coarse channel would blur sources away from the centre of the image. Narrow channels keep this blurring small.
- **Interference.** Man-made signals are usually narrow in frequency. With fine channels, only the affected 160 kHz has to be flagged, not the whole 1.28 MHz (see the figure in A9).
- **The bandpass.** The response of the instrument changes across a coarse channel, so it is measured and corrected for each fine channel separately.
- **Science.** Solar radio bursts drift in frequency within a second, and fine channels can follow that drift.

**Why the edge channels are recorded at all.**
The filter bank divides each coarse channel into equal fine channels without knowing which of them are good.
So the edge channels come out automatically, and recording them costs almost nothing.
Their weakness is known and smooth: the response of the filter falls off towards the edges of the coarse channel.
In principle this can be corrected, and some software does correct it and keeps the edge channels.
Near the edges, however, signal from the neighbouring coarse channel can also leak in.
P-AIRCARS makes the safe choice and drops them.

![A3](../figures/quiet2015/dec4_walkthrough/A3_channels.svg)

*Figure A3. Top: the 24 coarse channels of the 2015 solar observations, placed as 12 pairs; the pair used in this walkthrough is in red.
Bottom: the raw spectrum of the Sun across coarse channels 76 and 77, with one bar for each 160 kHz fine channel.
Grey: the edge channels that P-AIRCARS drops (B3.1).*

The figure does not show what the explanation above leads one to expect.
In these data the edge channels, and the channel at the centre of each coarse channel, are about 35 % *higher* than the others, not lower.
We have not confirmed why.
A likely reason is that the software that converted the raw MWA data into the measurement set had already divided the data by the response of the filter.
That corrects the signal, but it also raises the noise most where the filter is weakest.
This median is dominated by the long baselines, where the amplitude is mostly noise (Figure A2a, right), so those channels come out higher.

## A4. Units: flux density and brightness temperature

**Flux density** is the power that a source delivers per unit area and per unit frequency.
It is measured in **jansky (Jy)**: 1 Jy = 10⁻²⁶ W m⁻² Hz⁻¹.
Near 100 MHz the quiet Sun delivers about 25 000 Jy, written **25 kJy**.
In an image, each pixel is given in **Jy per beam**: the flux density within the area of one PSF.

**Brightness temperature (T_B)** expresses the same brightness as the temperature that a black body would need in order to shine that brightly at that frequency.
It is given in kelvin; **MK** means a million kelvin.
At these frequencies the radio Sun we see is its hot outer atmosphere, the corona, and the quiet Sun has a T_B of about 1 MK.
A **quiet Sun** is one with no radio bursts, only the steady thermal emission of the corona.

![A4](../figures/quiet2015/dec4_walkthrough/A4_units.svg)

*Figure A4. One image of the quiet Sun in two units.
It is the final P-AIRCARS image at 97.28 MHz, in Stokes I, covering 10 s from 03:52:26.5 UT (the DATE-OBS in the file header).
Left: in Jy/beam, the flux density within one beam (the PSF, shown as the ellipse at lower left, 322″ × 287″).
The peak is 755 Jy/beam.
Summing the image over a circle of two solar radii and dividing by the beam area gives the Sun's total flux density, 28.1 kJy.
Middle: the same image in brightness temperature, T_B = S λ² / (2 k Ω), where Ω is the beam area (2.47 × 10⁻⁶ sr).
At 97.28 MHz, 1 Jy/beam corresponds to 1394 K, so the peak is 1.05 MK.
Right: a cut through the peak (dotted line), which is the same curve read on two axes.
The dashed circle and the grey band mark the optical disc; the radio Sun is larger.
This image was made after the polarisation self-calibration, which raises 97.28 MHz by about 10 % (B7).*

## A5. Polarisation and the Stokes parameters

A radio wave oscillates in a plane perpendicular to its direction of travel.
The way it oscillates is called its **polarisation**.
If it swings back and forth along a line, it is **linearly polarised**.
If its direction rotates, it is **circularly polarised**.
If it does neither in a consistent way, it is **unpolarised**.

Four numbers describe the polarisation; they are called the **Stokes parameters**.
**I** is the total intensity.
**Q** and **U** describe the linear polarisation.
**V** describes the circular polarisation.

They are computed from the four correlations (A2):
- I = ½ (XX + YY);
- Q = ½ (XX − YY);
- U = ½ (XY + YX);
- V = ½ i (YX − XY).

The sign conventions differ between authors.
Whatever the convention, I and Q use only XX and YY, which are called the parallel-hand correlations, and U and V use only the cross-hand correlations XY and YX.
The quiet Sun is almost unpolarised, so its Q, U and V are close to zero.
The circular polarisation (V) of solar radio emission carries information on the magnetic field in the corona, and measuring it is what P-AIRCARS was built for.

**Polarisation leakage** is an instrumental error.
Small differences between the X and Y feeds make part of Stokes I appear as false Q, U or V.

![A5](../figures/quiet2015/dec4_walkthrough/A5_stokes.svg)

*Figure A5. The four Stokes images of the final 10 s at 98.56 MHz, after all calibration (B8).
Q, U and V are shown on a colour scale of ±5 % of the peak of I.
What remains in them is a few per cent of I; the largest is a negative Q of about 2–3 % over the disc.
Sorting out how much of this is real and how much is remaining leakage is the task of the polarisation self-calibration (B7).*

## A6. Data files: observations, measurement sets and columns

An **observation** is one continuous recording of one source, identified by its **obsid**.
Radio astronomers also call it a **scan**.
The obsid is the start time in GPS seconds.
For example, 1133236216 is 4 December 2015, 03:49:59 UT (in 2015, GPS time ran 17 s ahead of UT).
The **metafits** file of an observation lists how it was set up: the pointing, the frequencies, the receiver settings and the tiles known to be broken.

A **measurement set (MS)** is the standard file format for visibilities.
It is a table with one row for each baseline and time step.
The columns **ANTENNA1** and **ANTENNA2** give the two tiles of the row.
An MS holds several columns of visibilities:
- **DATA** holds the visibilities as recorded, or as copied in from an earlier step;
- **MODEL_DATA** holds the visibilities predicted from a sky model;
- **CORRECTED_DATA** holds DATA with the calibration applied.

Each visibility also has a **flag**; if the flag is set, the visibility is bad and must not be used.
**Flagging** means marking data as bad.
The **weights** say how much each visibility counts.

**CASA** is a widely used software package for radio astronomy.
P-AIRCARS calls many of its tasks: `split` copies part of an MS into a new one, `gaincal` and `bandpass` solve for the calibration, `applycal` applies it, and `flagdata` sets flags.

![A6](../figures/quiet2015/dec4_walkthrough/A6_timeline.svg)

*Figure A6. The two observations of 4 December 2015 on one time axis.
Top: the parts that P-AIRCARS uses. These are five snapshots of the Sun for the self-calibration (B4.1), 32 s of Cen A for the flux scale (B3.1), and the 10 s of the final image (B8).
Bottom: the raw signal through both observations, one point per time step (each step is 0.5 s for the Sun and about 4 s here for Cen A, after averaging).
The two levels cannot be compared directly: the receivers weakened the Sun's signal 13 dB more than Cen A's, a factor of 20 (A8).*

## A7. Calibration

The signal of each tile passes through amplifiers, cables and filters, and before that through the ionosphere.
Each of these changes its amplitude and phase, in a different way for every tile, feed, frequency and moment.
**Calibration** measures these changes and undoes them.

The change for one tile and feed is described by a complex number, its **gain**.
A visibility of tiles i and j is multiplied by the gain of i and by the complex conjugate of the gain of j.
Dividing by these gains restores the true visibility.
A set of gains for all tiles is called a **calibration table**, or a **solution**.
**Solving** means finding the gains that make the measured visibilities match a model of the sky.
The time over which one set of gains is solved is the **solution interval**.
The **reference tile** is the tile whose phase is fixed at zero; the phases of all other tiles are measured relative to it.

Gains that change with frequency within a channel are called the **bandpass**.
Gains that change with time are usually just called **gains**.

The overall scale of the gains decides the **flux scale**, that is, whether 1 unit in the data really is 1 Jy.
To set it, one observes a **calibrator**: a bright radio source whose brightness is known from catalogues.
Here the calibrator is **Centaurus A (Cen A)**, a bright radio galaxy.
The Sun was observed from 03:49:59 to 03:54:55 UT (296 s).
Cen A was observed one minute later, from 03:55:59 to 03:57:51 UT (112 s); Figure A6 shows the two.
The gains found on Cen A carry the absolute flux scale over to the Sun.

To predict what the calibrator should look like, a **sky model** is needed.
P-AIRCARS takes it from the **GLEAM-X** catalogue of radio sources.
The program **hyperdrive** computes the visibilities that the catalogue sources would produce.

**Self-calibration** uses the target itself instead of a calibrator.
It runs in rounds, and each round has four steps:
1. make an image;
2. take its clean model as the sky model;
3. solve the gains against that model;
4. apply the gains and make a new image.

**Where the model comes from, when all we have is the observation.**
The clean model is not information from outside.
It is what cleaning (A2) finds in our own image: the list of point-like components whose sum, blurred by the PSF, reproduces the image (Figure A2b, middle).
So the first model comes from a first image, and that first image already needs some calibration.
Here that calibration comes from Cen A (B3, B4.2), which is good enough to show the Sun but not good enough for a clean image.
Without any calibration one starts from a simple guess instead: P-AIRCARS uses a round Gaussian blob the size of the radio Sun to place the first image (B5.2).

**Why this works at all, when the model was made from the same imperfect data.**
There are 8128 baselines but only 128 tiles.
A gain belongs to a tile, so one wrong gain spoils all 127 baselines of that tile in the same way.
A sky, which is the same for every baseline, cannot produce such a pattern.
When the gains are solved against the model, the part of the data that fits "one sky and 128 tile gains" is kept, and the part that only a tile error can explain goes into the gains.
The image made with the new gains is cleaner, so its clean model is better, and the next solution is better again.
Figure A7b shows this on our data.
The residual loses its structure, and the dynamic range rises from about 150 in round 0 to about 230 by round 6, and then stays there (the pipeline log gives 150.7, and at most 228.0).

**Phase-only** self-calibration solves only the phases of the gains.
**Amplitude-and-phase** self-calibration solves both the amplitudes and the phases.
Self-calibration loses two things that a calibrator provides: the absolute position of the source and its absolute flux scale.
Both have to be kept right by other means.

Calibrating polarisation needs more than one gain per feed.
The full description of one tile is a 2 × 2 complex matrix, called the **Jones matrix**.
Its off-diagonal elements mix X and Y, so it describes leakage as well as the gains.
**Polarisation self-calibration** solves these Jones matrices on the Sun.
P-AIRCARS uses the program **QuartiCal** for this.

**QuartiCal** is a general calibration program for radio interferometers.
It is written in Python at Rhodes University and SARAO (the South African Radio Astronomy Observatory), mainly for the South African telescope MeerKAT, and it is the successor of an older program, CubiCal.
It reads a measurement set, compares the data with a model column, and solves for one or more chains of Jones matrices for each tile, time interval and frequency interval.
Unlike CASA's `gaincal`, it can solve the full 2 × 2 matrix, including the off-diagonal elements that mix X and Y.
This is why P-AIRCARS uses QuartiCal for polarisation, and CASA for the simpler intensity gains.

Nothing in QuartiCal itself is specific to the MWA.
P-AIRCARS adapts it from the outside, in six ways:
- It runs QuartiCal inside a **udocker** container (a way to run a software container without administrator rights), so that the program and its libraries do not have to be installed on the computer.
- It asks for one Jones term, called D, of type "complex", which is a full complex 2 × 2 matrix per tile.
- The model is the Sun's own clean model, predicted into MODEL_DATA by wsclean after the apparent leakage has been removed from Q, U and V (B7.1).
- It keeps the baselines between 30.8 and 3000 m, and converts this range from CASA's notation to QuartiCal's.
- It chooses the reference tile and the solution intervals (240 s and one fine channel), and in later rounds it asks for one matrix shared by all tiles.
- After the solution it flags outlying matrices and normalises the table (B7.1, B7.2); QuartiCal does not do this itself.

Figure A7c shows such a table from our data.

The **primary beam** is the sensitivity of a single tile across the sky.
It is highest in the pointing direction and falls off away from it.
It is different for X and Y, so it also affects the polarisation.
The **FEE model** (fully embedded element model) is the standard computed model of the MWA tile beam, and **hyperbeam** is the program that evaluates it.
**Primary-beam correction** divides the image by this beam.

![A7b](../figures/quiet2015/dec4_walkthrough/A7b_selfcal_rounds.svg)

*Figure A7b. The intensity self-calibration of the Sun at 97.28 MHz, round by round (B5).
The rows are the image, its clean model, and the residual.
The clean model of one round is the sky model of the next.
Round 0 is calibrated with the Cen A tables only; its residual still has a strong negative band below the Sun, which is gone by round 5.
Right: the dynamic range, the peak of the image divided by the noise far from the Sun.
It rises from about 150 to about 230 by round 6 and then stops improving (the pipeline log gives 150.7, and at most 228.0; the figure's own noise estimate differs slightly).*

![A7c](../figures/quiet2015/dec4_walkthrough/A7c_quartical_jones.svg)

*Figure A7c. A QuartiCal table from our data: the full Jones matrix of each tile and fine channel, from round 1 of the polarisation self-calibration at 98.56 MHz (B7).
The four panels show the amplitudes of the four elements of the matrix.
The diagonal elements (XX, YY) are the gains of the two feeds, around 0.9.
The off-diagonal elements (XY, YX) are the leakage between the feeds, typically 2–3 %, but 15 % and more for some tiles (note that their colour scale is 10 times smaller).
Grey: flagged.*

![A7](../figures/quiet2015/dec4_walkthrough/A7_gains.svg)

*Figure A7. What calibration tables hold, shown as amplitudes.
Left and middle: the Cen A bandpass (B3.5), with one gain per tile (rows) and fine channel (columns), for the X feed.
In coarse channel 76 the gains are smooth across frequency and differ from tile to tile; that difference is what the calibration removes.
In coarse channel 77 the channels with FM interference stand out (A9).
98.16 MHz has no solution, and 98.8 and 98.96 MHz have erratic or missing ones; 98.0 MHz is an edge channel and has already been dropped.
P-AIRCARS fills such gaps by interpolation (B3.6).
Right: the gains of round 9 of the intensity self-calibration (B5), one per tile for each of the 5 snapshots, divided by their median.
Most tiles change by less than 10 % within the 4 minutes.*

## A8. Interference and the receiver attenuation

**Radio-frequency interference (RFI)** is man-made radio signals that contaminate the data, for example from FM radio stations between 87.5 and 108 MHz.
The data affected by it are flagged.

The **receiver attenuation** weakens the signal by a set amount before it is digitised.
It is given in **decibels (dB)**: 10 dB is a factor of 10 in power, and 13 dB a factor of 20.
The Sun is so bright that it would overload the receivers, so it is observed with more attenuation than a calibrator.
The calibration must then be corrected for the difference.

![A8](../figures/quiet2015/dec4_walkthrough/A8_rfi_attenuation.svg)

*Figure A8. (a) Interference. The raw spectra of the Sun and of Cen A, as the median over all baselines, each divided by the level of its clean channels; flags are ignored here.
In Cen A, 98.16 MHz is 13 times the clean level on average, and 21 times in the worst 4 s step.
98.96 MHz is 7.6 times the clean level on average (11 times at worst), and 98.0 MHz 5.1 times (7.6 times at worst).
98.8 MHz is weaker: 1.2 times on average and 1.5 times at most.
The red bands are the four channels we flagged in Cen A.
The Sun, observed just before, shows no interference; its edge and centre channels are 20–33 % higher than the others (A3).
(b) The receiver attenuation, read from the two metafits files: 14 dB for the Sun and 1 dB for Cen A.
The difference of 13 dB is a factor of 20.0 in power, or 4.47 in voltage, and a tile's gain measures voltage.
(c) The pipeline's Cen A bandpass (`.bcal`) against the copy that is applied to the Sun (`.bcal.att14.0`): every gain of both coarse channels is multiplied by exactly 0.2239 = 10^(−13/20) (B3.6).
A visibility carries two gains, so the Sun's visibilities are scaled by 0.2239² = 1/20.*

## A9. The data of this walkthrough

|  | Sun | Calibrator |
| --- | --- | --- |
| Source | quiet Sun | Centaurus A |
| Obsid | 1133236216 | 1133236576 |
| Time (UT, 4 Dec 2015) | 03:49:59–03:54:55 | 03:55:59–03:57:51 |
| Receiver attenuation | 14 dB | 1 dB |
| Time step | 0.5 s | 4 s |
| Fine channels | 160 kHz | 160 kHz |

**Coarse channels 76 and 77 (97.28 and 98.56 MHz).**
The two frequencies are only 1.3 % apart.
The brightness of the quiet Sun changes slowly with frequency, so the Sun should be equally bright at both.
This gives a simple check of the calibration: the ratio of the Sun's total flux density at 98.56 MHz to that at 97.28 MHz should stay close to 1.
Throughout this document, "too bright" means brighter than at the other frequency of the pair, where the two should be equal.

On 4 December the ratio is:
- 1.06 with the Cen A tables alone, and 0.99 after the intensity self-calibration;
- 1.27 in the final image of the run this document follows, after the polarisation self-calibration (34.08 against 26.90 kJy);
- in two other runs, made with all 24 coarse channels: 1.47 with the polarisation self-calibration (41.39 against 28.07 kJy), and 1.01 without it (26.62 against 26.39 kJy).

So a single step, the polarisation self-calibration, makes 98.56 MHz 27 % brighter than 97.28 MHz in this run, and 47 % in the 24-channel run (B9).
In the 24-channel runs, the final image at 98.56 MHz is 1.56 times brighter with that step than without it.
Without it, the peak brightness temperature at both frequencies is 0.93–0.98 MK, as expected for the quiet Sun.
This walkthrough follows every step in order to show where the difference appears.

**Interference.** Both frequencies lie in the FM radio band (87.5–108 MHz).
In the Cen A observation, four fine channels carry strong interference: 98.0, 98.16, 98.8 and 98.96 MHz.
The figure below shows this.
We flagged these four channels in the Cen A data before running the pipeline.
The Sun observation, made just before, does not show the interference.

![Raw dynamic spectra of the Sun and Cen A, coarse channels 76-77](../figures/quiet2015/dec4_walkthrough/dec4_dynspec_76-77.svg)

*Raw dynamic spectra of 4 December 2015, coarse channels 76 and 77.
A dynamic spectrum (or spectrogram) shows brightness against time (horizontal) and frequency (vertical).
Each pixel is the median amplitude over all baselines for one time step and one fine channel, before any calibration.
Left: the Sun. Right: Cen A.
The colour scale is logarithmic and differs between the two panels.
The bright horizontal bands in the Cen A data are the interference, up to 15 times the level of the clean channels.
The faint lighter stripes in the Sun panel sit at the edges and at the centre of each coarse channel, in the same place in both coarse channels.
Because they repeat with the coarse channels, they come from the instrument, not from the sky.
The few short vertical spikes in the Sun data last a single 0.5 s step; we have not checked where they come from.
Made with `scripts/calculon/dec4_walkthrough/dynspec.py` and `scripts/dec4_dynspec_fig.py`.*

**The pipeline run we compare with.**
Before writing the notebook, we ran the complete P-AIRCARS pipeline on exactly these data.
That run was on calculon, the FHNW computing cluster where the 2015 data are processed.
We told the pipeline to keep every file it normally deletes:
- the measurement sets of each step;
- the calibration tables of each round;
- the images of each self-calibration round.

Its output folder is called `1133236216_ch76-77_keep`: the obsid, the coarse channels, and "keep" for the kept files.
These files have been copied to this Mac.
After each step, the notebook checks its own result against the file that the pipeline made at the same point.

---

# Part B. The calibration, step by step

## How to run the notebook

### What runs where

P-AIRCARS needs Linux.
On this Mac it runs inside a **container**, a small Linux system that runs inside a virtual machine.
The virtual machine is started with **Colima** (profile `paircars`), and the container is also called `paircars`.
Its setup is described in [paircars-mac.md](paircars-mac.md).

The notebook does its work inside that container.
You look at it and run it from VS Code on the Mac.
VS Code connects to a **Jupyter server** running in the container.
A Jupyter server is a program that runs notebook code and sends back the results.
The code runs in the container's Python environment `paircars_nb`.
That environment has the same P-AIRCARS version as calculon (commit fd52fd4ce), with Jupyter added.
The environment `paircars`, which runs the normal pipeline, is left unchanged.

The table lists the folders, as they are seen on the Mac and inside the container.

| Mac | Container | What |
| --- | --- | --- |
| `~/Projects/P-AIRCARS-data` | `/data` | all P-AIRCARS data |
| `~/Projects/P-AIRCARS-data/walkthrough/paircars` | `/data/walkthrough/paircars` | the input data and the pipeline run's files, copied from calculon |
| `…/walkthrough/paircars/walkthrough/1133236216_ch76-77` | same under `/data` | everything the notebook writes |
| `~/Projects/P-AIRCARS-data/walkthrough/nb` | `/data/walkthrough/nb` | the helper module `wt.py`, the server log |

The notebook never changes its inputs.

### Once: install

In a terminal on the Mac, run:

```bash
cd ~/Projects/solar-burst-multiview
bash walkthrough/mac/setup_nb.sh
```

This starts Colima and the container if they are not running, creates the environment `paircars_nb` and installs Jupyter in it.
It takes about 10 minutes and ends with the line `NB_ENV_OK`.

### Each time: start the server

```bash
cd ~/Projects/solar-burst-multiview
bash walkthrough/mac/jupyter.sh
```

It prints a line like `http://127.0.0.1:8890/?token=…`.
The token is a password for the server, and it stays the same from one start to the next.
To stop the server, run `bash walkthrough/mac/jupyter.sh stop`.

### Open the notebook in VS Code

1. In VS Code, open the folder `~/Projects/solar-burst-multiview`, then the file `walkthrough/paircars_walkthrough.ipynb`.
2. Click **Select Kernel** at the top right of the notebook.
   (A kernel is the process that runs the notebook's code.)
3. Choose **Existing Jupyter Server…**, paste the URL that `jupyter.sh` printed, and press Enter.
   Give the server any name, for example `paircars`.
4. Choose the kernel **P-AIRCARS walkthrough (paircars_nb)**.
5. Run the cells from the top, one at a time (Shift+Enter), or all at once with **Run All**.

The outputs, numbers and plots, are saved in the notebook file on the Mac.

### How long it takes

A full run takes a few hours.
Most of that time goes into the 10 rounds of self-calibration for each coarse channel (B5).
Once the cells above it have run, any cell can be run again on its own.
If the kernel is restarted, run the cells from the top again; most steps then start again from scratch.

## How Part B is organised

Each section of Part B names the section of the paper it follows.
The notebook uses the same numbers: notebook section B3.4 runs the step that B3.4 here describes.
Each section also says where the code we ran (P-AIRCARS 3.0.7) does something different from what the paper describes.
The "Code:" lines give the P-AIRCARS file and line number, in the checkout on calculon (`paircars/`, commit fd52fd4ce).
"Not confirmed" marks something the code suggests but that nobody has tested yet.

| Section | Paper | In the notebook |
| --- | --- | --- |
| B1. What has to be calibrated | §3 | no cell |
| B2. Bad data and flags | §4.1.1, §5 | B2.1–B2.5 |
| B3. Flux scale from Cen A | §4.1.5 | B3.1–B3.7 |
| B4. The data used for self-calibration | §4.1.2, §4.1.3 | B4.1–B4.2 |
| B5. Intensity self-calibration | §3 step 1, §4.1.4, §6.1 | B5.1–B5.3 |
| B6. Bandpass self-calibration | §3 step 2 | inside B5.3 |
| B7. Polarisation self-calibration | §3 step 3 | B7.1–B7.4 |
| B8. The final image | §4.2, §6.2 | B8.1–B8.6 |
| B9. The two frequencies through the pipeline | — | B9 |

## B1. What has to be calibrated (paper §3)

Every tile changes the signal that passes through it, and calibration has to undo these changes (A7).
The paper writes what the instrument does to the visibility of tiles i and j as:

V′ᵢⱼ = Jᵢ Vᵢⱼ Jⱼ† + noise

Here V is the true visibility, the one an ideal instrument would record, and V′ is the visibility that was actually measured.
A visibility is the averaged product of the signals of two tiles (A2).
Jᵢ is the **Jones matrix** of tile i: a 2 × 2 matrix of complex numbers that says how the tile changes the signals of its X and Y feeds, including how much of one leaks into the other (A7).
The symbol † means the conjugate transpose: the matrix with rows and columns swapped and every element replaced by its complex conjugate.

The paper splits each Jones matrix into five factors, each with its own physical cause:

Jᵢ = Gᵢ(t) · Bᵢ(ν) · Kcross(ν) · Dᵢ(ν, t) · Eᵢ(ν, t, direction)

Here t is time and ν is frequency.
The table says what each factor is and where this run finds it.

| Factor | What it is | Where it is found in this run |
| --- | --- | --- |
| G, gain | how each tile's amplitude and phase drift with time (electronics, ionosphere) | first from Cen A (B3), then intensity self-calibration, one value per minute (B5) |
| B, bandpass | how each tile's amplitude and phase vary across frequency | from Cen A, which also sets the flux scale (B3), then bandpass self-calibration (B6) |
| Kcross, cross-hand phase | the phase difference between the X and Y signal paths, the same for all tiles | from the XY and YX correlations of Cen A (B3.5) |
| E, primary beam | the tile's sensitivity in each direction, for X and Y | the FEE model, applied to the image (B7, B8.5) |
| D, beam error | what is wrong with the beam model for each tile, including leakage | polarisation self-calibration with QuartiCal (B7) |

The primary beam and the FEE model, the standard computed model of the MWA tile beam, are explained in A7.
Self-calibration means solving for these factors with the Sun itself as the sky model, instead of a calibrator (A7).

The paper groups the factors into three calibration steps:
1. Intensity self-calibration finds G.
2. Bandpass self-calibration finds B.
3. Polarisation calibration corrects Kcross and E, and then finds D.

In this run there is also an observation of a calibrator, Cen A.
So a Cen A calibration comes first, and it sets the flux scale (paper §4.1.5).

![B1](../figures/quiet2015/dec4_walkthrough/B1_measurement_eq.svg)

*Figure B1. (a) A diagram of the measurement equation, with no data.
The true visibility V of tiles i and j passes through the 2 × 2 Jones matrix J of each tile, and then through the correlator; what is stored is V′ = Jᵢ V Jⱼ† + noise.
(b) Cen A at 97.19 MHz, XX correlation, from the calibrator file of the pipeline run (3 time steps of 12 s): amplitude against baseline length.
Grey: the raw data (column DATA), in correlator units.
Green: the sky model of Cen A (column MODEL_DATA), in Jy (B3.3).
Blue: the data with the Cen A calibration applied (column CORRECTED_DATA), in Jy.
Below 112 m (grey band) the model is not valid, and those baselines are not used.
There the corrected data are 1.43 times the model, which is what one would expect if the model lacks large-scale emission; this is not confirmed.
(c) The same points on baselines longer than 112 m, plotted against the model.
The raw data are 0.48 times the model (median); after calibration they are 1.03 times the model.
The scatter about the model hardly changes, a factor 1.48 for the raw data and 1.43 after calibration.
On single visibilities the scatter comes mostly from noise and from errors in the model, not from the gains.
Which tables were the last to be applied to CORRECTED_DATA (we think the second-round bandpass and cross-hand phase, from `basic_cal.py` 373–432) is not confirmed.*

## B2. Bad data and flags (paper §4.1.1, §5)

*Notebook: B2.1 the metafits files, B2.2 the measurement sets, B2.3 raw spectra on short baselines, B2.4 averaging, B2.5 reset of flags and weights.*

To **flag** a visibility is to mark it as bad, so that later steps ignore it; nothing is deleted (A6).

**What the paper does.**
The paper finds bad data with a ratio it calls rₐ.
rₐ is the mean amplitude on the longest 10 % of baselines, divided by the mean amplitude on baselines shorter than 20 m.
The Sun is a large source, so its amplitude drops on long baselines.
Interference from a distant transmitter looks the same to all baselines, so it raises rₐ.
The paper then flags the data with its own program, ankflag.

**What the code we ran does.**
The steps that the notebook reproduces do not compute rₐ.
Instead they flag with CASA's automatic flagging tasks, and with a P-AIRCARS flagger that works in the uv plane, the plane in which baselines are measured in wavelengths (A2).
These are described where they are used (B3.2, B3.4, B5.3, B8.3).

Before calibration, P-AIRCARS reads or decides four things: the receiver attenuation and the broken tiles, which it reads from the metafits files, and the averaging and the quack, which are described further below.
The **metafits** file of an observation lists its setup, including the receiver settings and the tiles known to be broken (A6).

**The receiver attenuation** (A8).
The receivers reduce the signal by a set amount before it is digitised, given in decibels (dB).
For the Sun the attenuation was 14 dB, for Cen A 1 dB.
That is 13 dB more for the Sun, a factor 20 in power.
The Cen A calibration must therefore be scaled by this factor before it is applied to the Sun (B3.6).
This one number sets the absolute flux scale of every solar image.

**The broken tiles.**
The Sun's metafits marks 10 tiles as broken: Tile034, 075, 102, 107, 121, 142, 144, 157, 163 and 166.
The Cen A metafits, from the observation six minutes later, marks the same 10 tiles and also Tile153.
P-AIRCARS reads the broken tiles from each observation's own metafits.
So Tile153 is flagged in Cen A but not in the Sun.


![B2.1](../figures/quiet2015/dec4_walkthrough/B2_1_metafits.svg)

*Figure B2.1. What the two metafits files contain.
(a) The table TILEDATA: the positions of the 128 tiles, and the Flag column that marks broken tiles.
Red: the 10 tiles flagged in both files (Tile034, 075, 102, 107, 121, 142, 144, 157, 163, 166). Orange: Tile153, flagged only in the Cen A file.
(b) A zoom on the dense core (the box in a): 52 of the 128 tiles lie inside a 300 m × 300 m box.
(c, d) The 16 dipole delays that steer each tile's beam.
For the Sun, which was almost at the zenith (altitude 83°), the tilt is small; for Cen A, at 46° altitude, it is large.
(e) Values from the file header.
The Sun was observed with 14 dB attenuation, Cen A with 1 dB.
The archive marks the first 0.5 s of the Sun observation as bad (QUACKTIM), and the first 3 s of Cen A.
FINECHAN is the correlator's channel width of 40 kHz; the measurement set holds channels of 160 kHz.*

**The measurement sets.**
A **measurement set (MS)** is the file that holds the visibilities: a table with one row for each baseline and time step (A6).
Figure B2.2 shows what is inside the Sun MS and the Cen A MS before the pipeline starts.
It also counts the **autocorrelations**, the rows in which a tile is correlated with itself.

![B2.2](../figures/quiet2015/dec4_walkthrough/B2_2_ms.svg)

*Figure B2.2. What is inside the two measurement sets.
(a) One DATA cell of the raw Sun MS.
One row (tiles 0 and 10, 32 m apart, one 0.5 s time step) holds 16 channels × 4 correlations.
XX and YY carry the signal; XY and YX, the cross-hand correlations (A2), are much weaker.
(b) The time steps: the Sun MS has 582 steps of 0.5 s (291 s), the Cen A MS 27 steps of 4 s (108 s). Cen A starts 6 minutes after the start of the Sun observation, about one minute after its end.
(c) Each time step is 8256 rows: 8128 tile pairs and 128 autocorrelations. The Sun MS has 4,804,992 rows, the Cen A MS 222,912.
(d) The share of flagged data in each channel.
The Sun MS is 15.4 % flagged in every channel: these are the 10 broken tiles and the bad first and last time steps (B2.5).
In our copy of Cen A only the four channels with interference are flagged, at 100 %.
Nothing else is flagged there, so the broken tiles are not flagged in Cen A until P-AIRCARS reads the metafits (B3.2).*

**The raw spectra.**
The notebook plots the raw amplitude on baselines of 10–100 m (notebook B2.3).
The quiet Sun is about 30′ across, so these short baselines see it almost whole, and their amplitude follows its total flux.
Before calibration the amplitude is in arbitrary correlator units, not in janskys (Jy, A4).

*Which baselines resolve the Sun.*
A baseline of length B responds to structure of angular size about λ/B, where λ is the wavelength; here λ ≈ 3.1 m (98 MHz).
A baseline "resolves" a source when the source is larger than this size: the baseline then sees only part of the source's flux.
The table gives the fraction of the total flux that a baseline still sees, for two textbook models of a Sun 30′ across.
These numbers are computed from the models, not measured from these data.

| Baseline | Uniform disk | Gaussian, 30′ FWHM | What the baseline shows |
|---|---|---|---|
| 10 m | ~1.00 | ~1.00 | total flux only |
| 100 m | 0.90 | 0.75 | mostly total flux |
| ~155 m | 0.75 | 0.5 | disk half resolved (Gaussian) |
| ~250 m | 0.5 | ~0.2 | disk half resolved (uniform disk) |
| ~430 m | 0 (first null) | ~0.01 | size and shape of the disk |
| 0.5–3 km | small | ~0 | limb, compact sources, active regions |

FWHM is the full width at half maximum of the Gaussian.
The real Sun lies between the two models.
Near 100 MHz it is often larger than 30′, which moves every number in the table toward shorter baselines.
In these data (Figure B2.3c) the raw amplitude stays near 1 up to about 100 m, falls to 0.5 at about 180 m, and reaches the noise beyond about 300 m.
A uniform disk of about 45′ fits this shape better than either 30′ model.
These are raw, uncalibrated data, so this is not a measurement of the Sun's size.
To see detail of size s, a baseline of about B ≈ λ/s is needed.
Detail of 10′ needs about 1 km, 4′ about 2.6 km (close to the longest baselines of 2015, about 3 km), and 1′ about 10 km.

*Why arrays have many short baselines.*
Arrays such as SKA-Low put many stations close together; about half of SKA-Low's 512 stations lie within about 1 km.
The reason is that not all astronomical objects are small.
- SKA-Low's main target, the 21-cm hydrogen signal from the Epoch of Reionisation, covers the whole sky, with structure on scales from arcminutes to degrees. At 50–200 MHz those scales are measured on baselines of about 10–300 m. The MWA has a dense core for the same reason.
- Faint extended emission, such as Galactic synchrotron emission, supernova remnants, the halos and relics of galaxy clusters, the lobes of Cen A and the Sun, needs high sensitivity to surface brightness, and that comes from a densely filled core.
- An interferometer sees only the scales that its baselines sample. Without short baselines, large structure is not blurred but missing: it is "resolved out".
- The core helps compact sources too. Every baseline adds sensitivity, the combined core gives a wide beam for searches for pulsars and transients, and its stations see nearly the same ionosphere, which helps calibration.


![B2.3](../figures/quiet2015/dec4_walkthrough/B2_3_raw_spectra.svg)

*Figure B2.3. The raw data before any calibration, in correlator units.
(a, b) The median of |(XX+YY)/2| in each fine channel, on the 10–100 m baselines, which see the Sun almost whole.
Grey: the edge channels that P-AIRCARS drops.
The Sun's spectrum rises by 19 % from 96.7 to 99.0 MHz.
This is probably the uncalibrated bandpass rather than the Sun, but it is not confirmed.
On these short baselines the edge channels are not higher than the others, unlike the median over all baselines in A3.
Cen A is flat to within 5 %; its gaps are the four channels flagged for interference.
(c) The Sun's raw amplitude against baseline length, in coarse channel 77, normalised to the 10–30 m baselines.
Up to about 100 m it stays at 1: these baselines see the total flux.
It falls to 0.5 at about 180 m and to 0.09 at 260 m.
Beyond about 300 m it is close to the noise level (dashed line), and beyond about 800 m it is noise only.
The textbook 30′ Gaussian falls off at about the right place; the textbook 30′ uniform disk falls off too late.
Fitted to the 10–300 m baselines, a uniform disk of 45′ matches better than a Gaussian (32′ FWHM).
These fits use raw data, from tiles that are not yet calibrated, so they are not a measurement of the Sun's size (not confirmed).*

**The master flow and Prefect.**
P-AIRCARS's main program is the function `master_control` in `paircars/pipeline/master_flow.py` (2,232 lines).
It reads the input data and the settings, and decides things such as the averaging and which calibrations to run.
It then starts each step in turn: flagging, calibration, self-calibration and imaging.
It is written as a **Prefect** flow.
Prefect is a general Python library for running workflows; it is not astronomy software.
A function marked `@flow` is a pipeline, and the functions marked `@task` are its steps.
Prefect logs every run and every step, retries steps that fail, and shows the progress in a web page (a dashboard).
P-AIRCARS uses it together with Dask (`DaskTaskRunner`) to run many steps in parallel, for example one per channel, on the cores of one machine or on several Slurm nodes.
The notebook does not use Prefect: it calls the same functions directly, one after another.

**The averaging.**
Averaging visibilities over time or over frequency makes the data smaller.
But it blurs sources that lie far from the centre of the image; this blurring is called **smearing**.

*What a baseline measures.*
A baseline B metres long, at wavelength λ, responds to a pattern of stripes on the sky (the **fringes**), much like a grating.
The stripes are λ/B radians apart.
The visibility says how much of the sky's brightness lines up with those stripes.
The **uv point** (u, v) is the baseline as seen from the source, measured in wavelengths; its length is B/λ.
For the longest baseline, B/λ = 2869 m / 3.06 m ≈ 937 wavelengths, so its stripes are 1/937 rad = 3.7′ apart.
At the centre of the image, called the **phase centre**, every stripe pattern has a stripe, whatever its spacing or direction.
Further out, a source sits on stripe number (distance / spacing).
For a source 41′ from the centre, that is stripe 11 of the longest baseline.

*Bandwidth smearing.*
One fine channel (here 160 kHz; a coarse channel is 1.28 MHz, A3) contains a range of frequencies.
So it contains a range of wavelengths, and therefore a range of stripe spacings.
Picture several rulers with slightly different tick spacings, all laid down from the same zero: near zero their ticks agree, and far from it they do not.
Averaging over the channel adds up stripe patterns that agree at the centre and disagree further out, so the signal of a distant source partly cancels.
Only the spacing of the stripes changes, not their direction, so the source is stretched along the line towards the centre (radially).
For these data the effect is small.
Across 160 kHz the spacing changes by 0.16 % (0.16 MHz / 98 MHz), so stripe 11 moves by 0.018 of a stripe, which is negligible.
Across a whole coarse channel (1.3 %) it would move by 0.14 of a stripe.

*Time smearing.*
As the Earth turns, the baseline as seen from the source turns too, and its stripe pattern rotates about the centre.
Averaging over time adds up rotated copies of the pattern.
Again they agree at the centre and disagree further out, but now the source is stretched along a circle around the centre.
Panel (b) of Figure B2.4a shows how far the uv point moves.
During the whole 291 s observation, the uv point of the longest baseline moves by 9 wavelengths, about 1 % of its length of 937 wavelengths.
So its stripes turn and stretch by about 1 %.
One 2 s step moves the uv point by 0.06 wavelengths.

Figure B2.4c shows both effects on a simulated point source, with the baselines of this observation.

*Which loss is limited.*
Smearing spreads a source's flux over a larger patch, so its **peak brightness** in the image drops, while its total flux stays the same.
P-AIRCARS computes the longest averaging that keeps this loss of peak brightness below about 10 % (the factor `R = 0.9` in the code).
It does this for a source at the edge of a region twice the diameter of the Sun.
A second limit on the averaging time comes from the Sun itself.
Features on the Sun drift by about 2.5″ per minute, and P-AIRCARS keeps this drift below half a resolution element.
The result is then capped at 160 kHz and 2 s.
For these data, Earth rotation would allow about 98 s, the channel width about 3 MHz, and the solar motion about an hour.
So the caps of 2 s and 160 kHz decide (Figure B2.4a; notebook B2.4 prints the values).
In practice this means:
- There is no averaging in frequency, because the data are already at 160 kHz.
- The data are averaged to 2 s in time, but only for the final imaging (B8).

Code: `utils/calibration.py` 670–742 (smearing limit), 745–762 (solar motion).

![B2.4a](../figures/quiet2015/dec4_walkthrough/B2_4_smearing.svg)

*Figure B2.4a. Smearing for these data.
(a) The uv plane: every baseline in one 0.5 s step (grey), and in red the longest baseline (2.9 km) over the whole observation.
(b) A zoom on that baseline: in 291 s it moves 9 wavelengths, and a 2 s step averages over only 0.06 wavelengths.
(c, d) The share of its peak brightness that a source keeps, at the edge of the region P-AIRCARS protects (82′, twice the solar diameter at 98 MHz), against averaging time (c) and channel width (d), for the longest baseline.
The curves are scaled to P-AIRCARS's own formulas, so the 10 % line crosses them at P-AIRCARS's limits (98 s, 3.0 MHz).
Blue lines: what was recorded, what is used, and the length of time one image covers.*

![B2.4c](../figures/quiet2015/dec4_walkthrough/B2_4_smearing_sim.svg)

*Figure B2.4c. Simulated smearing of a 1 Jy point source 41′ from the image centre, made with the baselines of this observation at 98 MHz.
This is a simulation, not the observed data.
Left: a source at the centre, which is never smeared.
Top row: averaging over a channel of 0.16 MHz (used here), 3 MHz (the P-AIRCARS limit) and 30 MHz (exaggerated). The source stretches along the line towards the centre.
Bottom row: averaging over 2 s (used here), 98 s (the P-AIRCARS limit) and 4 h (exaggerated). The source stretches along a circle around the centre.
At the P-AIRCARS limits the peaks stay at 0.99–1.00, not 0.90.
The reason is that P-AIRCARS computes its limits for the longest baseline only, while this image gives all baselines the same weight, and most of them are short.
So for these data the limits are cautious.*

*Why average at all.*
Working at full resolution is possible; averaging only saves data volume and computing time.
- Volume: these 2 coarse channels over 296 s, at 160 kHz and 0.5 s, take 4.2 GB. All 24 coarse channels would take about 50 GB for each 5-minute observation, and at the recorded 40 kHz about 200 GB.
- Time: the cost of imaging (the gridding step) grows with the number of visibilities, and self-calibration images the data many times.
- Averaging that is finer than one image costs nothing. Each final image here covers 10 s (B8). So averaging from 0.5 s to 2 s before imaging gives the same 10 s image from 4 times fewer visibilities, as long as the smearing is small, which it is.
- The data already arrive averaged: the correlator recorded 40 kHz channels, and the archive averaged them to 160 kHz (A3).
- Full resolution matters when the Sun changes faster than the averaging time, for example in bursts shorter than a second. Then one images at 0.5 s and accepts the cost (P-AIRCARS option `--image_timeres`).

**Quack: bad data at the start and end.**
The first and last data of an observation can be bad. For this Sun observation:
- The metafits says `QUACKTIM = 0.5`, which it describes as "seconds of bad data after observation starts".
- In the archived MS the first 0.5 s time step is fully flagged, and its amplitude on short baselines is 2.7 times that of the steps after it. The last two steps (1 s) are fully flagged too, and their amplitude is 1.3 times higher (Figure B2.4b).
- We have not confirmed why these steps are bad. A likely reason at the start is that each tile's analogue beamformer switches to the new pointing as the observation begins, so the first step mixes data from before and after the switch.

P-AIRCARS is more cautious than the archive.
It flags 4 s at the start and 4 s at the end of the observation. When it selects the data (B3.1), it leaves out a further 0.5 s at each end, so about 9 s of the 291 s are not used (3 %).
This matters because the reset described below removes the archive's flags, including those on the bad time steps.
CASA calls this kind of flagging *quack* (`flagdata(mode='quack')`); the name is just CASA's term.
P-AIRCARS flags 4 s at each end of each observation (`quackmode='beg'` and `'endb'`).
With time steps of 0.5 s, that is `quack_timestamps = int(4 s / 0.5 s) = 8` time steps.
When it later selects the data to copy into new measurement sets, the function `get_timeranges` also leaves out quack + 1 = 9 time steps at each end (B3.1).

![B2.4b](../figures/quiet2015/dec4_walkthrough/B2_4_quack.svg)

*Figure B2.4b. The raw amplitude on the 10–100 m baselines at the start and at the end of the Sun observation, one point per 0.5 s time step.
Red squares: steps the archive flagged.
Orange: the 4 s that P-AIRCARS flags (quack).
Light orange: the extra 0.5 s that `get_timeranges` also leaves out.*

Code: `master_flow.py` 875–950, `pipeline/flagging.py` 156–191.

**The reset of flags and weights.**
Each visibility has a **weight**, which says how much it counts (A6).
Before any calibration, P-AIRCARS removes all flags in the Sun MS and sets all weights to 1.
It skips this only if the MS has a marker file called `.reset`.
For the Sun, this also removes the observatory's flags, which cover 15.4 % of the data: the 10 broken tiles (15.0 %) and the bad first and last time steps (0.5 %).
These tiles therefore take part in the whole self-calibration (B5–B7).
They are flagged again only for the final image (B8.3), and even then only partly.

The Cen A copy has a `.reset` file, so its flags are kept, including those on the four interference channels.
The pipeline changes its input file in place.
For that reason the pipeline run worked on a copy of the Sun MS, and the notebook does the same.

What the reset changes: our first run of the notebook did not do the reset, so the 10 broken tiles stayed flagged.
The self-calibrated Sun then had the same total flux, within 1 %.
But its **PSF**, the image the array makes of a single point source (A2), was larger (337″ against 310″), and its peak was 16 % higher.
Fewer tiles mean fewer long baselines and so a lower resolution, and a larger PSF puts more of the flux into one beam.

![B2.5](../figures/quiet2015/dec4_walkthrough/B2_5_reset.svg)

*Figure B2.5. The flags of the Sun MS before and after the reset.
Left, per tile: the 10 broken tiles were fully flagged (red), and every other tile was 8 % flagged, which are its baselines to those 10 tiles. After the reset nothing is flagged.
Right, per 0.5 s time step: 15.4 % was flagged before, with the bad first and last steps fully flagged; nothing is flagged after. The quack flags those steps again (B2.4).
Made by `scripts/dec4_walkthrough_figs3.py`, which uses the same code as the notebook (`walkthrough/wt_figs.py`).*

Code: `master_flow.py:954`, `casatasks.py:39`.

## B3. Flux scale from Cen A (paper §4.1.5)

*Notebook: B3.1–B3.7, the same steps as below.*

The raw data are in arbitrary units, and every tile changes the signal in its own way.
To correct this, the telescope first looks at a source whose brightness we know: a **calibrator**.
Here the calibrator is Centaurus A (Cen A), a bright radio galaxy, observed for 112 s right after the Sun (A6).

The idea is simple.
A sky model tells us what each baseline should have measured on Cen A (B3.3).
Comparing this with what was actually recorded gives a correction factor for every tile, every fine channel and each of the two feeds, X and Y.
These factors are complex numbers: they correct both the strength (amplitude) and the timing (phase) of the signal.
Later, the same factors are applied to the Sun, which puts the Sun's data in janskys.

The paper asks for a calibrator observed with the same receiver settings as the Sun.
That is not the case here: the receivers weakened the Sun's signal by 14 dB, but Cen A's by only 1 dB (A8).
P-AIRCARS accepts the calibrator anyway and corrects for the difference at the end (B3.6).

B3 ends with two calibration tables for each coarse channel:
- the **bandpass**: one complex correction factor per tile, fine channel and feed;
- the **cross-hand phase**: one phase per fine channel, the same for all tiles. It lines up the X and Y feeds with each other, which matters for polarisation.

Figure B3 shows the steps in order.

![B3](../figures/quiet2015/dec4_walkthrough/B3_0_overview.svg)

*Figure B3. The steps of B3, from the Cen A observation to the two tables applied to the Sun (a diagram).
The numbers are read from the files.
The percentages are the share of data flagged after each step, for channel 76 / channel 77, from the summaries P-AIRCARS wrote.*

### B3.1 Select the Cen A data used for calibration

P-AIRCARS does not use the whole Cen A observation.
It copies a part of it into a new, smaller measurement set, one for each coarse channel.
(The CASA task that does this is called `split`.)
Three things are left out or changed on the way:

- **The edge channels.** The outer fine channel on each side of a coarse channel is weak, because of the receiver's filters (A3).
  The 6 inner fine channels of each coarse channel are kept.
- **The start and the end.** P-AIRCARS leaves out 9 time steps at each end.
  It derives this number from the quack of B2.4: 4 s of data at 0.5 s per step gives 8 steps, plus one.
  But that 0.5 s is the Sun's time step.
  Cen A was recorded in 4 s steps, so 9 steps are 36 s.
  The Cen A observation lasted 112 s, of which the file holds 108 s (27 steps of 4 s).
  At both ends together, 72 of these 108 s are left out, and only 32 s remain, from 03:56:39 to 03:57:11 UT.
  This is probably not intended, but we have not asked the developers.
- **Averaging in time.** The 32 s that remain are averaged.
  P-AIRCARS asks for steps of 10 s.
  Since Cen A's steps are 4 s long, CASA combines them three at a time, which gives 3 steps of 12 s.

Finally, every visibility gets the same weight (1), and visibilities that are exactly zero are flagged, because a zero means that nothing was recorded.

Code: `do_target_split.py`, `casatasks.py:196`.

![B3.1](../figures/quiet2015/dec4_walkthrough/B3_1_split.svg)

*Figure B3.1. Which part of the Cen A observation is used.
(a) The whole observation. Each cell is one fine channel (rows) in one 4 s time step (columns).
The colour is the median amplitude over all baselines, in raw units, on a log scale.
The hatched cells were flagged before the pipeline started, because of interference.
Three of those channels (98.00, 98.16 and 98.96 MHz) are about ten times brighter than the others; the fourth (98.80 MHz) only slightly.
The coloured boxes are the data kept for coarse channel 76 (blue) and 77 (red): 6 fine channels and 9 time steps each.
The pale areas left and right are the 36 s left out at each end.
The dashed lines split the 9 kept steps into the 3 averaged ones.
(b, c) The two new measurement sets: 6 fine channels and 3 time steps of 12 s each.*

### B3.2 Mark bad Cen A data (flagging)

To **flag** a visibility is to mark it as bad, so that later steps ignore it.
Nothing is deleted: each visibility has a flag, which is either set or not (A6).
Bad data in the calibrator would spoil the correction factors of B3.4, so P-AIRCARS looks for bad data in five passes:

1. **Broken tiles.** The Cen A metafits lists 11 tiles that the observatory found broken. Their data are flagged.
2. **Zeros.** Visibilities that are exactly zero are flagged, because nothing was recorded there.
3. **Outliers.** For each baseline, CASA's `tfcrop` fits a smooth curve along time and another along frequency, and flags the points that lie far from it (more than 5 standard deviations). This catches short bursts of interference.
4. **Mostly bad becomes all bad.** If more than 80 % of a time step or of a fine channel is already flagged, CASA's `extend` flags the rest too, since it is probably also affected.
5. **Baselines the model cannot describe.** The sky model of Cen A (B3.3) is only valid for baselines between 112 m and 3000 m.
   Shorter baselines also see large, smooth emission, from the Milky Way and from Cen A's own outer lobes (Figure B3.7), which the model does not contain.
   P-AIRCARS converts the range into wavelengths, 36.3 to 972.8 λ, and flags all baselines outside it.

What we found when checking these passes against the data:
- **Pass 1 flags broken tiles only partly.**
  Each row of a measurement set holds one baseline, and the two tiles of that baseline are listed as ANTENNA1 and ANTENNA2 (A6).
  The code flags a broken tile only in the rows where it is ANTENNA1.
  Where it is ANTENNA2, its data stay in.
  So, depending on its place in the list, a broken tile ends up flagged on 11 % to 86 % of its baselines instead of 100 % (Figure B3.2a).
- **Tile015 is removed by pass 2.** It is not on the broken list, but 91 % of its data are exactly zero.
- **Pass 5 is undone right away.** It is carried out at the start of the next step (`basic_cal.py:702`), and the first bandpass round then removes all flags again (B3.4).
  This does no harm: the bandpass solver uses only the baselines between 36.3 and 972.8 λ anyway.
- **Channel 77 uses channel 76's limits.** The wavelength range is computed once, for channel 76.
  At 98.56 MHz this shifts the limits by 1.3 %, which does not matter here.

Code: `flows.py` 337–380, `pipeline/flagging.py`, `utils/flagging.py:123` (`flag_badants`), `basic_cal.py:702`.

![B3.2](../figures/quiet2015/dec4_walkthrough/B3_2_flag_cal.svg)

*Figure B3.2. What the flagging marks as bad in channel 76, read from the summary P-AIRCARS wrote after this step.
(a) The share of flagged data for each tile.
The 11 broken tiles (red) should be at 100 % but are not, because they are flagged only where they are ANTENNA1: Tile034 reaches 86 %, Tile166 only 11 %.
The other tiles lose 0.8 % for each broken tile listed before them (one baseline in 128), up to 9 %.
Tile015 (orange) is fully flagged because its data are zero.
(b) The same rule drawn for all baselines (worked out from the code, not read from the data).
(c) The lengths of all baselines, in wavelengths. 16 % of them, counting the autocorrelations, are shorter than 36.3 λ and so outside the model's range; none is longer than 972.8 λ.
(d) Where channel 76's 6.5 % of flagged data come from: 4.9 % broken tiles, 1.4 % zeros (all of them Tile015), 0.1 % the outlier passes.
In channel 77, 53 % of the data are flagged, mostly because three of its six fine channels (98.16, 98.80 and 98.96 MHz) were already flagged for interference.*

### B3.3 The sky model of Cen A

To compute correction factors, P-AIRCARS needs to know what each baseline should have measured.
This prediction is the **sky model** (A7).
P-AIRCARS does not simply take Cen A's brightness from a catalogue.
Instead, the program hyperdrive (A7) takes the 1000 brightest sources of the GLEAM-X catalogue in the field and computes the visibilities they would produce.
It does this as the tiles see the sky, that is, through the FEE model of the tile beam (A7), in steps of 160 kHz and 10 s.
hyperdrive writes the result into the MODEL_DATA column of the measurement set (A6).
The model therefore contains Cen A and all other bright sources, in all four correlations (XX, XY, YX, YY; A2), as the tiles actually see them.

There is one thing we have not checked.
hyperdrive is not told the start time of the cut-out data (B3.1).
It may therefore compute the model for the start of the whole observation (03:55:59) instead of the start of the cut-out (03:56:39).
This is not confirmed.

Code: `import_model.py:51`.

![B3.3](../figures/quiet2015/dec4_walkthrough/B3_3_model.svg)

*Figure B3.3. The sky model compared with the raw data.
(a, b) The amplitude of XX against baseline length, for one fine channel of each coarse channel.
Grey is the raw data (DATA), colour is the hyperdrive model (MODEL_DATA); all 3 time steps of 12 s are shown, flagged rows left out.
On baselines longer than 36.3 wavelengths the data follow the model, but at about half its value (the median of DATA/MODEL is 0.49 in channel 76 and 0.54 in channel 77), because the raw data are not yet in janskys.
On baselines shorter than 36.3 wavelengths the data rise above the model.
That this excess is emission from the Milky Way is not confirmed here.
(c) The model in the four correlations, as the median over baselines of 112–3000 m: XX about 370 Jy, YY about 430 Jy, XY and YX about 77 Jy.
The model is the sky as seen through the tile beam, which is why XX and YY differ and the cross-hand correlations XY and YX are not zero.
Whether the model is computed for the right start time (03:56:39) is not confirmed.*

### B3.4 Compute the bandpass, first round

The **bandpass** is the set of correction factors that depend on frequency: one complex gain per tile, fine channel and feed (A7).
P-AIRCARS computes ("solves") it by comparing the Cen A data with the model of B3.3, using only the baselines of 36.3–972.8 wavelengths, for which the model is valid (B3.2).
All 32 s of data are used together for one solution; in CASA's terms, the solution interval is infinite (`solint = inf`).
Two other settings matter:
- `solnorm = False`: the gains are not rescaled after solving, so they keep the flux scale of the model.
- `minsnr = 3`: a solution whose signal-to-noise ratio is below 3 is too uncertain and is flagged.

The resulting table is then applied to the data.
P-AIRCARS computes the **residual**, the corrected data minus the model, and looks for bad data in it with **rflag**.
rflag is a CASA flagger that flags points lying more than 6σ from the local scatter, where σ is the standard deviation of the nearby points.
CASA's `extend` (B3.2) then runs after it.

The only purpose of this first round is to find bad data.
But its flagging step first **removes all flags** in the measurement set and then flags only what rflag finds.
The flags set in B3.2 are lost, and so are the flags on the four interference channels that were set before the pipeline started (B3.1).
This is probably, but not confirmed, the reason why the 98.8 MHz channel is only 4 % flagged in the pipeline's Cen A data at the end, although it was 100 % flagged in the input.
The notebook plots the flags of each channel before and after this step.

Code: `basic_cal.py` 112–163 and 296–482, `pipeline/flagging.py:121`.

![B3.4](../figures/quiet2015/dec4_walkthrough/B3_4_bandpass1.svg)

*Figure B3.4. The first bandpass round and what it does to the flags.
(a) The amplitude of the round-1 bandpass for the X feed, one line per tile.
The black line is the median over tiles: 0.66–0.68 in channel 76 and 0.69–0.70 in channel 77.
The three channels that arrive flagged (98.16, 98.80 and 98.96 MHz) have no solution, because at the moment of this solve the input flags are still in place.
(b) The share of flagged data after each step, from the flag summaries the pipeline wrote.
After round 1 it drops, from 6.5 % to 1.6 % in channel 76 and from 53.2 % to 33.9 % in channel 77, because all flags are removed before rflag runs.
From then on, the 11 broken tiles are flagged at 1.6 %, like all the others.
(c) For each fine channel, the share flagged in the input compared with the share flagged at the end of the pipeline.
98.80 MHz is 100 % flagged in the input and 4.0 % at the end; 98.16 and 98.96 MHz end up flagged again (100 % and 99.4 %).
(d) The size of the residual, as the median of |CORRECTED − MODEL| / |MODEL| (XX, baselines of 112–3000 m, data from round 2): 0.28–0.31 in all good channels, but 1.25 at 98.80 MHz and 1.87 at 98.96 MHz.
So the interference at 98.80 MHz stays in the data.*

### B3.5 Compute the bandpass again, and the phase between the X and Y feeds

The bandpass is solved a second time, in the same way, starting again from the original data.
The first round changed only the flags; its table is not used.

Next, P-AIRCARS measures the **cross-hand phase**, Kcross (B1).
If the signals from the X and Y feeds travelled along identical paths, an unpolarised source would give XY and YX correlations equal to the model.
In practice, a small delay between the X and Y paths rotates the phase of XY and YX.
Kcross is that phase: one value per fine channel, the same for all tiles.
It is measured by comparing the XY and YX correlations with the model, which assumes that Cen A is unpolarised.
The leakage between the feeds (A5, A7) is not solved on Cen A.

**Why the cross-hand phase matters.**
The Stokes parameters U and V both come from XY and YX (A5): U from their real part, V from their imaginary part.
An uncorrected phase between X and Y turns part of U into V and part of V into U.
V, the circular polarisation, is what carries the information on the coronal magnetic field.
Without this correction, linear polarisation would show up as false circular polarisation, and the other way round.
Kcross does not change XX and YY, so it does not change Stokes I, and it plays no role in the flux ratio of the two frequencies (A9).

Code: `basic_cal.py`, `crossphasecal.py:168`.

![B3.5](../figures/quiet2015/dec4_walkthrough/B3_5_bandpass2_kcross.svg)

*Figure B3.5. The second bandpass round and the cross-hand phase.
(a, b) The round-2 bandpass, one line per tile: the amplitude (X feed solid, Y feed dashed) and the phase of the X feed.
It is flat across the good channels and scatters at 98.80 and 98.96 MHz.
Only Tile015 has no solution; the 11 tiles listed as broken in the metafits are solved like all the others.
(c) Kcross, one phase per fine channel, the same for all tiles: −2.2° to −4.0° in the good channels.
At 98.16 MHz, where there are no data, the table holds 0°; at 98.80 MHz it holds −21°; at 98.96 MHz it holds +119°, computed from the 0.7 % of data left there.
(d) The phase of XY and YX relative to the model, summed over all baselines of 36–973 wavelengths.
With only the bandpass applied (here, DATA divided by the round-2 gains), this phase equals the Kcross value.
With Kcross applied as well (the pipeline's CORRECTED_DATA), it is within 0.2° of zero in the good channels, and −5° and −19° at 98.80 and 98.96 MHz.
(e) Stokes I after calibration divided by the model, as the median for each baseline: 1.02 in the good channels, and 1.28 and 1.38 at 98.80 and 98.96 MHz.*

### B3.6 Join the two coarse channels and correct for the attenuation

Three things are done before the Cen A tables are applied to the Sun.

- The bandpass tables of channels 76 and 77 are put together into one set of 12 fine channels.
  This happens only in memory; on disk they remain two tables of 6 channels each.
  Every flagged entry is then filled in by **interpolation**: a straight line is drawn through its neighbours in frequency, and the value is read from that line.
  The last channel, 98.96 MHz, has 121 of its 128 tiles flagged.
  There is no channel above it, so its value is **extrapolated** from the two channels below it, and one of those (98.80 MHz) still contains interference.
- The cross-hand phase table has no flags, so nothing in it is filled in.
  98.16 MHz keeps 0° (no data), 98.80 MHz keeps −21°, and 98.96 MHz keeps +119° (computed from 0.7 % of the data).
  These values are applied to the Sun.
  What they do to the Sun's U and V is not confirmed.
  After that, all flags are cleared.
  A tile with no good data at all gets the gain 1.
- All gains are multiplied by 10^(−13/20) = 0.224.
  This corrects for the different receiver attenuation: 14 dB on the Sun against 1 dB on Cen A, so 13 dB more on the Sun (A8).
  Applying a table divides each visibility by the gains of its two tiles, so by 0.224² = 0.050.
  The Sun's data therefore go up by a factor of 19.95, which is exactly the 13 dB of extra attenuation.

What is applied to the Sun is the result of this step (`calibrator_1133236576_ch_<c>.bcal.att14.0`), together with the cross-hand phase table.

Code: `calibration.py:154` (`interpolate_bpass`) and `:1089` (`scale_bandpass`).

![B3.6](../figures/quiet2015/dec4_walkthrough/B3_6_join_att.svg)

*Figure B3.6. Joining the two tables, filling the gaps and correcting for the attenuation.
(a) The gains of a few tiles across the 12 fine channels.
Filled dots were solved in round 2; open circles were filled in afterwards.
At 98.16 MHz the value lies on a straight line between 97.68 and 98.32 MHz, across the gap between the two coarse channels.
At 98.96 MHz, the last channel, the value comes from extending the line through 98.64 and 98.80 MHz, which gives values from 0.17 to 1.5 for these tiles.
(b) The number of entries filled in for each channel: all 128 tiles at 98.16 MHz, 121 at 98.96 MHz, and Tile015 in every channel, where it gets the gain 1.
(c) The gain after this step divided by the gain before, for every entry of both tables: 0.22387 everywhere, which is 10^(−13/20).
(d) The median gain over tiles: 0.70 before and 0.157 after.
(e) Arithmetic only, no data: dividing by two gains of 0.224 multiplies the Sun's visibilities by 19.95, which is the 13 dB of extra attenuation.*

### B3.7 Check: an image of Cen A (not a pipeline step)

*Notebook: B3.7.*

P-AIRCARS never makes an image of the calibrator.
We made one ourselves, to see whether the Cen A calibration makes sense.
We used the calibrated data of the two cut-out measurement sets (the CORRECTED_DATA column after B3.5, 32 s) and made images with wsclean in three ways:
- from all baselines;
- only from the baselines for which the model is valid, 36–973 wavelengths (112–3000 m, B3.2);
- from the GLEAM-X model itself (MODEL_DATA), on the same baselines.

The images are in Stokes I.
They use Briggs weighting with robustness 0, a standard setting for how much weight the many short baselines get compared with the few long ones.
Each image has 1600 × 1600 pixels of 1′, so it is 27° across.
It is cleaned (A2) down to 3σ, where σ is the noise of the image.
It is not corrected for the primary beam (A7), so the fluxes are as the tiles see them.

The images show three things.
- On the baselines the model is valid for, the data match the model.
  The flux within 5° of Cen A is 8 % above the model at 97.28 MHz (687 against 635 Jy) and 3 % above it at 98.56 MHz (667 against 651 Jy).
  The peaks are 325 and 330 Jy/beam, against 334 Jy/beam in the model.
- With all baselines, the large outer lobes of Cen A appear, an S-shape about 8° long, and the flux within 5° rises to about 3040 and 3090 Jy.
  Only the short baselines see this extended emission, and the model leaves it out.
  That is why the calibration uses only the baselines of 112–3000 m.
- The residual after cleaning looks like noise: 0.52 Jy/beam at 97.28 MHz, and 1.14 Jy/beam at 98.56 MHz, the channel with the interference.

![B3.7](../figures/quiet2015/dec4_walkthrough/B3_7_cena_image.svg)

*Figure B3.7. Cen A on 4 December 2015, 03:56:39–03:57:11 UT, imaged with wsclean from the pipeline's calibrated calibrator data (a check made for this document, not part of the pipeline).
The two rows are 97.28 and 98.56 MHz.
The columns are: the whole 27° field from all baselines; a zoom to ±5° from all baselines; the same zoom from the baselines of 36–973 wavelengths only; the GLEAM-X model on the same baselines; and the residual of the 36–973 wavelength image (colour scale ±8σ).
The first four columns share one colour scale, in Jy/beam, not corrected for the primary beam.
The ellipse at lower left is the restoring beam (the smooth version of the PSF used to draw the image, A2), about 5.4′ × 7.8′.
Made by `scripts/dec4_walkthrough_figs_cena.py`.*

## B4. Choose the Sun data used for self-calibration (paper §4.1.2, §4.1.3)

*Notebook: B4.1–B4.2.*

**What the paper does.**
The paper first picks a **reference time and frequency**: the time step and channel whose dirty image (A2) has the highest dynamic range, that is, the highest ratio of peak to noise (A2).
The gains are solved there first.
For the bandpass and polarisation steps it picks a moment when the Sun is quiet, with a brightness temperature T_B (A4) between 10⁵ and 10⁶ K.

**What the code we ran does.**
It does not search for a reference time or frequency.
Each pair of coarse channels is calibrated on its own.
The self-calibration also does not use all of the data, but only five **snapshots**.
A snapshot is a single 0.5 s time step; the five are spread over the whole observation, one per minute.
On 4 December the Sun is quiet throughout, so every snapshot meets the paper's quiet-Sun condition.

### B4.1 Take five snapshots, one per minute

After the start and end of the scan have been removed (the quack, B2.4), P-AIRCARS takes one 0.5 s time step every 60 s, up to 240 s.
60 s is also the solution interval of the self-calibration (B5), the time over which one set of gains is solved (A7).
The snapshots are at 03:50:05.75, 03:51:05.75, 03:52:05.75, 03:53:05.75 and 03:54:05.75 UT.
Each solution interval therefore contains exactly one snapshot.

Then the **phase centre** is moved to the Sun.
The phase centre is the direction in the sky to which the visibilities are referred; it becomes the centre of the image.
In the raw Sun measurement set, the phase centre is the one given in the metafits as RAPHASE/DECPHASE (RA 249.284°, Dec −22.151°).
This is not the direction in which the tiles were pointed (RA 247.20°, Dec −19.86°), which is 3° away.
It is close to the Sun, but 34′ west of the Sun's position as computed with the astropy library (RA 249.896°, same Dec).
Why the RA differs is not confirmed.
P-AIRCARS moves the phase centre to the Sun's position at the middle of the data, computed with astropy.

Code: `do_target_split.py`, `ms_metadata.py:66` (`get_timeranges`), `move_to_sun`.

![B4.1](../figures/quiet2015/dec4_walkthrough/B4_1_snapshots.svg)

*Figure B4.1. Which data the self-calibration uses, and where the image centre is.
Left: the Sun's raw signal through the observation, one grey point per 0.5 s time step (582 steps, 03:50:01.25–03:54:51.75 UT).
The quack removes the first and last 9 steps (red).
After that, the self-calibration takes one 0.5 s step every 60 s: the five circled snapshots, from 03:50:05.75 to 03:54:05.75.
Each 60 s solution interval for the gains (green) holds one snapshot; the edges of the intervals are drawn schematically.
Right: the positions of the phase centres, in degrees from the new centre (east to the left).
In the raw measurement set the phase centre is at RA 249.284°, Dec −22.151° (the metafits RAPHASE/DECPHASE; the field is called "Sun").
P-AIRCARS moves it to the Sun's position from astropy at the middle snapshot, RA 249.896°, Dec −22.151°.
That is 34′ to the east, more than the Sun's radius (16.2′).
The tiles were pointed elsewhere, at RA 247.20°, Dec −19.86° (green triangle).*

### B4.2 Apply the Cen A tables to the Sun

The bandpass with the attenuation correction (B3.6) and the cross-hand phase (B3.5) are applied to the Sun's data with the CASA task `applycal`.
The data are now in janskys, on the GLEAM-X flux scale that Cen A carried over.

P-AIRCARS also has a second way to set the flux scale, from a reference bandpass of the MWA.
It skips this when the data have already been calibrated on a calibrator, as here.
The Cen A tables are therefore the only absolute flux reference in this run.

Code: `do_apply_basiccal.py:171`, `do_selfcal.py:226`.

![B4.2](../figures/quiet2015/dec4_walkthrough/B4_2_apply_cenA.svg)

*Figure B4.2. The five Sun snapshots before and after applying the Cen A tables.
Left: Stokes I on the short baselines (10–30 wavelengths), raw, in correlator units: about 510–580 in each fine channel.
Middle: the same baselines after the Cen A bandpass with the attenuation factor and the cross-hand phase: about 24 kJy at both frequencies, an increase by a factor of 46 (97.28 MHz) and 43 (98.56 MHz).
The last fine channel, 98.96 MHz, comes out at 18.9 kJy, 23 % below its neighbours.
It has no Cen A solution of its own, because it is flagged for interference (A9); the value filled in for it (B3.6) is 33 % above its neighbours (X feed, median over tiles).
Right: every visibility of one snapshot at 97.28 MHz against baseline length.
The calibrated median (black) has the same shape as the raw median multiplied by 46 (dashed).
But the spread between baselines of the same length is smaller after calibration (shaded) than before (dotted): the calibration has removed part of the differences between tiles.*

## B5. Correct the gains on the Sun itself (intensity self-calibration; paper §3 step 1, §4.1.4, §6.1)

*Notebook: B5.1–B5.3. The schedule (B5.4) is printed in B5.1.*

**Self-calibration** (A7) improves the gains by using the Sun itself as the model, round by round.
"Intensity" means that this step uses only the total intensity, Stokes I (A5), and treats the X and Y feeds separately, with one gain each.
It finds G (B1): how each tile's gain drifts during the observation.
There are 10 rounds per coarse channel.

At the end of this step, in the pipeline run, the ratio of the fluxes at the two frequencies is 0.99.

### B5.1 Imaging settings

The data calibrated on Cen A are copied into a new measurement set, so that its DATA column now holds them.

Each round makes an image with the settings below.
The pixel size is set to one third of the width of the PSF, the image of a point source (A2).
wsclean cleans with several "scales" (multiscale cleaning): besides single pixels, it can take round blobs of a few given sizes into the model, which suits an extended source like the Sun.
The scale bias says how strongly it prefers the large blobs.

| Setting | 97.28 MHz | 98.56 MHz |
| --- | --- | --- |
| Pixel size (one third of the PSF) | 88.3″ | 87.1″ |
| Image size | 224 × 224 pixels | 224 × 224 pixels |
| Multiscale blob sizes (pixels) | 0, 3, 9, 13 | 0, 3, 9, 14 |
| Scale bias (preference for large blobs) | 0.6 | 0.6 |
| Baselines used for solving | 10–972.8 wavelengths | 10–985.6 wavelengths |

The shortest baselines are left out, because they see the large-scale glow of the Milky Way.
The paper's default cut is 3 wavelengths (§6.1); this run uses 10 wavelengths.

![B5.1](../figures/quiet2015/dec4_walkthrough/B5_1_imaging.svg)

*Figure B5.1. The imaging settings of the intensity self-calibration, at 97.28 MHz.
Left: all baselines of one snapshot, after the Cen A tables.
The gains are solved on the baselines of 10–972.8 wavelengths (white), which keeps 96.8 % of the 8128 baselines.
Below 10 wavelengths (red band on the left) the large-scale glow of the Milky Way would enter; wsclean also leaves these baselines out of the image (`-minuv-l 10`).
Middle: the whole image, 224 × 224 pixels of 88.3″, 5.49° across; the Sun fills only the centre.
Right: a zoom of 40 × 40 pixels.
The restoring beam (the PSF) is 5.2′ × 4.7′, about three pixels.
In cyan, the multiscale sizes from the wsclean command, 0 (a single pixel), 3, 9 and 13 pixels, drawn as circles that many pixels across.
How wsclean turns a scale into the width of a blob is not confirmed.
At 98.56 MHz the pixel is 87.1″ and the largest scale is 14 pixels.*

### B5.2 Starting model and position of the Sun (paper §4.1.4)

Self-calibration cannot tell where the source should be in the sky (A7): the gains can shift the whole image.
The paper fixes the position at the end, by aligning the radio disc with the optical Sun.
It takes the region of the image brighter than 20σ, finds its centre, and shifts that centre to the phase centre.

The code we ran does it differently: it starts from a model.
The model is a round Gaussian blob at the phase centre (the Sun's optical position), as wide as the radio Sun.
Its flux comes from a formula for the quiet Sun's flux as a function of frequency; here it is about 28 kJy.
A phase-only solve (A7) on the short baselines (below 100 wavelengths) shifts the data so that they match this model.
This only serves to place the first image and the **mask**; the first round then solves the gains again from scratch.

The mask is the region in which cleaning is allowed: a circle of 50′ radius around the brightest point of the first dirty image.
Cleaning is not allowed outside it, so noise far from the Sun does not enter the model.

Code: `selfcal_utils.py:199`, `:251`, `image_utils.py:19`.

![B5.2](../figures/quiet2015/dec4_walkthrough/B5_2_start_model.svg)

*Figure B5.2. The starting model, the mask, and the position of the Sun.
Left: the starting model compared with the data after the Cen A tables.
The model is a round Gaussian at the phase centre: 28.0 kJy and 40.9′ wide at 97.28 MHz, 28.9 kJy and 40.8′ wide at 98.56 MHz (from the code's formulas, `selfcal_utils.py:194`, `imaging.py:34`).
The data reach about 25 kJy on the shortest baselines, 10 % below the model.
Between 50 and 90 wavelengths the data stay above the model, so the radio Sun has more small-scale structure than this Gaussian.
The first, phase-only solve uses only the baselines below 100 wavelengths (dotted line).
Middle and right: the image of round 0 with the clean mask (green), a circle of 50′ around the brightest pixel of a dirty image.
The centre of the mask is 7.5′ (97.28 MHz) and 9.7′ (98.56 MHz) from the phase centre, which is the centre of the optical Sun.
The white diamond shows what the paper's method would measure here: the centre of the region above 20σ in the image of round 9, 1.7′ and 2.4′ from the optical centre.
The code does not use this; it is only a check.*

### B5.3 What happens in one round

Each round goes through the following eight steps.

1. The model is cleared, unless this round continues the cleaning of the previous one (wsclean option `-continue`).
2. **wsclean** makes an image from CORRECTED_DATA and cleans it inside the mask, down to the round's threshold (5, 4 or 3σ).
   It writes the clean model (A2) into MODEL_DATA.
   In the phase-only rounds, the model may not contain negative components (`-no-negative`).
3. From round 5 on, after the imaging, the flags added in step 8 of the previous round are removed again.
   So those flags are used for the image, but not for solving the gains.
4. The CASA task **gaincal** solves the gains against the model, one solution per 60 s, that is, one per snapshot.
   It always starts from DATA, so the table of each round stands on its own; the tables of successive rounds are not multiplied together.
5. **rflag** (B3.4) flags outliers in the gain table, here at 5σ.
   Then the gains of each feed are **divided by their median amplitude**.
   This keeps the flux scale set by Cen A: self-calibration may change the shape of the image, but not its total flux.
6. In the amplitude-and-phase rounds, the bandpass is solved as well (B6).
7. The CASA task **applycal** applies the tables and writes the corrected data into CORRECTED_DATA; visibilities that are exactly zero are flagged.
8. From round 4 on, the flags are saved, and then the residual (data minus clean model) is searched for bad data in the uv plane (A2).
   The baselines are grouped into bins by length.
   Within each bin, time step, channel and correlation, the points far from the typical value are flagged.
   "Far" is measured in units of the **MAD**, the median absolute deviation: the median distance of the points from their median, a measure of scatter that a few outliers do not inflate.
   The flagger runs three times, at 10, 7 and 5 MAD.

In our first version of the notebook, the flags were removed *before* the imaging (step 3 before step 2).
Channel 77 then came out at 28.1 kJy from round 5 on, against the pipeline's 25.4 kJy.
With the order given above, the notebook matches the code.

Code: `do_selfcal.py:73`, `selfcal_utils.py:1239` (`selfcal_round`), `:1667`, `:1820`, `:154`, `:2095`.

![B5.3](../figures/quiet2015/dec4_walkthrough/B5_3_one_round.svg)

*Figure B5.3. One round of the intensity self-calibration.
Left: the eight steps of one round (a diagram, no data).
Middle top, step 4: every round solves its gain table again from DATA, and yet the phases settle.
The panel shows how far the phases of each round are from those of round 9, as the median and the 90th percentile over tiles and snapshots.
At 97.28 MHz the median is below 2° from the start; at 98.56 MHz it falls from 5.4° in round 0 to below 1° by round 6.
Middle bottom, step 5: after the division by the median, the gain amplitudes of each feed in round 9 have a median of 1.000.
Right, step 8: the residual (data minus clean model, XX) of every visibility at 98.56 MHz after round 4.
The red points are those the uv-plane flagger removed in that round, 6.7 % of the XX visibilities.
Some of the flagged residuals reach 10⁵–10⁶ Jy, far above the Sun's 25 kJy; why is not confirmed.
The box gives the share of flagged self-calibration data after each round.
It jumps at round 4 from 1.5 % to 2.2 % (97.28 MHz) and to 5.2 % (98.56 MHz), and then stays there, because the new flags of each round are removed before the next solve (step 3).*

### B5.4 The order of the rounds (paper §6.1)

The pipeline decides, from the dynamic range of each image, when to change from phase-only to amplitude-and-phase rounds and when to lower the clean threshold.
The notebook does not repeat this decision.
It replays the order of rounds that the pipeline wrote in its log, so that both do the same rounds.

| Rounds | Solve | Clean threshold | uv-plane flagging (step 8) | Flags removed again (step 3) |
| --- | --- | --- | --- | --- |
| 0–3 | phase only | 5σ | no | no |
| 4 | amplitude and phase | 4σ | yes | no |
| 5–6 | amplitude and phase | 4σ | yes | yes |
| 7–9 | amplitude and phase | 3σ | yes | yes |

In the paper (Table 1), the threshold starts at 9–11σ and ends at 6–7.9σ, depending on two user settings for quality and robustness.
The code we ran goes from 5σ down to 3σ.
Whether the paper and the code measure σ in the same way is not confirmed.

The tables of round 9, one gain table and one bandpass table per coarse channel, are the ones applied before the final image (B8).
The gain tables in the pipeline's output match round 9 exactly.
The bandpass tables match round 9 wherever round 9 kept a solution, but they carry no flags.
The entries that round 9 flagged, 20 % at 97.28 MHz and 46 % at 98.56 MHz, are filled in, and 15 % of all entries are exactly 1.
How they are filled in is not confirmed.

Code: `do_selfcal.py` 418–776.

![B5.4](../figures/quiet2015/dec4_walkthrough/B5_4_schedule.svg)

*Figure B5.4. The order of the rounds and how the image improves.
Top: the order of rounds as written in the pipeline's log; it is the same for both coarse channels.
wsclean continues the previous cleaning (`-continue`) in rounds 4, 6, 7 and 8, but not in 5 and 9.
Middle: the dynamic range the pipeline logged after each round.
At 97.28 MHz it rises from 151 to 211 during the phase-only rounds, reaches 228 in round 7, and ends at 222.
At 98.56 MHz it stays below 100 until round 4 and jumps to 169 in round 5, the first round in which the uv-plane flags are removed again before the solve.
After round 3 the pipeline wrote "Dynamic range converged. Changing calmode to 'ap'", and after round 6 it lowered the threshold to 3σ.
Bottom: the flux within 2 R☉ in the image of each round.
At 97.28 MHz it moves from 25.7 to 25.4 kJy; at 98.56 MHz it drops from 27.4 to 25.5 kJy in round 5 and ends at 25.2 kJy.
The images themselves are in Figure A7b.*

## B6. Correct the bandpass on the Sun itself (bandpass self-calibration; paper §3 step 2)

*Notebook: inside B5.3, in the amplitude-and-phase rounds.*

The bandpass found on Cen A can be improved using the Sun.
The paper assumes that the Sun's total flux is the same across the 1.28 MHz of one coarse channel, and on that basis solves the bandpass B (B1).

In the code we ran, this happens inside the intensity self-calibration, in every amplitude-and-phase round (rounds 4–9, step 6 of B5.3).
After the gains, a bandpass is solved against the same model, over all snapshots together (`solint = inf`), with `solnorm = True`.
`solnorm` rescales the bandpass so that its mean amplitude is 1.
The bandpass is then flagged and divided by its median amplitude, like the gains.
The intention is that the total flux of the channel stays the same, and only the variation across its 6 fine channels changes.

The data show that this is not exact, because the normalisation by the median keeps the median gain at 1, not the flux.
At 97.28 MHz, the flux on short baselines drops by 2.7 % from round 3 to round 8 (24.0 → 23.4 kJy), in all six channels alike.
At 98.56 MHz, the flux in the image drops from 27.4 to 25.5 kJy in round 5, and the 98.96 MHz channel drops from 20.3 to 16.1 kJy.
At 98.80 and 98.96 MHz only 12 and 4 tiles have a bandpass solution, so the median there rests on very few tiles (Figure B6).

![B6](../figures/quiet2015/dec4_walkthrough/B6_bandpass_selfcal.svg)

*Figure B6. The bandpass solved on the Sun, and what it does to the Sun's flux.
Left and middle: the bandpass of round 9, one thin line per tile; the thick lines are the median of each feed.
The dotted lines are the medians of rounds 4–8, almost the same as round 9.
At 97.28 MHz the bandpass is flat to within 1 %, because the Cen A bandpass had already removed the variation across frequency.
At 98.56 MHz only 12 and 4 tiles have a solution at 98.80 and 98.96 MHz (numbers at the bottom), against about 100 in the other channels; 46 % of the table is flagged.
There the medians of X and Y move apart, to 0.93 and 1.04.
Right: what this does to the Sun's data on short baselines (10–30 wavelengths), after round 3 (phase only, no bandpass yet; dashed) and after round 8 (solid).
At 97.28 MHz the six channels stay level with each other, but all drop by 2–3 %, from about 24.0 to 23.4 kJy.
At 98.56 MHz the four good channels stay at 24.3 kJy, while 98.96 MHz falls from 20.3 to 16.1 kJy.
The gain tables of this step are shown in Figure A7 (right).*

## B7. Polarisation self-calibration: removing the leakage with the help of the quiet Sun (paper §3 step 3)

*Notebook: B7.1 steps 1–4 of one round, B7.2 steps 5–8, B7.3 an experiment, B7.4 rounds 1–7.*

This step aims to make the Stokes images Q, U and V correct.
Stokes I is the total intensity, Q and U measure linear polarisation, and V measures circular polarisation (A5).
Of the factors of the Jones matrix (B1), two that matter for polarisation are already taken care of.
The cross-hand phase Kcross, the phase difference between the X and Y signal paths, was measured on Cen A (B3.5).
The primary beam E, the sensitivity of a tile across the sky, is known from the FEE model (A7).
What remains is D.
D contains the **leakage**, by which part of Stokes I shows up as false Q, U or V (A5), and the other errors of the beam model.

The paper finds D with a self-calibration, that is, a calibration that uses the Sun itself instead of a calibrator (A7).
It relies on two known properties of the quiet Sun:
- it has almost no linear polarisation;
- its circular polarisation is small.

This is the step that makes 98.56 MHz brighter than 97.28 MHz (A9).
In the pipeline run, the ratio of the Sun's flux at the two frequencies is 0.99 in the image of polarisation round 0.
It jumps to 1.26 in round 1 and is 1.27 at the end.

Code: `do_selfcal.py:788`, `selfcal_utils.py`, `calibration.py:977`.

### B7.1 One round of polarisation self-calibration

The data after the intensity self-calibration (B5) are copied into a new measurement set (MS), the file format that holds the visibilities (A6).
The polarisation self-calibration then runs in rounds.
Each round takes the data as they are, makes images from them, uses the quiet Sun to build a model with almost no polarisation, and solves for a table of corrections.
Each round has nine steps:

1. **Make images.** wsclean images Stokes I, Q, U and V and cleans them down to 3σ.
   Cleaning builds a model of the sky from components, the clean model, and σ is the noise level of the image (A2).
2. **Correct for the primary beam (E).** The image and the clean model are corrected for the primary beam, with the FEE model.
3. **Measure the leakage.**
   The step looks at the solar disc: at the pixels where I is above 10σ and the brightness temperature T_B is at most 1 MK (A4).
   There it takes the medians of Q/I, U/I and V/I.
   Because the quiet Sun should be almost unpolarised, these medians are taken to be leakage from I.
4. **Remove the leakage.** The leakage is subtracted from Q, U and V, both in the image and in the clean model.
   Stokes I is not changed.
   Model components in Q, U and V that are below the noise are set to zero, so the model is almost pure Stokes I.
5. **Compute the model visibilities.** The beam is put back into the model, and wsclean computes the visibilities this model would produce (option `-predict`).
   This fills the column MODEL_DATA (A6) in all four correlations, XX, XY, YX and YY.
6. **Solve for D.** QuartiCal (A7) solves for a full Jones matrix D for each tile: a 2 × 2 complex matrix per 240 s and per fine channel, using the baselines of 30.8–3000 m.
   The paper means D to be a small correction of the beam.
   A full Jones matrix, however, also contains the amplitude and the phase of each feed, so in effect this step makes a complete new gain solution.
7. **Flag bad solutions.** Solutions more than 10σ above the median are replaced by the identity matrix, the matrix that makes no correction.
8. **Normalise the table**, so that on average the corrections change nothing (Kansabanik et al. 2022, eq. 21).
   B7.2 explains what this does.
9. **Apply the table.** QuartiCal applies it and writes the result into CORRECTED_DATA, the column of calibrated data (A6).

After rounds 1–2 the solutions for the individual tiles settle.
The pipeline then copies CORRECTED_DATA into DATA.
In rounds 3–7 it solves one Jones matrix shared by all tiles (`D.solve_per = array`).
The final table is the round-1 table, with one matrix per tile, multiplied by the round-7 table, with one matrix for all tiles.

This is not confirmed by a test: it appears that the round-2 table of the individual tiles is the one applied to the data, but the round-1 table is the one kept for the final image.

Code: `selfcal_utils.py:344` (`calc_leakage`), `:455` (`correct_leakage`), `flag_quartical_table`, `quartical_matrix_normalize`.

![B7.1](../figures/quiet2015/dec4_walkthrough/B7_1_round_flow.svg)

*Figure B7.1a. The nine steps of one round of polarisation self-calibration.
This is a diagram; it shows no data.
Blue boxes are imaging steps, orange boxes use the assumption that the quiet Sun is almost unpolarised, red boxes make the table of corrections, and the green box applies it.
In round 0 of this run the measured leakage was Q/I −2.0 %, U/I +2.3 % and V/I +0.9 % at 97.28 MHz, and +0.9 %, +1.8 % and +0.7 % at 98.56 MHz.*

![B7.1](../figures/quiet2015/dec4_walkthrough/B7_1_round0_leakage.svg)

*Figure B7.1b. Steps 1–3 of polarisation round 0, from the round-0 wsclean images the pipeline kept.
Left: Stokes I, Q, U and V of the five snapshots, before any correction for the beam or the leakage.
The black contour marks the pixels used to measure the leakage: I at least 10σ and T_B at most 1 MK (about 1210 pixels at each frequency).
Right: the ratios Q/I, U/I and V/I of each of those pixels.
Measured on these images, the medians are +2.3 %, +1.9 % and −0.8 % at 97.28 MHz, and −0.7 %, +1.5 % and −0.7 % at 98.56 MHz.
The pipeline measures them after dividing out the beam (dashed lines), and gets −2.0 %, +2.3 % and +0.9 %, and +0.9 %, +1.8 % and +0.7 %.
The difference, up to 4 % and for Q even of opposite sign, is the beam's own conversion of I into Q.
That is why the beam is divided out first.*

### B7.2 Why the normalisation makes the image brighter

A gain is the complex number by which a tile changes the amplitude and phase of its signal (A7).
Self-calibration cannot tell a brighter Sun from larger gains, so the overall scale of the solution has to be fixed in some other way.
The intensity self-calibration does this by dividing the gains by their median amplitude (B5.3, step 5).
The normalisation in the polarisation step does something different.
It finds the one 2 × 2 matrix A that, multiplied onto the Jones matrix gᵢ of every tile i, brings them all as close as possible to the identity matrix 𝟙, the matrix that makes no correction:

```latex
A = \arg\min_A \sum_i \left\| g_i A - \mathbb{1} \right\|^2
```

In words: A is the matrix for which the sum, over all tiles, of the squared differences between gᵢA and the identity is smallest.
This makes the *average* Jones matrix equal to the identity, in the least-squares sense.
It does not make the *typical* gain amplitude equal to 1.
To see why, take one number per tile instead of a matrix.
The formula then becomes A = mean(g*) / mean(|g|²), where g* is the complex conjugate of g.
When the gains scatter in amplitude or in phase, mean(|g|²) is larger than |mean(g)|².
The normalised amplitudes then come out below 1 on average.

Applying the gains divides each visibility by the gains of its two tiles.
A typical |g| below 1 therefore raises the flux, by about 1/|g|².
The table gives the numbers of round 0.

|  | 97.28 MHz | 98.56 MHz |
| --- | --- | --- |
| Median \|g\| after normalisation | 0.955 | 0.885 (XX) |
| Spread of \|g\| (XX), 5 % to 95 % |  | 0.33 to 1.22 |
| Flux change when applied, round 0 | ×1.09 | ×1.22 (XX), ×1.11 (YY) |

The later rounds keep the flux at this higher level.
Each round builds its model from the image of the data that are already brighter, so the solve has no reason to bring the flux back down.

We have not found out why the gains at 98.56 MHz scatter so much more than those at 97.28 MHz.

![B7.2](../figures/quiet2015/dec4_walkthrough/B7_2_normalisation.svg)

*Figure B7.2. The round-0 polarisation table as the pipeline kept it, after the solve, the flagging and the normalisation.
(a) The gains of the X feed of every tile and fine channel, drawn in the complex plane.
At 98.56 MHz they scatter much more in amplitude and phase than at 97.28 MHz.
The normalisation makes mean g close to mean |g|² (0.795 and 0.784 at 98.56 MHz; 0.932 and 0.921 at 97.28 MHz); it does not make |g| close to 1.
(b) The amplitudes after the normalisation: the median of |g_xx| is 0.955 and of |g_yy| 0.958 at 97.28 MHz, and 0.885 and 0.949 at 98.56 MHz.
At 98.56 MHz, 90 % of the values of |g_xx| lie between 0.33 and 1.22.
(c) Applying the table multiplies the visibilities of each baseline by 1/(|gᵢ||gⱼ|).
The median factor is ×1.09 for XX and YY at 97.28 MHz, and ×1.22 (XX) and ×1.11 (YY) at 98.56 MHz.*

### B7.3 What the notebook does here: round 0, and an experiment

The notebook redoes polarisation round 0 in full (notebook B7.1 and B7.2).
It keeps the QuartiCal table at three stages, after the solve, after the flagging and after the normalisation, and shows the distribution of |g| at each stage.
It then applies the table and measures how much the flux changes on short baselines.

It also does an experiment that is not part of P-AIRCARS.
It applies the same table after dividing each feed's gains by their median amplitude, as the intensity self-calibration does.
If the normalisation is the cause of the brightening, the flux should then stay where it was.

![B7.3](../figures/quiet2015/dec4_walkthrough/B7_3_experiment.svg)

*Figure B7.3. The experiment, predicted from the pipeline's round-0 table.
Coloured bars: the change in flux that the table causes as P-AIRCARS normalised it (×1.09, ×1.09, ×1.22, ×1.11).
Grey bars: the change caused by the same table after each feed's gains are divided by their median amplitude (×1.00, ×1.00, ×0.96, ×1.00).
These are medians of 1/(|gᵢ||gⱼ|) computed from the table, not a measured flux.
This is not confirmed yet: the notebook's step that applies the table and measures the flux on baselines of 10–100 m has not been run on this Mac.*

### B7.4 Rounds 1–7

The notebook does not redo rounds 1–7.
It shows them from the products the pipeline kept: the Stokes I flux and the measured leakage of each round.

![B7.4](../figures/quiet2015/dec4_walkthrough/B7_4_rounds.svg)

*Figure B7.4. Polarisation rounds 0–7, from the images, leakages and tables the pipeline kept.
(a) The image of round r shows the data calibrated by rounds 0 to r−1.
Between the round-0 and the round-1 image, the flux goes from 25.34 to 27.80 kJy at 97.28 MHz and from 25.16 to 35.04 kJy at 98.56 MHz, and then stays there (27.23 and 34.58 kJy in round 7).
The ratio of the two frequencies goes from 0.99 to 1.26, and is 1.27 in round 7.
(b) At 98.56 MHz the measured Q leakage jumps from +0.9 % in round 0 to −17.0 % in round 1; from round 4 on, all leakages are near 0.
(c) The median gain amplitude of the table kept from each round.
Rounds 3–6 hold one matrix shared by all tiles.
The round-7 table is exactly the round-1 table of the individual tiles multiplied by the round-7 matrix shared by all tiles (they agree to 10⁻¹⁵).
It is the table that is copied to out/…/caltables.*

## B8. Make the final image (paper §4.2, §6.2)

*Notebook: B8.1–B8.6, the same steps as below.*

All the calibration tables found so far are applied to the whole Sun observation, averaged to 2 s.
Then one image covering 10 s is made for each coarse channel.
It is made at the time of the AIA 193 Å image, 03:52:26.5–03:52:36.5 UT.
AIA is the ultraviolet imager on NASA's Solar Dynamics Observatory, and its 193 Å images show the corona for comparison.

The paper first makes a shallow image, cleaned only down to 10σ, and checks its dynamic range, the peak of the image divided by its noise σ (A2).
If the dynamic range is much lower than during calibration, the paper calibrates once more before making the deep image.
The notebook reproduces the single wsclean command that the pipeline logged for this image.

### B8.1 Cut out the data for the final image

The pipeline takes the whole observation after the quack, from 03:50:05 to 03:54:47.
(The quack is the flagging of a fixed time at each end of the observation, here 4 s; B2.4.)
These data are copied into a new measurement set and changed in three ways:
- they are averaged to 2 s;
- they keep the same 6 fine channels per coarse channel as before;
- their phase centre is moved to the Sun. The phase centre is the sky direction the visibilities are referred to, and it becomes the centre of the image (B4.1).

The pipeline cuts long observations into pieces of at most 240 s.
This one is 282 s long, and int(282 / 240) = 1, so it stays in one piece.

Code: `do_target_split.py`.

![B8.1](../figures/quiet2015/dec4_walkthrough/B8_1_cut.svg)

*Figure B8.1. (a) The amplitude on baselines of 10–100 m in the raw Sun MS, one point per 0.5 s step (582 steps, 03:50:01.25–03:54:51.75 UT).
The black line is the same averaged to 2 s, as the pipeline does: 03:50:05–03:54:47 UT, 141 steps.
Orange: the ends that are left out. Green: the 10 s of the final image.
The 282 s are shorter than 2 × 240 s, so they stay in one piece.
(b) The phase centre moves by 0.57°, from the phase centre of the raw MS (the metafits RAPHASE, RA 249.284°) to the Sun (RA 249.896°, Dec −22.151°).*

### B8.2 Apply the calibration

Three sets of tables are applied to the cut-out data, one after the other:

1. The Cen A bandpass, scaled by the attenuation factor (B3.6), and the cross-hand phase (B3.5) are applied first.
   The result is copied into a new MS, so its DATA column now holds data calibrated with Cen A.
2. The round-9 tables of the intensity self-calibration (B5) are applied next: the gains (G) and the bandpass (B).
   The gains exist once per minute, at the snapshots.
   For the time steps in between, they are interpolated along a straight line.
3. Finally, QuartiCal applies the final polarisation table (D) and writes the result into CORRECTED_DATA.

The notebook differs from the pipeline in two points.
In step 2 it uses its own round-9 tables.
In step 3 it uses the pipeline's final polarisation table, because the notebook's B7 redoes only round 0.
It also keeps a copy of the data from before step 3, so that it can image the same 10 s without the polarisation correction.

Code: `do_apply_basiccal.py`, `do_apply_selfcal.py`.

![B8.2](../figures/quiet2015/dec4_walkthrough/B8_2_apply.svg)

*Figure B8.2. (a) The three sets of tables, in the order in which the pipeline applies them (a diagram).
(b) The final intensity gains of six tiles at 98.56 MHz: one solution per snapshot, so one per minute.
Each 2 s step gets the value on the straight line between the two neighbouring snapshots.
It is not confirmed that the steps after the last snapshot (after 03:54:06) keep the last value; the figure draws them that way.
(c) The final polarisation table raises the flux by ×1.04 (XX) and ×1.08 (YY) at 97.28 MHz, and by ×1.31 and ×1.35 at 98.56 MHz (median of 1/(|gᵢ||gⱼ|) over the baselines).*

### B8.3 Mark bad data for the final image (flagging) (paper §5)

To flag a visibility is to mark it as bad, so that later steps ignore it (A6).
P-AIRCARS flags the calibrated data in four passes:

1. **Broken tiles.** The tiles marked as broken in the metafits are flagged, again only in the rows where the tile is ANTENNA1 (B3.2).
2. **The ends.** 4 s at each end of the observation are flagged (the quack, B2.4). On the 2 s steps, the saved flags show 3 steps (6 s) flagged at each end.
3. **Zeros.** Visibilities that are exactly zero are flagged. This also removes Tile015, whose data are all zero (B3.2).
4. **Outliers in the uv plane.** The flagger of B5.3 step 8 runs on CORRECTED_DATA.
   It groups the baselines by length and flags points far from the typical value in their group.
   "Far" is measured in MAD, the median absolute deviation, a measure of scatter that outliers do not inflate.
   Here it uses 50 groups of baseline length and runs three times, at 20, 15 and 10 MAD.

Code: `flows.py:1779`, `pipeline/flagging.py`, `uvflagger.py:239`.

![B8.3](../figures/quiet2015/dec4_walkthrough/B8_3_flag.svg)

*Figure B8.3. The flags of the 2 s target data, from the flag versions the pipeline saved.
(a) The 10 broken tiles are flagged only where they are ANTENNA1, so tile 034 loses all its baselines and tile 166 only a few.
Tile015 is not in the list, but its data in the raw MS are all zero, so the flagging of zeros flags it fully.
(b) The quack flags the first three and the last three 2 s steps (6 s at each end).
Between them, 6.3 % of the cross-correlations are flagged.
(c) Before the uv-plane flagger, 10.3 % of the cross-correlations are flagged at both frequencies.
The flagger adds 0.1 % at 97.28 MHz and 0.5 % at 98.56 MHz, mostly in the last two fine channels at 98.56 MHz.*

### B8.4 Make the image (paper §6.2)

wsclean makes the image from CORRECTED_DATA.
The table lists the settings the pipeline used.
Some need a word of explanation.
The PSF, or point spread function, is the image the array makes of a single point source, and its width sets the resolution (A2).
Weighting decides how much each baseline counts in the image.
A taper lowers the weight of some baselines smoothly instead of cutting them off.
Multiscale cleaning builds the clean model from blobs of several sizes, which suits an extended source like the Sun (A2).

| Setting | 98.56 MHz |
| --- | --- |
| Image | 294 × 294 pixels of 65.3″ (a quarter of the PSF) |
| Weighting | Briggs, robust 0 (a balance between resolution and noise) |
| Baselines | 10–947 λ |
| Taper | Tukey, 119 λ (gently down-weights the longest baselines) |
| Time | 5 time steps of 2 s, 03:52:25.5–03:52:35.5 |
| Frequency | all 6 fine channels combined into one image |
| Stokes | I, Q, U and V imaged separately |
| Clean | multiscale with blobs of 0, 4 and 7 pixels; threshold and mask set automatically from the noise |

At 97.28 MHz the pixel is 66.2″, the baselines are 10–934.8 λ and the taper is 117.8 λ.

Code: `do_imaging.py`.

![B8.4](../figures/quiet2015/dec4_walkthrough/B8_4_image.svg)

*Figure B8.4. The final 10 s images, before the primary-beam correction.
At 98.56 MHz the peak is 888 Jy/beam (1.24 MK), and the flux within 2 R☉ is 34.1 kJy.
At 97.28 MHz the peak is 724 Jy/beam (1.01 MK), and the flux 26.9 kJy.
On the disc, 98 % of the pixels lie between 1 and 19 Jy/beam in Q, and within ±7 Jy/beam in U and V (about 2 % and 1 % of the peak in I).
The figure also shows the clean model and the residual (what is left after the model is removed) at 98.56 MHz.
Bottom right: the extra weight per baseline length set by `-minuv-l 10`, `-maxuv-l 947` and `-taper-tukey 119` (a diagram of these settings, drawn from the logged command).*

### B8.5 Correct for the primary beam (E)

The primary beam is the sensitivity of a single tile across the sky (A7).
The image is divided by it, so that every direction is on the same scale.
The FEE beam is computed with hyperbeam for the sweet-spot pointing of the observation (A1), at its start time.
It assumes that all dipoles work.
The beam is evaluated across the image and divided out as a full Jones matrix in every pixel.
Leakage is not corrected again here, because B7 has already done that.
At the Sun the beam is about 0.96 at both frequencies, so this step hardly changes the ratio of the two.

Code: `single_image_mwapbcor.py:35` (`get_pbcor_image`).

![B8.5](../figures/quiet2015/dec4_walkthrough/B8_5_pbcor.svg)

*Figure B8.5. The beam gain, measured as the image divided by the beam-corrected image, where I is above 10 % of the peak.
It is 0.958 at 97.28 MHz and 0.957 at 98.56 MHz, and varies by about 1 % across the Sun.
The flux rises from 26.9 to 28.1 kJy and from 34.1 to 35.6 kJy; the ratio of the two frequencies stays 1.267.
The beam-corrected images lie one pixel (65″) higher than the uncorrected ones, and at 97.28 MHz also one pixel to the side, although their headers are the same.
The figure shifts them back before dividing.
We have not found out which of the two is placed correctly.*

### B8.6 Convert to solar coordinates

The image is in sky coordinates, right ascension and declination.
P-AIRCARS converts it to **helioprojective** coordinates: arcseconds from the centre of the Sun, as seen from the MWA.
It rotates the image by the solar **P angle**, the tilt of the Sun's rotation axis on the sky, so that solar north is up.
The result is saved as `*_HPC.fits`, in Jy per beam.

Code: `make_data_products.py`, `mwa_ploting_utils.py:708`, `:814`.

![B8.6](../figures/quiet2015/dec4_walkthrough/B8_6_hpc.svg)

*Figure B8.6. (a) The beam-corrected image at 98.56 MHz in sky coordinates, with celestial north up.
Solar north points 15.0° to the east (the P angle at 03:52:26.5 UT).
(b) The same image as the pipeline's `*_HPC.fits`, rotated so that solar north is up.
The dotted circle is the optical limb, 973″ as seen from the MWA on that day.*

## B9. How the ratio of the two frequencies changes through the pipeline

*Notebook: B9.*

The check of A9 is the ratio of the Sun's total flux at 98.56 MHz to that at 97.28 MHz, which should stay close to 1.
With the Cen A tables only, it is 1.06.
After the intensity self-calibration it is 0.99.
In the polarisation self-calibration it jumps to 1.26–1.27.
The values in the table are from the pipeline runs on calculon.
At its end, the notebook prints the same table from its own run.

| After | 98.56 / 97.28 MHz flux |
| --- | --- |
| Cen A tables only (intensity round 0) | 1.06 (25.66 / 27.25 kJy) |
| Intensity self-calibration (on the five snapshots) | 0.99 |
| Polarisation self-calibration, image of round 0 | 0.99 |
| Polarisation self-calibration, image of round 1 | 1.26 |
| Polarisation self-calibration, end (round 7) | 1.27 |
| Final 10 s image, this run | 1.27 (34.08 / 26.90 kJy; after beam correction 35.59 / 28.08 kJy) |
| Final 10 s image, 24-channel run with polarisation self-calibration | 1.47 (41.39 / 28.07 kJy; peaks 1.54 / 1.05 MK) |
| Final 10 s image, 24-channel run without polarisation self-calibration | 1.01 (26.62 / 26.39 kJy; peaks 0.93 / 0.98 MK) |

The last two rows come from two other runs, which processed all 24 coarse channels.
They agree with this run at 97.28 MHz but not at 98.56 MHz (1.47 against 1.27).
We do not know why.

We also compared all 24 coarse channels with and without the polarisation self-calibration.
The flux was measured within 2 solar radii (R☉) of the Sun's centre.
The polarisation self-calibration raised the flux:
- by a factor 1.56 at 98.56 MHz;
- by factors 1.12 and 1.07 at 160.00 and 161.28 MHz;
- by 2–10 % at the other channels below 125 MHz.

From 131 to 241 MHz it changed the flux by less than 7 %.
The images made without it are on the 4 December page of the quiet-Sun gallery.

![B9](../figures/quiet2015/dec4_walkthrough/B9_two_frequencies.svg)

*Figure B9. (a) The total flux within 2 R☉ of both coarse channels after each step of the kept run, with their ratio.
With the Cen A tables only, the ratio is 1.06 (25.66 and 27.25 kJy).
It is 0.99 after the intensity self-calibration and in the round-0 polarisation image.
It jumps to 1.26 in the round-1 image and stays at 1.27 to the end, also in the final 10 s image (26.90 and 34.08 kJy) and after the beam correction (28.08 and 35.59 kJy).
(b) Two other runs, which processed all 24 coarse channels, one with and one without the polarisation self-calibration.
The polarisation self-calibration raises the flux by a factor 1.56 at 98.56 MHz, 1.12 and 1.07 at 160.00 and 161.28 MHz, and 1.06 at 97.28 MHz.*

---

## Found in the code, not confirmed by a test

These are things we found by reading the code.
We have not tested them, and we do not know whether they are intended.

- The reset at the start removes all flags of the Sun MS, including those of the 10 broken tiles (B2).
  The notebook shows what this does to the PSF and to the peak; whether it is intended is not known.
- Broken tiles are flagged only in the rows where they are ANTENNA1, not where they are ANTENNA2 (B3.2, B8.3).
- The first-round flagging of Cen A first removes all flags, including those of the interference channels we flagged by hand (B3.4).
- The Cen A model may be computed for the start of the observation rather than for the start of the cut-out data (B3.3).
- The polarisation self-calibration keeps the round-1 table of the individual tiles for the final image, not the round-2 table that was applied to the data (B7.1).
- The test that decides when the leakage has converged appears to be inverted.

## Where the code differs from the paper

These are differences between what the paper describes and the code we ran (version 3.0.7).
They are not necessarily errors.

- The paper requires the calibrator to be observed with the same receiver attenuation as the Sun.
  The code accepts 1 dB for Cen A against 14 dB for the Sun, and corrects for the 13 dB difference (B3, B3.6).
- The paper finds bad data with its quantity rₐ and flags them with its own program, ankflag.
  The steps we reproduce use neither; they flag with CASA and with the uv-plane flagger (B2).
- The paper searches for a reference time and frequency.
  The code does not search; it uses five fixed snapshots, one per minute (B4).
- The paper fixes the Sun's position at the end, by aligning the radio disc with the optical Sun.
  The code fixes it at the start, with a starting model placed at the optical Sun (B5.2).
- The paper cleans down to thresholds that start at 9–11σ and stop at 6–7.9σ; the code goes from 5σ down to 3σ (B5.4).
  The shortest baseline the code uses is 10 λ, where the paper uses 3 λ (B5.1).
- The code solves D as a full Jones matrix, so D also carries the gains of each feed (B7.1).

## Open questions

- Stokes Q has opposite signs in two places: A5 describes a negative Q of about 2–3 % over the disc in the final 98.56 MHz image, while Figure B8.4 shows 98 % of the disc pixels with positive Q (+1 to +19 Jy/beam) before the beam correction. We have not checked why.
- Why do the gains at 98.56 MHz scatter so much more than those at 97.28 MHz (B7.2)?
- Would normalising the polarisation solutions by their median amplitude, as the intensity self-calibration does, remove the brightening?
  The notebook's experiment in B7.3 tests this for round 0.
- The time of the final image is given in two ways: 03:52:26.5–36.5 UT (B8) and 03:52:25.5–35.5 UT (B8.4).
  The image header says DATE-OBS 03:52:26.5.
  The target MS was not kept, so this is not settled.
- The beam-corrected images lie 1 pixel (65″) north of the uncorrected ones, and at 97.28 MHz also 1 pixel in x, although their headers are identical (Figure B8.5).
  The HPC images are made from the beam-corrected ones.
- The final image at 97.28 MHz is 290 × 290 pixels, although the logged wsclean command asks for 294 × 294.
- The notebook helpers (`wt.py`) use a solar radius of 958″, which is the value for July; on 4 December 2015 it is 973″.
  Fluxes "within 2 R☉" therefore use the smaller circle.
- Whether and how to report the normalisation and the reset to the P-AIRCARS developers is André's decision.

---

## List of terms

| Term | What it means | Where explained |
| --- | --- | --- |
| amplitude, phase | The amplitude of a visibility is how strong the signal common to two tiles is, and its phase is the time shift between the two tiles, expressed as an angle. | A2 |
| ANTENNA1, ANTENNA2 | In a measurement set, these two columns name the two tiles of the baseline that a row belongs to. | A6 |
| attenuation, dB | The receiver attenuation weakens the signal by a set amount before it is digitised, and it is given in decibels (dB), where 10 dB is a factor 10 in power and 13 dB a factor 20. | A8 |
| bandpass | The bandpass is the part of each tile's gain that changes with frequency, corrected with one complex factor per tile, feed and fine channel. | A7, B1 |
| baseline, uv distance, λ | A baseline is the line between two tiles, and its length counted in wavelengths (λ) is called the uv distance. | A2 |
| brightness temperature, MK | The brightness temperature is the temperature a black body would need to shine as brightly at that frequency, and MK means a million kelvin. | A4 |
| calibration, gain, solution interval, reference tile | Calibration measures how each tile changes the signal and undoes it; a gain is the complex number that describes this change for one tile and feed, the solution interval is the time over which one set of gains is solved, and the reference tile is the tile whose phase is fixed at zero. | A7 |
| calibrator, Cen A, GLEAM-X, hyperdrive | A calibrator is a bright radio source of known brightness, here the radio galaxy Centaurus A (Cen A), whose expected visibilities the program hyperdrive computes from the GLEAM-X catalogue of radio sources. | A7 |
| CASA, split, gaincal, bandpass, applycal | CASA is a widely used radio-astronomy software package, whose task `split` copies part of a measurement set into a new one, `gaincal` and `bandpass` solve for calibration, and `applycal` applies it. | A6 |
| clean, deconvolution, threshold, σ, residual, multiscale | Cleaning, or deconvolution, finds the sky model that, blurred by the PSF, gives the dirty image; it stops at a threshold given in units of σ, the noise level of the image; what is left is the residual; and multiscale cleaning builds the model from blobs of several sizes. | A2 |
| coarse channel, fine channel, filter roll-off | The MWA's band is split into coarse channels of 1.28 MHz, each divided into fine channels of 160 kHz here, and the filter roll-off is the loss of sensitivity at the edges of a coarse channel. | A3 |
| correlations XX, XY, YX, YY | Each baseline gives four visibilities, called correlations, one for each combination of the X and Y feeds of its two tiles. | A2 |
| cross-hand phase (Kcross) | The cross-hand phase is the phase difference between the X and Y signal paths, one value per fine channel and the same for all tiles. | B1, B3.5 |
| DATA, MODEL_DATA, CORRECTED_DATA | These are the three columns of visibilities in a measurement set: the data as recorded or copied in, the data predicted from a sky model, and the data with the calibration applied. | A6 |
| D, E, G, B (Jones factors) | The paper splits each tile's Jones matrix into factors, of which G is the gain drift in time, B the bandpass, E the primary beam and D the error of the beam model, including leakage. | B1 |
| dirty image, PSF, synthesised beam | The dirty image is the raw image made from the visibilities, which is the true sky blurred by the point spread function (PSF), also called the synthesised beam: the image the array makes of a single point source. | A2 |
| dynamic spectrum, spectrogram | A dynamic spectrum, or spectrogram, shows brightness against time and frequency. | A9 |
| dynamic range | The dynamic range of an image is its peak divided by its noise level σ, and a higher value means a cleaner image. | A2 |
| extend, tfcrop, rflag | These are CASA flaggers: `tfcrop` flags points far from a smooth curve fitted along time and frequency, `rflag` flags points far from the local scatter, and `extend` flags the rest of a time step or channel that is already mostly flagged. | B3.2, B3.4 |
| feeds X and Y, tile, dipole, sweet-spot pointing | A tile is a flat grid of 16 dipole antennas, each with an east-west arm (feed X) and a north-south arm (feed Y), and it is pointed electronically to one of a fixed set of directions called sweet-spot pointings. | A1 |
| flag, flagging, weights | A flag marks a visibility as bad so that later steps ignore it, flagging is setting such marks, and weights say how much each visibility counts. | A6 |
| flux density, Jy, Jy per beam | Flux density is the power a source delivers per unit area and frequency, measured in jansky (1 Jy = 10⁻²⁶ W m⁻² Hz⁻¹), and in an image each pixel is in Jy per beam, the flux density within one PSF area. | A4 |
| helioprojective, P angle | Helioprojective coordinates give positions in arcseconds from the centre of the Sun as seen from the observer, and the P angle is the tilt of the Sun's rotation axis on the sky. | B8.6 |
| interferometer, correlator, visibility | An interferometer combines the signals of all pairs of its antennas; the correlator multiplies the signals of each pair and averages the product, and the result is a complex number called a visibility. | A2 |
| Jones matrix | A Jones matrix is a 2 × 2 complex matrix that describes how one tile changes the X and Y signals, including how it mixes them. | A7 |
| MAD | The MAD, or median absolute deviation, is a measure of scatter that outliers do not inflate. | B5.3 |
| mask | The mask is the region of the image inside which cleaning is allowed. | B5.2 |
| measurement set (MS), obsid, scan, metafits | A measurement set is the standard file format for visibilities; an observation, also called a scan, is identified by its obsid, its start time in GPS seconds, and its metafits file lists its setup. | A6 |
| phase centre | The phase centre is the sky direction the visibilities are referred to, and it becomes the centre of the image. | B4.1 |
| phase-only, amplitude-and-phase | Phase-only self-calibration solves only the phases of the gains, and amplitude-and-phase self-calibration solves both. | A7 |
| polarisation, Stokes I, Q, U, V, leakage | Polarisation describes how a radio wave oscillates; the Stokes parameters are total intensity (I), linear polarisation (Q and U) and circular polarisation (V); and leakage is an instrumental error that makes part of I appear as false Q, U or V. | A5 |
| polarisation self-calibration, QuartiCal | Polarisation self-calibration solves the full Jones matrix of each tile on the Sun itself, and QuartiCal is the calibration program P-AIRCARS uses for it. | A7, B7 |
| primary beam, FEE model, hyperbeam | The primary beam is the sensitivity of a single tile across the sky, the FEE model is the standard computed model of the MWA tile beam, and hyperbeam is the program that evaluates it. | A7 |
| quack | The quack is CASA's name for flagging a fixed time at the start or end of an observation, and P-AIRCARS flags 4 s at each end. | B2 |
| quiet Sun, corona | The quiet Sun is the Sun without radio bursts, showing only the steady thermal emission of the corona, the hot outer atmosphere that we see at these frequencies. | A4 |
| RFI | Radio-frequency interference (RFI) is man-made radio signals that contaminate the data, such as FM radio. | A8 |
| self-calibration | Self-calibration finds the gains from the target itself, in rounds of imaging, taking the clean model as the sky model, solving the gains and imaging again. | A7 |
| smearing | Smearing is the blurring of sources far from the image centre that comes from averaging visibilities over time or frequency. | B2 |
| snapshot | A snapshot is one 0.5 s time step, and the self-calibration uses five of them, one per minute. | B4 |
| uv plane | The uv plane is the plane in which baselines are counted, measured in wavelengths. | A2 |
| wsclean | wsclean is the imaging program P-AIRCARS uses. | A2 |
