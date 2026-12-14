# P-AIRCARS calibration walkthrough, 4 December 2015

This document goes with the notebook `walkthrough/paircars_walkthrough.ipynb`.
Together they take apart, one step at a time, how the P-AIRCARS pipeline turns raw MWA data of the Sun into a calibrated image.
The notebook runs each step and plots what it changed.
This document explains in words what each step does and why.

Part A explains the terms you need, in the order they build on each other.
Part B goes through the calibration itself, in the order of the paper that describes P-AIRCARS.
Every technical term is explained in Part A or where it first appears in Part B.
The list of terms at the end says where.

The paper is: Kansabanik, Bera, Oberoi & Mondal 2023, *Tackling the Unique Challenges of Low-frequency Solar Polarimetry with the Square Kilometre Array Low Precursor: Pipeline Implementation*, ApJS, arXiv:2209.06666.
Below it is called "the paper".

Online copy of this document: https://claude.ai/artifact/2shXZ8iUBdvNvzx5SaBpS2

---

# Part A. Background

## A1. The telescope: the MWA

The **Murchison Widefield Array (MWA)** is a radio telescope in Western Australia.
It observes between 70 and 300 MHz, which is radio waves 1 to 4 m long.
In 2015 it had 128 **tiles**.
A tile is a flat 4 × 4 grid of 16 small antennas (dipoles) lying on the ground.
A tile does not move.
It is "pointed" electronically: small delays are added to the signals of its 16 dipoles so that they add up in phase for one direction of the sky.
The MWA can only use a fixed set of such delay settings, called **sweet-spot pointings**.

Each dipole has two arms at right angles: one east-west, called **X**, and one north-south, called **Y**.
The two arms are the **feeds**.
They pick up two perpendicular components of the incoming radio wave.

![A1](../figures/quiet2015/dec4_walkthrough/A1_array.svg)

*Figure A1. Where the 128 tiles stood on 4 December 2015, from the Sun measurement set.
Most tiles sit in a dense core of about 100 m; the rest spread out to about 1.5 km, which sets the longest baselines (A2).
Red crosses: 11 tiles the observatory marked as broken (B2): 10 in the Sun's metafits, plus Tile153, which only the Cen A metafits flags.
P-AIRCARS does not keep them out of the self-calibration (B2, "reset"); it flags them only for the final image (B8.3).*

## A2. Interferometry: visibilities and baselines

A single tile sees a large patch of sky (about 20° across at 100 MHz) and cannot make a sharp image.
The MWA, like most radio telescopes of this kind, is an **interferometer**: it combines the signals of all tile pairs.

For every pair of tiles, the **correlator** (a computer at the telescope) multiplies the two signals and averages the product over a short time.
The result is a complex number called a **visibility**.
It has an **amplitude** (how strong the common signal is) and a **phase** (the time shift between the two tiles, expressed as an angle).

The line between two tiles is a **baseline**.
128 tiles give 128 × 127 / 2 = 8128 baselines.
Each baseline measures the sky at one angular scale:
- short baselines see large structures, such as the whole Sun;
- long baselines see fine detail.

Baseline length is often counted in **wavelengths (λ)** rather than metres, because what matters is length divided by wavelength.
At 97 MHz the wavelength is 3.1 m, so a 112 m baseline is 36 λ long.
The plane in which baselines are counted is called the **uv plane**, and their length the **uv distance**.

Because every tile has two feeds, each baseline gives four visibilities, called **correlations**:
- **XX**: X of one tile with X of the other;
- **YY**: Y with Y;
- **XY** and **YX**: one feed with the other ("cross-hand").

An **image** of the sky is made by Fourier-transforming the visibilities of all baselines.
The raw result is the **dirty image**: the true sky blurred by the pattern the array makes from a single point source.
That pattern is the **point spread function (PSF)**, or the **synthesised beam**.
Its central peak sets the resolution, here about 5′ (300″) at 97 MHz.

**Deconvolution**, or **cleaning**, removes the PSF's side lobes.
It finds the sky model that, blurred by the PSF, gives the dirty image.
That model is a list of components, the **clean model**.
Cleaning stops when what is left falls below a **threshold**.
The threshold is given in units of **σ**, the noise level of the image (its standard deviation, the scatter of pixel values away from the Sun).
**Multiscale** cleaning builds the model from blobs of several sizes, which suits an extended source like the Sun.
What is left after the model is removed is the **residual**.

The **dynamic range** of an image is its peak divided by σ.
A higher dynamic range means a cleaner image.

![A2](../figures/quiet2015/dec4_walkthrough/A2_baselines.svg)

*Figure A2a. The baselines of one 0.5 s snapshot (03:50:13 UT, 97.28 MHz), before any calibration.
Left: the uv plane; each dot is one baseline, seen from both ends.
Middle: how many baselines have which length, with the cuts used later: 10 λ (B5.1), 36.3–972.8 λ for the Cen A model (B3.2), 100 λ (B5.2).
Right: the Sun's raw amplitude against baseline length.
Baselines shorter than about 30 λ see the whole disc and have a high amplitude.
By about 100 λ the disc is resolved out, and only its finer structure and noise remain.
This is why the notebook uses short baselines to follow the Sun's total flux (B2).
Red: baselines that involve a broken tile.*

![A2b](../figures/quiet2015/dec4_walkthrough/A2b_clean.svg)

*Figure A2b. Cleaning, on the final 10 s image at 98.56 MHz (B8.4).
Left: the image.
Middle: the clean model, the components cleaning found, in Jy per pixel.
Right: the residual, what is left.
The image is the clean model, blurred with a smooth version of the PSF's central peak, plus the residual.
The dashed circle is the optical Sun.
The radio Sun is larger, because at 98 MHz we see the corona above the visible surface.*

**wsclean** is the imaging program P-AIRCARS uses.

## A3. Frequencies: coarse channels and fine channels

The MWA records 30.72 MHz of bandwidth at a time.
The receivers split that into 24 **coarse channels** of 1.28 MHz each.
A coarse channel is named by a number: its centre frequency is the number times 1.28 MHz.
Channel 76 is at 76 × 1.28 = 97.28 MHz, channel 77 at 98.56 MHz.

The 24 coarse channels do not have to be next to each other.
For the 2015 solar observations they were placed as **12 pairs of neighbouring channels**, spread from 79 to 241 MHz:
79.36 / 80.64, 88.31 / 89.59, 97.28 / 98.56, and so on up to 239.35 / 240.63 MHz.
This gives a wide view of the spectrum with only 24 channels.
That is why the data come in pairs, and why we process one pair at a time.
This walkthrough uses the pair 76-77.

Each coarse channel is further divided into **fine channels**.
In these data, there are 8 fine channels of 160 kHz per coarse channel.
They were recorded at 40 kHz and averaged to 160 kHz.
The first and the last fine channel of each coarse channel are weak and unreliable.
The filter that cuts the coarse channel out of the full band loses sensitivity at its edges (**filter roll-off**).
P-AIRCARS drops them, which leaves 6 fine channels per coarse channel.

**Why coarse channels at all.**
This is a technical reason.
The receiver digitises the whole band at once and then cuts it into coarse channels with a digital filter bank.
Each coarse channel is a stream of manageable size that separate hardware can process in parallel.
It is also what makes it possible to pick 24 channels spread over 80–300 MHz instead of one block of 30.72 MHz.

**Why fine channels.**
The correlator divides each coarse channel further, for four reasons:
- **Smearing.** A baseline's length in wavelengths changes with frequency: across 1.28 MHz at 98 MHz it changes by 1.3 %. Averaging over the whole coarse channel would blur sources away from the image centre. Narrow channels keep this small.
- **Interference.** Man-made signals are usually narrow. With fine channels only the affected 160 kHz is flagged, not the whole 1.28 MHz (see the figure in A9).
- **The bandpass.** The instrument's response changes across a coarse channel; it is measured and corrected per fine channel.
- **Science.** Solar radio bursts drift in frequency within a second; fine channels resolve that.

**Why the edge channels are recorded at all.**
The filter bank divides each coarse channel into equal fine channels without knowing which are good.
So the edge channels come out automatically, and recording them costs almost nothing.
Their weakness is known and smooth: the filter's response falls off towards the coarse channel's edges.
In principle it can be corrected, and some software does that and keeps them.
Near the edges, though, signal from the neighbouring coarse channel can also leak in.
P-AIRCARS takes the safe choice and drops them.

![A3](../figures/quiet2015/dec4_walkthrough/A3_channels.svg)

*Figure A3. Top: the 24 coarse channels of the 2015 solar observations, as 12 pairs; red is the pair of this walkthrough.
Bottom: the Sun's raw spectrum across coarse channels 76 and 77, one bar per 160 kHz fine channel.
Grey: the edge channels P-AIRCARS drops (B3.1).*

The figure does not show what the explanation above leads you to expect.
In these data the edge channels, and the one at the centre of each coarse channel, are about 35 % *higher* than the others, not lower.
Not confirmed why.
A likely reason is that the software that converted the raw MWA data into the measurement set already divided by the filter's response.
That corrects the signal, but it also raises the noise most where the filter is weakest.
On the long baselines that dominate this median, the amplitude is mostly noise (Figure A2a, right), so those channels come out higher.

## A4. Units: flux density and brightness temperature

**Flux density** is the power the source delivers per unit area and per unit frequency.
It is measured in **jansky (Jy)**: 1 Jy = 10⁻²⁶ W m⁻² Hz⁻¹.
The quiet Sun near 100 MHz delivers about 25 000 Jy, written **25 kJy**.
In an image, each pixel is in **Jy per beam**: the flux density within one PSF area.

**Brightness temperature (T_B)** expresses the same brightness as the temperature a black body would need to shine that brightly at that frequency.
It is given in kelvin; **MK** means a million kelvin.
At these frequencies the radio Sun is the hot outer atmosphere, the corona, and the quiet Sun has T_B of about 1 MK.
A **quiet Sun** means: no radio bursts, only the steady thermal emission of the corona.

![A4](../figures/quiet2015/dec4_walkthrough/A4_units.svg)

*Figure A4. One image of the quiet Sun in two units: the final P-AIRCARS image at 97.28 MHz, Stokes I, 10 s starting at 03:52:26.5 UT (header DATE-OBS).
Left: in Jy/beam, the flux density within one beam (PSF, the ellipse at lower left, 322″ × 287″).
The peak is 755 Jy/beam; summed over a circle of two solar radii and divided by the beam area, the Sun's total flux density is 28.1 kJy.
Middle: the same image in brightness temperature, T_B = S λ² / (2 k Ω), with Ω the beam area (2.47 × 10⁻⁶ sr).
At 97.28 MHz, 1 Jy/beam is 1394 K, so the peak is 1.05 MK.
Right: a cut through the peak (dotted line): the same curve read on two axes.
The dashed circle and the grey band are the optical disk; the radio Sun is larger.
This is the image after the polarisation self-calibration, which raises 97.28 MHz by about 10 % (B7).*

## A5. Polarisation and Stokes parameters

A radio wave oscillates in a plane perpendicular to its direction of travel.
How it oscillates is its **polarisation**:
- it can swing along a line (**linear polarisation**);
- it can rotate (**circular polarisation**);
- it can do neither in a consistent way (**unpolarised**).

Four numbers describe it, the **Stokes parameters**:
- **I**: total intensity;
- **Q** and **U**: linear polarisation;
- **V**: circular polarisation.

They are computed from the four correlations:
- I = ½ (XX + YY);
- Q = ½ (XX − YY);
- U = ½ (XY + YX);
- V = ½ i (YX − XY).

Sign conventions vary.
So total intensity uses only XX and YY, the parallel-hand correlations.
U and V use only XY and YX, the cross-hand correlations.
The quiet Sun is almost unpolarised: Q, U and V are near zero.
Circular polarisation (V) of solar radio emission carries information on the coronal magnetic field, and measuring it is what P-AIRCARS was built for.

**Polarisation leakage** is an instrumental error.
Small differences between the X and Y feeds make part of Stokes I appear as false Q, U or V.

![A5](../figures/quiet2015/dec4_walkthrough/A5_stokes.svg)

*Figure A5. The four Stokes images of the final 10 s at 98.56 MHz, after all calibration (B8).
Q, U and V are shown on a colour scale of ±5 % of the peak of I.
What is left in them is a few per cent of I; the largest is a negative Q of about 2–3 % over the disc.
How much of that is real and how much is remaining leakage is what the polarisation self-calibration (B7) is meant to sort out.*

## A6. Data files: observations, measurement sets and columns

An **observation** is one continuous recording of one source, identified by its **obsid**.
Radio astronomers also call it a **scan**.
The obsid is the start time in GPS seconds.
For example, 1133236216 is 4 December 2015, 03:49:59 UT (GPS time runs 17 s ahead of UT in 2015).
The **metafits** file of an observation lists its setup: pointing, frequencies, receiver settings and the tiles known to be broken.

A **measurement set (MS)** is the standard file format for visibilities.
It is a table with one row per baseline and time step.
**ANTENNA1** and **ANTENNA2** are the two tiles of the row.
An MS has several columns of visibilities:
- **DATA**: the visibilities as recorded (or as copied in from an earlier step);
- **MODEL_DATA**: the visibilities predicted from a sky model;
- **CORRECTED_DATA**: DATA with the calibration applied.

Each visibility also has a **flag**: true means "bad, do not use".
**Flagging** is marking data as bad.
**Weights** say how much each visibility counts.

**CASA** is a widely used radio-astronomy software package.
P-AIRCARS calls many of its tasks: `split` copies part of an MS into a new one, `gaincal` and `bandpass` solve for calibration, `applycal` applies it, and `flagdata` flags.

![A6](../figures/quiet2015/dec4_walkthrough/A6_timeline.svg)

*Figure A6. The two observations of 4 December 2015 on one time axis.
Top: what P-AIRCARS uses: five snapshots of the Sun for self-calibration (B4.1), 32 s of Cen A for the flux scale (B3.1), and the 10 s of the final image (B8).
Bottom: the raw signal through both observations, one point per time step (each 0.5 s for the Sun, about 4 s here for Cen A after averaging).
The two levels cannot be compared directly: the Sun was recorded with 13 dB, a factor 20, more receiver attenuation than Cen A (A8).*

## A7. Calibration

The signal of each tile passes through amplifiers, cables and filters, and through the ionosphere.
Each of these changes its amplitude and phase, differently for every tile, feed, frequency and moment.
**Calibration** measures these changes and undoes them.

The change for one tile and feed is described by a complex number, its **gain**.
A visibility of tiles i and j is multiplied by the gain of i and by the complex conjugate of the gain of j.
Dividing by these gains restores the true visibility.
A set of gains for all tiles is a **calibration table**, or **solution**.
**Solving** means finding the gains that make the measured visibilities match a model of the sky.
The time over which one set of gains is solved is the **solution interval**.
A **reference tile** is the tile whose phase is fixed at zero; the other phases are measured relative to it.

Gains that change with frequency within a channel are called the **bandpass**.
Gains that change with time are usually just called **gains**.

The overall scale of the gains decides the **flux scale**: whether 1 unit in the data is really 1 Jy.
To set it, one observes a **calibrator**.
A calibrator is a bright radio source whose brightness is known from catalogues.
Here the calibrator is **Centaurus A (Cen A)**, a bright radio galaxy.
The Sun was observed from 03:49:59 to 03:54:55 UT (296 s).
Cen A was observed one minute later, from 03:55:59 to 03:57:51 UT (112 s); Figure A6 shows the two.
Its gains carry the absolute flux scale over to the Sun.

To predict what the calibrator should look like, a **sky model** is needed.
P-AIRCARS uses the **GLEAM-X** catalogue of radio sources, through the program **hyperdrive**, which computes the visibilities the catalogue sources would produce.

**Self-calibration** uses the target itself instead of a calibrator.
It runs in rounds:
1. make an image;
2. take its clean model as the sky model;
3. solve the gains against that model;
4. apply them, and image again.

**Where the model comes from, when all we have is the observation.**
The clean model is not an outside piece of information.
It is what cleaning (A2) finds in our own image: the list of point-like components whose sum, blurred by the PSF, reproduces the image (Figure A2b, middle).
So the first model comes from a first image, and that first image needs some calibration already.
Here it is the Cen A calibration (B3, B4.2): good enough to show the Sun, not good enough for a clean image.
Without any calibration one starts from a simple guess instead; P-AIRCARS uses a round Gaussian blob the size of the radio Sun to place the first image (B5.2).

**Why this works at all, when the model was made from the same imperfect data.**
There are 8128 baselines but only 128 tiles.
A gain belongs to a tile, so one gain error spoils all 127 baselines of that tile in the same way.
A sky that is the same for every baseline cannot reproduce such a pattern.
When the gains are solved against the model, the part of the data that fits "one sky, 128 tile gains" is kept, and the part that only a tile error can explain goes into the gains.
The image made with the new gains is cleaner, so its clean model is better, and the next solve is better again.
Figure A7b shows this on our data: the residual loses its structure, and the dynamic range rises from about 150 in round 0 to about 230 by round 6, then stays there (pipeline log: 150.7 and at most 228.0).

**Phase-only** self-calibration solves only the phases of the gains.
**Amplitude-and-phase** self-calibration solves both.
Self-calibration loses two things a calibrator provides: the absolute position of the source and its absolute flux scale.
Both must be protected by other means.

Calibrating polarisation needs more than one gain per feed.
The full description of one tile is a 2 × 2 complex matrix, the **Jones matrix**.
It mixes X and Y, and so describes leakage as well as gains.
**Polarisation self-calibration** solves these Jones matrices on the Sun.
P-AIRCARS uses the program **QuartiCal** for it.

**QuartiCal** is a general calibration program for radio interferometers, written in Python at Rhodes University and SARAO in South Africa (the successor of CubiCal), mainly for MeerKAT.
It reads a measurement set, compares the data with a model column, and solves for one or more chains of Jones matrices per tile, per time interval and per frequency interval.
Unlike CASA's gaincal, it can solve the full 2 × 2 matrix, including the off-diagonal terms that mix X and Y.
That is why P-AIRCARS uses it for polarisation, and CASA for the simpler intensity gains.

Nothing in QuartiCal itself is specific to the MWA.
P-AIRCARS adapts it from the outside:
- it runs QuartiCal inside a **udocker** container (a way to run a software container without administrator rights), so the program and its libraries do not have to be installed on the computer;
- it asks for one Jones term, called D, of type "complex": a full complex 2 × 2 matrix per tile;
- the model is the Sun's own clean model, predicted into MODEL_DATA by wsclean, after the apparent leakage has been removed from Q, U and V (B7.1);
- it keeps the baselines of 30.8–3000 m, converted from CASA's notation to QuartiCal's;
- it chooses the reference tile, the solution intervals (240 s, one fine channel), and, in later rounds, one matrix shared by all tiles;
- after the solve it flags outlying matrices and normalises the table (B7.1, B7.2), which QuartiCal does not do.

Figure A7c shows such a table from our data.

The **primary beam** is the sensitivity of a single tile across the sky.
It is highest in the pointing direction and falls off away from it.
It differs between X and Y, so it also affects polarisation.
The **FEE model** (fully embedded element model) is the standard computed model of the MWA tile beam; **hyperbeam** is the program that evaluates it.
**Primary-beam correction** divides the image by this beam.

![A7b](../figures/quiet2015/dec4_walkthrough/A7b_selfcal_rounds.svg)

*Figure A7b. Intensity self-calibration of the Sun at 97.28 MHz, round by round (B5).
Rows: the image, its clean model, and the residual.
The clean model of one round is the sky model of the next.
Round 0 is calibrated with the Cen A tables only; its residual still has a strong negative band below the Sun, which is gone by round 5.
Right: the dynamic range, the peak of the image divided by the noise far from the Sun.
It rises from about 150 to about 230 by round 6 and then stops improving (pipeline log: 150.7 and at most 228.0; the figure's own noise estimate differs slightly).*

![A7c](../figures/quiet2015/dec4_walkthrough/A7c_quartical_jones.svg)

*Figure A7c. A QuartiCal table from our data: the full Jones matrix of each tile and fine channel, polarisation self-calibration round 1, 98.56 MHz (B7).
The four panels are the amplitudes of the four elements.
The diagonal (XX, YY) is the gain of each feed, around 0.9.
The off-diagonal (XY, YX) is the leakage between the feeds, typically 2–3 %, but up to 15 % and more for some tiles (note the 10 times smaller colour scale).
Grey: flagged.*

![A7](../figures/quiet2015/dec4_walkthrough/A7_gains.svg)

*Figure A7. What calibration tables hold, shown as amplitudes.
Left and middle: the Cen A bandpass (B3.5): one gain per tile (rows) and fine channel (columns), for the X feed.
In coarse channel 76 the gains are smooth across frequency and differ from tile to tile; that difference is what calibration removes.
In coarse channel 77 the channels with FM interference stand out (A9): 98.16 MHz has no solution, and 98.8 and 98.96 MHz have erratic or missing ones (98.0 MHz is an edge channel and already dropped).
P-AIRCARS fills such gaps by interpolation (B3.6).
Right: the intensity self-calibration gains of round 9 (B5), one per tile at each of the 5 snapshots, divided by their median.
Most tiles change by less than 10 % within the 4 minutes.*

## A8. Interference and the receiver attenuation

**Radio-frequency interference (RFI)** is man-made radio signals that contaminate the data, for example FM radio stations between 87.5 and 108 MHz.
The data affected by it are flagged.

The **receiver attenuation** reduces the signal by a set amount before it is digitised.
It is given in **decibels (dB)**: 10 dB is a factor 10 in power, 13 dB a factor 20.
The Sun is so bright that it would overload the receivers, so it is observed with more attenuation than a calibrator.
The calibration must then be corrected by the difference.

![A8](../figures/quiet2015/dec4_walkthrough/A8_rfi_attenuation.svg)

*Figure A8. (a) Interference: raw spectra of the Sun and Cen A, median over all baselines, each divided by its clean channels; flags are ignored here.
In Cen A, 98.16 MHz is 13 times the clean level on average and 21 times in the worst 4 s step; 98.96 MHz 7.6 (11) times; 98.0 MHz 5.1 (7.6) times.
98.8 MHz is weaker: 1.2 times on average, 1.5 times at most.
The red bands are the four channels we flagged in Cen A.
The Sun, observed just before, shows no interference; its edge and centre channels are 20–33 % higher (A3).
(b) The receiver attenuation from the two metafits: 14 dB for the Sun, 1 dB for Cen A.
The 13 dB difference is a factor 20.0 in power, or 4.47 in voltage, which is what one tile's gain measures.
(c) The pipeline's Cen A bandpass (`.bcal`) against the copy applied to the Sun (`.bcal.att14.0`): every gain of both coarse channels is multiplied by exactly 0.2239 = 10^(−13/20) (B3.6).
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
The quiet Sun's brightness changes slowly with frequency, so it should be equally bright in both.
This gives a simple check of the calibration: the ratio of the Sun's total flux density at 98.56 MHz to that at 97.28 MHz should stay close to 1.
Throughout this document, "too bright" means: brighter than the other frequency of the pair, where the two should be equal.

On 4 December the ratio is:
- 0.99 after the Cen A calibration and the intensity self-calibration;
- 1.47 in the final image, after the polarisation self-calibration (41.39 against 28.07 kJy);
- 1.01 in the same final image made without the polarisation self-calibration (26.62 against 26.39 kJy).

So one step, the polarisation self-calibration, makes 98.56 MHz 47 % brighter than 97.28 MHz.
The final 98.56 MHz image is also 1.56 times brighter with that step than without it.
Without it, both frequencies have a peak brightness temperature of 0.93–0.98 MK, as expected for the quiet Sun.
This walkthrough follows every step to show where the difference appears.

**Interference.** Both frequencies lie in the FM radio band (87.5–108 MHz).
In the Cen A observation, four fine channels carry strong interference: 98.0, 98.16, 98.8 and 98.96 MHz.
The figure below shows it.
We flagged these four channels in the Cen A data before running the pipeline.
The Sun observation, made just before, does not show it.

![Raw dynamic spectra of the Sun and Cen A, coarse channels 76-77](../figures/quiet2015/dec4_walkthrough/dec4_dynspec_76-77.svg)

*Raw dynamic spectra of 4 December 2015, coarse channels 76 and 77.
A dynamic spectrum (or spectrogram) shows brightness against time (horizontal) and frequency (vertical).
Each pixel is the median amplitude over all baselines of one time step and one fine channel, before any calibration.
Left: the Sun; right: Cen A.
The colour scale is logarithmic and different in the two panels.
The bright horizontal bands in the Cen A data are the interference: up to 15 times the level of the clean channels.
The faint lighter stripes in the Sun panel sit at the edges and the centre of each coarse channel, at the same place in both.
Because they repeat with the coarse channels, they come from the instrument, not from the sky.
The few short vertical spikes in the Sun data last a single 0.5 s step; their origin has not been checked.
Made with `scripts/calculon/dec4_walkthrough/dynspec.py` and `scripts/dec4_dynspec_fig.py`.*

**The pipeline run we compare with.**
Before writing the notebook, we ran the complete P-AIRCARS pipeline on exactly these data.
That run was on calculon, the FHNW computing cluster where the 2015 data are processed.
We told the pipeline to keep every file it normally deletes:
- the measurement sets of each step;
- the calibration tables of each round;
- the images of each self-calibration round.

Its output folder is called `1133236216_ch76-77_keep`: obsid, coarse channels, and "keep" for the kept files.
These files are copied to this Mac.
After each step, the notebook checks its own result against the file the pipeline made at the same point.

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
The code then runs in the container's Python environment `paircars_nb`.
That environment has the same P-AIRCARS version as calculon (commit fd52fd4ce), plus Jupyter.
The environment `paircars` that runs the normal pipeline is not changed.

Folders, as seen on the Mac and inside the container:

| Mac | Container | What |
| --- | --- | --- |
| `~/Projects/P-AIRCARS-data` | `/data` | all P-AIRCARS data |
| `~/Projects/P-AIRCARS-data/walkthrough/paircars` | `/data/walkthrough/paircars` | the input data and the pipeline run's files, copied from calculon |
| `…/walkthrough/paircars/walkthrough/1133236216_ch76-77` | same under `/data` | everything the notebook writes |
| `~/Projects/P-AIRCARS-data/walkthrough/nb` | `/data/walkthrough/nb` | the helper module `wt.py`, the server log |

The notebook never changes its inputs.

### Once: install

In a terminal on the Mac:

```bash
cd ~/Projects/solar-burst-multiview
bash walkthrough/mac/setup_nb.sh
```

This starts Colima and the container if needed, creates the environment `paircars_nb` and installs Jupyter in it.
It takes about 10 minutes and ends with `NB_ENV_OK`.

### Each time: start the server

```bash
cd ~/Projects/solar-burst-multiview
bash walkthrough/mac/jupyter.sh
```

It prints a line like `http://127.0.0.1:8890/?token=…`.
The token is a password for the server; it stays the same between starts.
To stop the server: `bash walkthrough/mac/jupyter.sh stop`.

### Open the notebook in VS Code

1. In VS Code, open the folder `~/Projects/solar-burst-multiview`, then the file `walkthrough/paircars_walkthrough.ipynb`.
2. Click **Select Kernel** at the top right of the notebook.
   (A kernel is the process that runs the notebook's code.)
3. Choose **Existing Jupyter Server…**, paste the URL that `jupyter.sh` printed, and press Enter.
   Give the server any name, for example `paircars`.
4. Choose the kernel **P-AIRCARS walkthrough (paircars_nb)**.
5. Run the cells from the top, one by one (Shift+Enter), or all with **Run All**.

The outputs (numbers and plots) are saved in the notebook file on the Mac.

### How long it takes

A full run takes a few hours.
Most of that time goes into the 10 self-calibration rounds per coarse channel (B5).
Each cell can be rerun on its own once the cells above it have run.
If the kernel is restarted, run the cells from the top again; most steps then run again from scratch.

## How Part B is organised

Each section names the paper section it follows.
The notebook uses the same numbers: notebook section B3.4 runs the step described in B3.4 here.
It also says where the code we ran (P-AIRCARS 3.0.7) does something other than what the paper describes.
"Code:" lines give the P-AIRCARS file and line number, in the calculon checkout (`paircars/`, commit fd52fd4ce).
"Not confirmed" marks what the code suggests but nobody has tested yet.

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

The paper writes what the instrument does to the visibilities of tiles i and j as:

V′ᵢⱼ = Jᵢ Vᵢⱼ Jⱼ† + noise

V′ is what is measured and V is the true visibility.
Jᵢ is the 2 × 2 Jones matrix of tile i (A7), and † means the conjugate transpose.
The paper splits each Jones matrix into five factors, each with its own physical cause:

Jᵢ = Gᵢ(t) · Bᵢ(ν) · Kcross(ν) · Dᵢ(ν, t) · Eᵢ(ν, t, direction)

Here t is time and ν is frequency.

| Factor | What it is | Where it is found in this run |
| --- | --- | --- |
| G, gain | how each tile's amplitude and phase drift with time (electronics, ionosphere) | first from Cen A (B3), then intensity self-calibration, one value per minute (B5) |
| B, bandpass | how each tile's amplitude and phase vary across frequency | from Cen A, which also sets the flux scale (B3), then bandpass self-calibration (B6) |
| Kcross, cross-hand phase | the phase difference between the X and Y signal paths, the same for all tiles | from the XY and YX correlations of Cen A (B3.5) |
| E, primary beam | the tile's sensitivity in each direction, for X and Y | the FEE model, applied to the image (B7, B8.5) |
| D, beam error | what is wrong with the beam model for each tile, including leakage | polarisation self-calibration with QuartiCal (B7) |

The paper groups these into three calibration steps:
1. intensity self-calibration finds G;
2. bandpass self-calibration finds B;
3. polarisation calibration corrects Kcross and E and then finds D.

In this run, a calibrator observation exists, so a Cen A calibration comes first and sets the flux scale (paper §4.1.5).

![B1](../figures/quiet2015/dec4_walkthrough/B1_measurement_eq.svg)

*Figure B1. (a) Schematic, no data: the measurement equation.
The true visibility V of tiles i and j passes through each tile's 2 × 2 Jones matrix J, then the correlator; the data hold V′ = Jᵢ V Jⱼ† + noise.
(b) Cen A at 97.19 MHz, XX, the calibrator file of the pipeline run (3 steps of 12 s): amplitude against baseline length.
Grey: raw DATA, in correlator units. Green: MODEL_DATA, the sky model of Cen A in Jy (B3.3). Blue: CORRECTED_DATA, the data with the Cen A calibration applied, in Jy.
Below 112 m (grey band) the model is not valid and those baselines are not used; there the corrected data are 1.43 times the model, as expected if the model lacks large-scale emission (not confirmed).
(c) The same points on baselines longer than 112 m, against the model.
Raw data are 0.48 times the model (median); after calibration 1.03.
The scatter about the model hardly changes (a factor 1.48 raw, 1.43 corrected): on single visibilities it is dominated by noise and model errors, not by the gains.
Which tables were applied last to CORRECTED_DATA (round-2 bandpass and cross-hand phase, from `basic_cal.py` 373–432) is not confirmed.*

## B2. Bad data and flags (paper §4.1.1, §5)

*Notebook: B2.1 the metafits files, B2.2 the measurement sets, B2.3 raw spectra on short baselines, B2.4 averaging, B2.5 reset of flags and weights.*

**What the paper does.**
The paper finds bad data with a quantity rₐ: the mean amplitude on the longest 10 % of baselines divided by that on baselines shorter than 20 m.
The Sun is large, so its amplitude drops on long baselines.
Distant interference looks the same to all baselines, so it raises rₐ.
The paper then flags with its own program, ankflag.

**What the code we ran does.**
The steps the notebook reproduces do not compute rₐ.
They flag with CASA's automatic flaggers and with a P-AIRCARS flagger that works in the uv plane.
These are described where they are used (B3.2, B3.4, B5.3, B8.3).

Before calibration, P-AIRCARS reads four things.

**The receiver attenuation** (A8).
The Sun has 14 dB, Cen A 1 dB: 13 dB more for the Sun, a factor 20 in power.
The Cen A calibration must be scaled by this factor before it is applied to the Sun (B3.6).
This one number sets the absolute flux scale of every solar image.

**The broken tiles.**
The Sun's metafits marks 10 tiles as broken: Tile034, 075, 102, 107, 121, 142, 144, 157, 163 and 166.
The Cen A metafits, six minutes later, marks the same 10 plus Tile153.
P-AIRCARS reads the bad tiles from each observation's own metafits, so Tile153 is flagged in Cen A but not in the Sun.


![B2.1](../figures/quiet2015/dec4_walkthrough/B2_1_metafits.svg)

*Figure B2.1. What the two metafits files hold.
(a) The table TILEDATA: positions of the 128 tiles, and the Flag column.
Red: the 10 tiles flagged in both files (Tile034, 075, 102, 107, 121, 142, 144, 157, 163, 166). Orange: Tile153, flagged only in the Cen A file.
(b) Zoom on the dense core (the box in a): 52 of the 128 tiles inside a 300 m × 300 m box.
(c, d) The 16 dipole delays that steer each tile's beam: for the Sun, almost at the zenith (altitude 83°), a small tilt; for Cen A, at 46° altitude, a large one.
(e) Header values: the Sun was observed with 14 dB attenuation, Cen A with 1 dB.
The archive marks 0.5 s at the start of the Sun scan as bad (QUACKTIM) and 3 s for Cen A.
FINECHAN is the correlator's 40 kHz; the MS holds 160 kHz.*

![B2.2](../figures/quiet2015/dec4_walkthrough/B2_2_ms.svg)

*Figure B2.2. What is inside the two measurement sets.
(a) One DATA cell of the raw Sun MS: one row (tiles 0 and 10, 32 m apart, one 0.5 s step) holds 16 channels × 4 correlations.
XX and YY carry the signal; XY and YX, the cross-hands, are much weaker.
(b) The time steps: the Sun MS has 582 steps of 0.5 s (291 s), Cen A 27 steps of 4 s (108 s), starting 6 minutes later.
(c) Each time step is 8256 rows: 8128 tile pairs and 128 autocorrelations. The Sun MS has 4,804,992 rows, the Cen A MS 222,912.
(d) Flags per channel: the Sun MS is 15.4 % flagged in every channel (the 10 broken tiles and the bad first and last steps, B2.5).
In our Cen A copy only the four interference channels are flagged (100 %); nothing else, so the broken tiles are not flagged there until P-AIRCARS reads the metafits (B3.2).*

**The raw spectra.**
The notebook plots the raw amplitude on baselines of 10–100 m (notebook B2.3).
The quiet Sun is about 30′ across, so these short baselines see it almost whole, and their amplitude follows its total flux.
Before calibration the amplitude is in arbitrary correlator units, not Jy.

*Which baselines resolve the Sun.*
A baseline of length B responds to structure of angular size about λ/B; here λ ≈ 3.1 m (98 MHz).
The fraction of the total flux a baseline still sees, for two textbook models of a 30′ Sun (not measured from these data):

| Baseline | Uniform disk | Gaussian, 30′ FWHM | What the baseline shows |
|---|---|---|---|
| 10 m | ~1.00 | ~1.00 | total flux only |
| 100 m | 0.90 | 0.75 | mostly total flux |
| ~155 m | 0.75 | 0.5 | disk half resolved (Gaussian) |
| ~250 m | 0.5 | ~0.2 | disk half resolved (uniform disk) |
| ~430 m | 0 (first null) | ~0.01 | size and shape of the disk |
| 0.5–3 km | small | ~0 | limb, compact sources, active regions |

The real Sun lies between the two models, and near 100 MHz it is often larger than 30′, which moves every number toward shorter baselines.
In these data (Figure B2.3c) the raw amplitude stays near 1 up to about 100 m, falls to 0.5 at about 180 m, and reaches the noise beyond about 300 m; a uniform disk of about 45′ fits the shape better than either 30′ model (raw, uncalibrated data, so not a measurement of the Sun's size).
Detail of size s needs B ≈ λ/s: 10′ needs about 1 km, 4′ about 2.6 km (close to the longest 2015 baselines, about 3 km), 1′ about 10 km.

*Why arrays have many short baselines.*
Arrays such as SKA-Low put many stations close together (about half of its 512 stations lie within about 1 km).
The reason is that not all astronomical objects are small:
- SKA-Low's main target, the 21-cm hydrogen signal from the Epoch of Reionisation, covers the whole sky with structure from arcminutes to degrees. At 50–200 MHz those scales are measured on baselines of about 10–300 m. MWA has a dense core for the same reason.
- Faint extended emission (Galactic synchrotron, supernova remnants, cluster halos and relics, the lobes of Cen A, the Sun) needs surface-brightness sensitivity, which comes from a densely filled core.
- An interferometer sees only the scales its baselines sample. Without short baselines, large structure is not blurred but missing ("resolved out").
- The core helps compact sources too: every baseline adds sensitivity, the combined core gives a wide beam for pulsar and transient searches, and its stations see nearly the same ionosphere, which helps calibration.


![B2.3](../figures/quiet2015/dec4_walkthrough/B2_3_raw_spectra.svg)

*Figure B2.3. The raw data, before any calibration (correlator units).
(a, b) Median |(XX+YY)/2| per fine channel on the 10–100 m baselines, which see the Sun almost whole. Grey: the edge channels P-AIRCARS drops.
The Sun's spectrum rises by 19 % from 96.7 to 99.0 MHz; probably the uncalibrated bandpass rather than the Sun (not confirmed).
On these short baselines the edge channels are not higher than the others, unlike the all-baseline median in A3.
Cen A is flat within 5 %; its gaps are the four flagged interference channels.
(c) The Sun's raw amplitude against baseline length, coarse channel 77, normalised to the 10–30 m baselines.
Up to about 100 m it stays at 1: these baselines see the total flux.
It falls to 0.5 at about 180 m and to 0.09 at 260 m; beyond about 300 m it is close to the noise level (dashed), and beyond about 800 m it is noise only.
The textbook 30′ Gaussian falls at about the right place; the textbook 30′ uniform disk falls too late.
Fitted to 10–300 m, a uniform disk of 45′ matches better than a Gaussian (32′ FWHM).
These fits use raw data with uncalibrated tiles; they are not a measurement of the Sun's size (not confirmed).*

**The master flow and Prefect.**
P-AIRCARS's main program is the function `master_control` in `paircars/pipeline/master_flow.py` (2,232 lines).
It reads the input data and settings, decides things such as the averaging and which calibrations to run, and then starts each step (flagging, calibration, self-calibration, imaging) in turn.
It is written as a **Prefect** flow.
Prefect is a general Python workflow library, not astronomy software: a function marked `@flow` is a pipeline, and functions marked `@task` are its steps.
Prefect logs every run and step, retries failed steps, and shows progress in a web dashboard.
P-AIRCARS uses it together with Dask (`DaskTaskRunner`) to run many steps in parallel, for example one per channel, on the cores of one machine or on Slurm nodes.
The notebook does not use Prefect: it calls the same functions directly, one after another.

**The averaging.**
Averaging visibilities over time or frequency makes the data smaller but blurs sources far from the image centre (**smearing**).

*What a baseline measures.*
A baseline B metres long, at wavelength λ, responds to a pattern of stripes (fringes) on the sky, like a grating.
The stripes are λ/B radians apart.
The visibility says how much of the sky's brightness lines up with those stripes.
The **uv point** (u, v) is the baseline as seen from the source, measured in wavelengths; its length is B/λ.
For the longest baseline, B/λ = 2869 m / 3.06 m ≈ 937 wavelengths, so its stripes are 1/937 rad = 3.7′ apart.
At the image centre (the *phase centre*) every stripe pattern has a stripe, whatever its spacing or direction.
Further out, a source sits on stripe number (distance / spacing): at 41′ from the centre, that is stripe 11 for the longest baseline.

*Bandwidth smearing.*
One fine channel (here 160 kHz; a coarse channel is 1.28 MHz) contains a range of frequencies, so a range of wavelengths, so a range of stripe spacings.
Picture rulers with slightly different tick spacings, all laid down from the same zero: near zero their ticks agree, far away they do not.
Averaging over the channel adds stripe patterns that agree at the centre and disagree further out, so the signal of a distant source partly cancels.
Only the spacing changes, not the direction, so the source is stretched along the line to the centre (radially).
Size here: across 160 kHz the spacing changes by 0.16 % (0.16 / 98 MHz); stripe 11 then moves by 0.018 of a stripe, which is negligible.
Across a whole coarse channel (1.3 %) it would move 0.14 of a stripe.

*Time smearing.*
As the Earth turns, the baseline as seen from the source turns too, and its stripe pattern rotates about the centre.
Averaging over time adds rotated copies: again they agree at the centre and disagree further out, now along a circle around the centre.
Figure B2.4a (b) shows how far the uv point moves.
During the whole 291 s scan, the longest baseline's uv point moves by 9 wavelengths, about 1 % of its length (937), so its stripes turn and stretch by about 1 %; one 2 s step moves it by 0.06 wavelengths.

Figure B2.4c shows both effects on a simulated point source, with this observation's baselines.

*Which loss.* Smearing spreads a source's flux over a larger patch, so its **peak brightness** in the image drops; the total flux stays.
P-AIRCARS computes the longest averaging that keeps this peak loss below about 10 % (factor `R = 0.9` in the code) for a source at the edge of a region twice the solar diameter (`utils/calibration.py` 670–742).
A second time limit comes from the Sun itself: its features drift by about 2.5″ per minute, and the drift is kept below half a resolution element (`calibration.py` 745–762).
The result is capped at 160 kHz and 2 s.
Here Earth rotation allows about 98 s, the channel width about 3 MHz, and solar motion about an hour, so the caps (2 s, 160 kHz) decide (Figure B2.4a; notebook B2.4 prints the values).

![B2.4a](../figures/quiet2015/dec4_walkthrough/B2_4_smearing.svg)

*Figure B2.4a. Smearing for these data.
(a) The uv plane: every baseline in one 0.5 s step (grey); red, the longest baseline (2.9 km) over the whole scan.
(b) Zoom on that baseline: in 291 s it moves 9 wavelengths, and a 2 s step averages over only 0.06 wavelengths.
(c, d) Peak brightness kept by a source at the edge of the region P-AIRCARS protects (82′, twice the solar diameter at 98 MHz), against averaging time and channel width, on the longest baseline.
The curves are scaled to P-AIRCARS's own formulas, so the 10 % line crosses them at its limits (98 s, 3.0 MHz).
Blue lines: what was recorded, what is used, and the image length.*

![B2.4c](../figures/quiet2015/dec4_walkthrough/B2_4_smearing_sim.svg)

*Figure B2.4c. Simulated smearing of a 1 Jy point source 41′ from the image centre, made with this observation's baselines at 98 MHz (a simulation, not the observed data).
Left: a source at the centre, never smeared.
Top row: averaging over a channel of 0.16 MHz (used), 3 MHz (P-AIRCARS limit) and 30 MHz (exaggerated): the source stretches along the line to the centre.
Bottom row: averaging over 2 s (used), 98 s (P-AIRCARS limit) and 4 h (exaggerated): it stretches along a circle around the centre.
The peaks at the P-AIRCARS limits stay at 0.99–1.00, not 0.90, because P-AIRCARS computes its limits for the longest baseline only, while this image weights all baselines equally and most of them are short.
So the limits are cautious for these data.*
Here that means:
- no averaging in frequency, because the data are already at 160 kHz;
- 2 s in time, for the final imaging only (B8).

*Why average at all.* Full resolution is possible; averaging only saves data volume and computing time.
- Volume: these 2 coarse channels × 296 s at 160 kHz and 0.5 s are 4.2 GB. All 24 coarse channels would be about 50 GB per 5-minute observation; at the recorded 40 kHz, about 200 GB.
- Time: the cost of imaging (gridding) grows with the number of visibilities, and self-calibration images the data many times.
- Averaging finer than the image costs nothing. Each final image here covers 10 s (B8), so averaging 0.5 s to 2 s before imaging gives the same 10 s image from 4× fewer visibilities, as long as the smearing is small (it is).
- The data already arrive averaged: the correlator recorded 40 kHz, and the archive averaged it to 160 kHz (A3).
- Full resolution matters when the Sun changes faster than the averaging, for example bursts shorter than a second. Then one images at 0.5 s and accepts the cost (P-AIRCARS option `--image_timeres`).

**Quack.**
The first and last data of an observation can be bad. For this Sun scan:
- The metafits says `QUACKTIM = 0.5` ("seconds of bad data after observation starts").
- In the archived MS the first 0.5 s step is fully flagged, and its short-baseline amplitude is 2.7× that of the steps after it. The last two steps (1 s) are fully flagged too, with an amplitude 1.3× higher (Figure B2.4b).
- Why these steps are bad is not confirmed here. A likely reason at the start is that each tile's analogue beamformer switches to the new pointing as the observation begins, so the first step mixes data from before and after the switch.

P-AIRCARS is more cautious than the archive: it flags 4 s at the start and at the end, about 9 s of 291 s (3 %).
This matters because the reset (below) removes the archive's flags, including those on the bad steps.
CASA calls this flagging *quack* (`flagdata(mode='quack')`); the name is just CASA jargon.
P-AIRCARS flags 4 s at each end of each scan (`quackmode='beg'` and `'endb'`, `pipeline/flagging.py` 156–191).
With 0.5 s integrations that is `quack_timestamps = int(4 s / 0.5 s) = 8` time steps.
When it picks the data to split, `get_timeranges` also leaves out quack + 1 = 9 time steps at each end (B3.1).

![B2.4b](../figures/quiet2015/dec4_walkthrough/B2_4_quack.svg)

*Figure B2.4b. Raw amplitude on the 10–100 m baselines at the start and end of the Sun scan, one point per 0.5 s step.
Red squares: steps the archive flagged. Orange: the 4 s P-AIRCARS flags (quack); light orange: the extra 0.5 s that `get_timeranges` leaves out.*

Code: `master_flow.py` 875–950.

**The reset of flags and weights.**
Before any calibration, P-AIRCARS removes all flags in the Sun MS and sets all weights to 1.
It skips this only if the MS carries a marker file `.reset`.
For the Sun, this removes the observatory's flags too: 15.4 % of the data: the 10 broken tiles (15.0 %) and the bad first and last time steps (0.5 %).
Those tiles therefore take part in the whole self-calibration (B5–B7).
They are flagged again only for the final image (B8.3), and then only partly.

The Cen A copy carries `.reset`, so its flags are kept, including the four interference channels.
The pipeline changes its input file in place.
The pipeline run used a copy of the Sun MS for that reason, and the notebook does the same.

What this changes: our first notebook run did not do the reset, so the 10 tiles stayed flagged.
The self-calibrated Sun then had the same total flux (within 1 %).
Its PSF was larger, though (337″ against 310″), and its peak 16 % higher.
Fewer tiles mean fewer long baselines, hence lower resolution, and a larger PSF puts more flux into one beam.

![B2.5](../figures/quiet2015/dec4_walkthrough/B2_5_reset.svg)

*Figure B2.5. Flags of the Sun MS before and after the reset.
Left, per tile: the 10 broken tiles were fully flagged (red), every other tile 8 %, which are its baselines to those 10. After the reset nothing is flagged.
Right, per 0.5 s step: 15.4 % before, with the bad first and last steps fully flagged; nothing after. The quack flags those steps again (B2.4).
Made by `scripts/dec4_walkthrough_figs3.py` (same code as the notebook, `walkthrough/wt_figs.py`).*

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
  At both ends together, 72 of the 108 s are left out, and only 32 s remain, from 03:56:39 to 03:57:11 UT.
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
Three of those channels (98.00, 98.16 and 98.95 MHz) are about ten times brighter than the others; the fourth (98.80 MHz) only slightly.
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

P-AIRCARS does not use a catalogue flux of Cen A alone.
hyperdrive computes the visibilities of the 1000 brightest GLEAM-X sources in the field, as seen through the FEE tile beam (A7), at 160 kHz and 10 s.
The result is written into MODEL_DATA.
The model is therefore the sky as the tiles actually see it: Cen A and all other bright sources, in all four correlations.

Not confirmed: hyperdrive is not told the start time of the cut-out data.
It may compute the model for the start of the observation (03:55:59) instead of 03:56:39.

Code: `import_model.py:51`.

![B3.3](../figures/quiet2015/dec4_walkthrough/B3_3_model.svg)

*Figure B3.3. (a, b) |XX| against baseline length for one channel of each coarse channel: raw DATA (grey) and the hyperdrive model MODEL_DATA (colour), 3 × 12 s, unflagged rows.
Beyond 36.3 λ the data follow the model, about 0.5 times lower (median DATA/MODEL 0.49 in channel 76, 0.54 in channel 77): the raw data are not yet in Jy.
Below 36.3 λ the data rise above the model; that this is the Galactic emission is not confirmed here.
(c) The model in the four correlations, median over 112–3000 m: XX about 370 Jy, YY about 430 Jy, XY and YX about 77 Jy.
It is the sky as seen through the tile beam, so XX and YY differ and the cross-hands are not zero.
Whether the model is computed for the right start time (03:56:39) is not confirmed.*

### B3.4 Bandpass, first round

The bandpass is solved over all 32 s at once (`solint = inf`) against the model, on 36.3–972.8 λ.
Other settings:
- `solnorm = False`: the gains are not rescaled, so they keep the flux scale;
- `minsnr = 3`: solutions with a signal-to-noise ratio below 3 are flagged.

Then the table is applied.
The residual, corrected data minus model, is flagged with **rflag**.
rflag is a CASA flagger that flags points more than 6σ from the local scatter, followed by extend.

The first round only serves to find bad data.
But its flagging step first **removes all flags** in the MS and then flags only what rflag finds.
The flags of B3.2 are lost, and so are the four interference channels we flagged by hand.
This is the most likely reason why the 98.8 MHz channel ends up only 4 % flagged in the pipeline's Cen A data although it was 100 % flagged in the input.
The notebook plots the flags per channel before and after.

Code: `basic_cal.py` 112–163 and 296–482, `pipeline/flagging.py:121`.

![B3.4](../figures/quiet2015/dec4_walkthrough/B3_4_bandpass1.svg)

*Figure B3.4. (a) The round-1 bandpass amplitude, one line per tile, X feed; black: median over tiles, 0.66–0.68 (ch 76) and 0.69–0.70 (ch 77).
The three channels that arrive flagged (98.16, 98.80, 98.96 MHz) have no solution: at the time of this solve, the input flags are still there.
(b) Flagged fraction after each step, from the pipeline's flag summaries.
After round 1 it drops, from 6.5 to 1.6 % in channel 76 and from 53.2 to 33.9 % in channel 77: everything is unflagged before rflag runs.
After this, the 11 bad tiles are 1.6 % flagged, like all others.
(c) Per channel: what was flagged in the input against what the pipeline ends with.
98.80 MHz: 100 % flagged in the input, 4.0 % at the end; 98.16 and 98.96 MHz end up flagged again (100 % and 99.4 %).
(d) Residual, median |CORRECTED − MODEL| / |MODEL| (XX, 112–3000 m, round-2 data): 0.28–0.31 in all good channels, 1.25 at 98.80 MHz and 1.87 at 98.96 MHz.
So the interference at 98.80 MHz stays in the data.*

### B3.5 Bandpass, second round, and the cross-hand phase

The bandpass is solved again from the original data; the first round only changed the flags.

Then the **cross-hand phase** Kcross (B1) is measured.
If X and Y had the same signal path, an unpolarised source would give XY and YX equal to the model.
A delay between the X and Y paths rotates their phase.
Kcross is that phase, one value per fine channel, the same for all tiles.
It is measured from the XY and YX correlations against the model, which assumes Cen A is unpolarised.
No leakage is solved on Cen A.

**What it is good for.**
U and V both come from XY and YX (A5): U from their real part, V from their imaginary part.
An uncorrected phase between X and Y turns part of U into V and part of V into U.
Circular polarisation (V) is what carries the information on the coronal magnetic field.
Without this correction, linear polarisation would show up as false circular polarisation, and the other way round.
Kcross does not touch XX and YY, so it does not change Stokes I.
For the flux ratio of the two frequencies (A9) it plays no role.

Code: `basic_cal.py`, `crossphasecal.py:168`.

![B3.5](../figures/quiet2015/dec4_walkthrough/B3_5_bandpass2_kcross.svg)

*Figure B3.5. (a, b) The round-2 bandpass, one line per tile: amplitude (X solid, Y dashed) and phase of the X feed.
It is flat across the good channels; at 98.80 and 98.96 MHz it scatters.
Only Tile015 has no solution; the 11 metafits bad tiles are solved like the others.
(c) Kcross: one phase per channel, the same for all tiles. −2.2° to −4.0° in the good channels.
At 98.16 MHz (no data) the table holds 0°; at 98.80 MHz −21°; at 98.96 MHz +119°, from the 0.7 % of data left there.
(d) The phase of XY and YX against the model, summed over all baselines of 36–973 λ.
With the bandpass only (DATA divided by the round-2 gains here), it is the Kcross value; with Kcross too (the pipeline's CORRECTED_DATA) it is within 0.2° of zero in the good channels, −5° and −19° at 98.80 and 98.96 MHz.
(e) Stokes I after calibration divided by the model, median per baseline: 1.02 in the good channels, 1.28 and 1.38 at 98.80 and 98.96 MHz.*

### B3.6 Join the two coarse channels and correct for the attenuation

- The bandpass tables of channels 76 and 77 are put together, in memory only, as one set of 12 fine channels; on disk they stay two tables of 6 channels.
  Every flagged entry is filled in by straight-line interpolation from its neighbours in frequency.
  For the last channel, 98.96 MHz (121 of 128 tiles flagged), this is an extrapolation from the two channels below it, one of which (98.80 MHz) still carries interference.
- The cross-hand phase table has no flags, so nothing in it is filled in: 98.16 MHz keeps 0° (no data), 98.80 MHz −21°, 98.96 MHz +119° (from 0.7 % of the data). These values go to the Sun; their effect on its U and V there is not confirmed.
  Then all flags are cleared.
  A tile with no good data at all gets the gain 1.
- All gains are multiplied by 10^(−13/20) = 0.224.
  Applying a table divides each visibility by the gains of its two tiles, so by 0.224² = 0.050.
  The Sun's data thus go up by a factor 19.95, which is exactly the 13 dB of extra attenuation.

The result (`calibrator_1133236576_ch_<c>.bcal.att14.0`), together with the cross-hand phase table, is what is applied to the Sun.

Code: `calibration.py:154` (`interpolate_bpass`) and `:1089` (`scale_bandpass`).

![B3.6](../figures/quiet2015/dec4_walkthrough/B3_6_join_att.svg)

*Figure B3.6. (a) Some tiles across the 12 channels: filled dots solved in round 2, open circles filled in afterwards.
98.16 MHz: filled on a straight line between 97.68 and 98.32 MHz, across the gap between the coarse channels.
98.96 MHz, the last channel: filled by extending the line through 98.64 and 98.80 MHz, which gives values from 0.17 to 1.5 for these tiles.
(b) Entries filled per channel: all 128 tiles at 98.16 MHz, 121 at 98.96 MHz, and Tile015 everywhere, which gets the gain 1.
(c) Gain after / gain before, every entry of both tables: 0.22387 everywhere, which is 10^(−13/20).
(d) Median gain over tiles: 0.70 before, 0.157 after.
(e) Arithmetic only: dividing by two gains of 0.224 multiplies the Sun's visibilities by 19.95, the 13 dB of extra attenuation.*

### B3.7 Check: an image of Cen A (not a pipeline step)

*Notebook: B3.7.*

P-AIRCARS never makes an image of the calibrator.
We made one to see whether the Cen A calibration makes sense.
wsclean imaged the calibrated data (CORRECTED_DATA of the two cut-out MSs, 32 s, after B3.5) three ways:
- with all baselines;
- only with the baselines the model is valid for, 36–973 λ (112–3000 m, B3.2);
- the GLEAM-X model itself (MODEL_DATA), on the same baselines.

Settings: Stokes I, Briggs 0 weighting, 1600 × 1600 pixels of 1′ (27° across), cleaned to 3σ, no primary-beam correction.

What the images show:
- On the model's baselines, the data match the model: the flux within 5° of Cen A is 8 % above the model at 97.28 MHz (687 against 635 Jy) and 3 % above at 98.56 MHz (667 against 651 Jy). The peaks are 325 and 330 Jy/beam against 334.
- With all baselines, the large outer lobes of Cen A appear, an S-shape about 8° long, and the flux within 5° rises to about 3040 and 3090 Jy.
  The short baselines see this extended emission; the model leaves it out, which is why the calibration uses only 112–3000 m.
- The residual after cleaning is noise-like: 0.52 Jy/beam at 97.28 MHz and 1.14 Jy/beam at 98.56 MHz, where the interference channels are.

![B3.7](../figures/quiet2015/dec4_walkthrough/B3_7_cena_image.svg)

*Figure B3.7. Cen A on 4 December 2015, 03:56:39–03:57:11 UT, imaged with wsclean from the pipeline's calibrator data (a check made for this document).
Rows: 97.28 and 98.56 MHz.
Columns: the whole 27° field with all baselines; a ±5° zoom with all baselines; the same with 36–973 λ only; the GLEAM-X model on 36–973 λ; the residual of the 36–973 λ image (±8σ).
The first four columns share one colour scale (Jy/beam, not corrected for the primary beam).
The ellipse at lower left is the restoring beam, about 5.4′ × 7.8′.
Made by `scripts/dec4_walkthrough_figs_cena.py`.*

## B4. The data used for self-calibration (paper §4.1.2, §4.1.3)

*Notebook: B4.1–B4.2.*

**What the paper does.**
It picks a **reference time and frequency**: the moment and channel whose dirty image has the highest dynamic range.
Gains are solved there first.
For the bandpass and polarisation steps it picks a quiet-Sun moment, with T_B between 10⁵ and 10⁶ K.

**What the code we ran does.**
It does not search.
Each coarse-channel pair is calibrated on its own.
The self-calibration does not use all of the data either, only five **snapshots**.
A snapshot is one 0.5 s time step; these five are spread over the whole observation, one per minute.
On 4 December the Sun is quiet throughout, so every snapshot meets the paper's quiet-Sun condition.

### B4.1 Five snapshots, one per minute

After the quack, one 0.5 s time step is taken every 60 s, up to 240 s.
60 s is the solution interval of the self-calibration (B5).
The snapshots are at 03:50:05.75, 03:51:05.75, 03:52:05.75, 03:53:05.75 and 03:54:05.75.
Each solution interval therefore contains exactly one snapshot.

Then the **phase centre** is moved to the Sun.
The phase centre is the sky direction the visibilities are referenced to, which becomes the centre of the image.
In the raw Sun MS, the phase centre is the metafits RAPHASE/DECPHASE (RA 249.284°, Dec −22.151°), not the pointing direction of the tiles (RA 247.20°, Dec −19.86°, 3° away).
It is close to the Sun but 34′ west of the Sun's position from astropy (RA 249.896°, same Dec); why the RA differs is not confirmed.
P-AIRCARS shifts it to the Sun's position at the middle of the data, computed with the astropy library.

Code: `do_target_split.py`, `ms_metadata.py:66` (`get_timeranges`), `move_to_sun`.

![B4.1](../figures/quiet2015/dec4_walkthrough/B4_1_snapshots.svg)

*Figure B4.1. Left: the Sun's raw signal through the observation, one grey point per 0.5 s time step (582 steps, 03:50:01.25–03:54:51.75 UT).
The quack trims the first and last 9 steps (red).
After that, self-calibration takes one 0.5 s step every 60 s: the five circled snapshots, 03:50:05.75 to 03:54:05.75.
Each 60 s gain solution interval (green) holds one snapshot; the interval edges are drawn schematically.
Right: where the phase centre is, in degrees from the new centre (east to the left).
In the raw MS the phase centre is at RA 249.284°, Dec −22.151° (the metafits RAPHASE/DECPHASE; the field is called "Sun").
P-AIRCARS moves it to the Sun's position from astropy at the middle snapshot, RA 249.896°, Dec −22.151°: 34′ to the east, more than the Sun's radius (16.2′).
The tiles pointed elsewhere, at RA 247.20°, Dec −19.86° (green triangle).*

### B4.2 Apply the Cen A tables

The attenuation-corrected bandpass and the cross-hand phase are applied to the Sun (CASA `applycal`).
The data are now in Jy, on the GLEAM-X scale that Cen A carried over.

P-AIRCARS has a second way to set the flux scale, from a reference bandpass of the MWA.
It skips it when the data have already been calibrated with a calibrator.
The Cen A tables are the only absolute flux reference in this run.

Code: `do_apply_basiccal.py:171`, `do_selfcal.py:226`.

![B4.2](../figures/quiet2015/dec4_walkthrough/B4_2_apply_cenA.svg)

*Figure B4.2. The five Sun snapshots before and after the Cen A tables.
Left: Stokes I on the short baselines (10–30 λ), raw, in correlator units: about 510–580 per fine channel.
Middle: the same baselines after the Cen A bandpass with the attenuation factor and the cross-hand phase: about 24 kJy at both frequencies, a factor of 46 (97.28 MHz) and 43 (98.56 MHz).
The last fine channel, 98.96 MHz, comes out at 18.9 kJy, 23 % below its neighbours.
It has no Cen A solution of its own (flagged for interference, A9); the value filled in for it (B3.6) is 33 % above its neighbours (X feed, median over tiles).
Right: every visibility of one snapshot at 97.28 MHz against baseline length.
The calibrated median (black) has the same shape as the raw one scaled by 46 (dashed), but the spread between baselines of the same length is smaller (shaded, against the dotted raw spread): calibration has removed part of the tile-to-tile differences.*

## B5. Intensity self-calibration (paper §3 step 1, §4.1.4, §6.1)

*Notebook: B5.1–B5.3. The schedule (B5.4) is printed in B5.1.*

"Intensity" means this step uses only Stokes I, the total intensity, and treats X and Y separately with one gain each.
It finds G (B1): how each tile's gain drifts during the observation.
There are 10 rounds of self-calibration (A7) per coarse channel.

After this step, in the pipeline run, the ratio of the two frequencies is 0.99.

### B5.1 Imaging settings

The Cen-A-calibrated data are copied into a new MS, so that DATA now holds them.

| Setting | 97.28 MHz | 98.56 MHz |
| --- | --- | --- |
| Pixel size (one third of the PSF) | 88.3″ | 87.1″ |
| Image size | 224 × 224 pixels | 224 × 224 pixels |
| Multiscale blob sizes (pixels) | 0, 3, 9, 13 | 0, 3, 9, 14 |
| Scale bias (preference for large blobs) | 0.6 | 0.6 |
| Baselines used for solving | 10–972.8 λ | 10–985.6 λ |

The shortest baselines are left out because they see the Milky Way's large-scale glow.
The paper's default cut is 3 λ (§6.1); this run uses 10 λ.

![B5.1](../figures/quiet2015/dec4_walkthrough/B5_1_imaging.svg)

*Figure B5.1. The imaging settings of the intensity self-calibration, at 97.28 MHz.
Left: all baselines of one snapshot, after the Cen A tables.
The gains are solved on 10–972.8 λ (white), which keeps 96.8 % of the 8128 baselines.
Below 10 λ (left red band) the large-scale glow of the Milky Way would enter; wsclean also leaves these baselines out of the image (`-minuv-l 10`).
Middle: the whole image, 224 × 224 pixels of 88.3″, 5.49° across; the Sun fills only the centre.
Right: a 40 × 40 pixel zoom.
The restoring beam (PSF) is 5.2′ × 4.7′, about three pixels.
Cyan: the multiscale sizes from the wsclean command, 0 (a single pixel), 3, 9 and 13 pixels, drawn as circles of that many pixels across; how wsclean turns a scale into a blob width is not confirmed.
At 98.56 MHz the pixel is 87.1″ and the largest scale 14 pixels.*

### B5.2 Starting model and position (paper §4.1.4)

Self-calibration does not know where the source should be (A7).
The paper fixes the position at the end, by aligning the radio disc with the optical Sun.
It takes the region above 20σ, finds its centre, and shifts it to the phase centre.

The code we ran starts from a model instead.
The model is a round Gaussian blob at the phase centre (the Sun's optical position), as wide as the radio Sun.
Its flux comes from a formula for the quiet Sun's flux versus frequency, about 28 kJy here.
A phase-only solve on short baselines (below 100 λ) shifts the data to match this model.
This only places the first image and the **mask**; the first round then solves again from scratch.

The mask is the region where cleaning is allowed: a circle of 50′ radius around the brightest point of the first dirty image.
Cleaning outside it is not allowed, so noise far from the Sun is not taken into the model.

Code: `selfcal_utils.py:199`, `:251`, `image_utils.py:19`.

![B5.2](../figures/quiet2015/dec4_walkthrough/B5_2_start_model.svg)

*Figure B5.2. Left: the starting model against the data after the Cen A tables.
The model is a round Gaussian at the phase centre: 28.0 kJy and 40.9′ wide at 97.28 MHz, 28.9 kJy and 40.8′ at 98.56 MHz (the code's formulas, `selfcal_utils.py:194`, `imaging.py:34`).
The data reach about 25 kJy on the shortest baselines, 10 % below the model.
Between 50 and 90 λ the data stay above the model, so the radio Sun has more small-scale structure than this Gaussian.
The first, phase-only solve uses only baselines below 100 λ (dotted line).
Middle and right: the round-0 image with the clean mask (green): a 50′ circle around the brightest pixel of a dirty image.
The mask centre is 7.5′ (97.28 MHz) and 9.7′ (98.56 MHz) from the phase centre, the optical Sun's centre.
The white diamond shows what the paper's method would measure here: the centre of the region above 20σ in the round-9 image, 1.7′ and 2.4′ from the optical centre.
The code does not use it; this is only a check.*

### B5.3 One round

1. The model is cleared, unless this round continues the clean of the previous one (wsclean option `-continue`).
2. **wsclean** images CORRECTED_DATA and cleans inside the mask down to the round's threshold (5, 4 or 3σ).
   It writes the clean model into MODEL_DATA.
   In phase-only rounds, negative model components are not allowed (`-no-negative`).
3. From round 5 on, after the imaging: the flags added by the previous round's step 8 are taken back.
   Those flags are used for the image but not for solving the gains.
4. **gaincal** solves the gains against the model, one solution per 60 s, so one per snapshot.
   It always starts from DATA, so each round's table stands alone; tables are not multiplied together.
5. **rflag** flags outliers in the gain table (5σ).
   Then each feed's gains are **divided by their median amplitude**.
   This keeps the flux scale of Cen A: self-calibration may change the shape of the image, not its total flux.
6. In amplitude-and-phase rounds, the bandpass is solved too (B6).
7. **applycal** writes the corrected data into CORRECTED_DATA; zeros are flagged.
8. From round 4 on: the flags are saved, and the residual is flagged in the uv plane.
   The baselines are grouped by length into bins.
   Within each bin, time step, channel and correlation, points far from the typical value are flagged.
   "Far" is measured in **MAD**, the median absolute deviation, a measure of scatter that outliers do not inflate.
   The flagger runs three times, at 10, 7 and 5 MAD.

Our first notebook version took the flags back *before* the imaging.
Channel 77 then came out at 28.1 kJy from round 5 on, against the pipeline's 25.4 kJy.
With the order above, the notebook matches the code.

Code: `do_selfcal.py:73`, `selfcal_utils.py:1239` (`selfcal_round`), `:1667`, `:1820`, `:154`, `:2095`.

![B5.3](../figures/quiet2015/dec4_walkthrough/B5_3_one_round.svg)

*Figure B5.3. Left: the eight steps of one round (schematic, no data).
Middle top, step 4: every round solves its gain table again from DATA, yet the phases settle.
Shown: how far each round's phases are from those of round 9, median and 90th percentile over tiles and snapshots.
At 97.28 MHz the median is under 2° from the start; at 98.56 MHz it falls from 5.4° in round 0 to under 1° by round 6.
Middle bottom, step 5: after the division by the median, the round-9 gain amplitudes of each feed have median 1.000.
Right, step 8: the residual (data minus clean model, XX) of every visibility at 98.56 MHz after round 4; red are the points the uv-plane flagger removed in that round, 6.7 % of the XX visibilities.
Some flagged residuals reach 10⁵–10⁶ Jy, far above the Sun's 25 kJy; why is not confirmed.
The box gives the flagged fraction of the self-calibration data after each round: it jumps from 1.5 % to 2.2 % (97.28 MHz) and to 5.2 % (98.56 MHz) at round 4 and then stays there, because each round's new flags are taken back before the next solve (step 3).*

### B5.4 The schedule (paper §6.1)

The pipeline decides from the image's dynamic range when to move from phase-only to amplitude-and-phase rounds, and when to lower the threshold.
The notebook does not repeat that decision; it replays the schedule the pipeline wrote in its log, so both do the same rounds.

| Rounds | Solve | Clean threshold | uv-plane flagging (step 8) | Flags taken back (step 3) |
| --- | --- | --- | --- | --- |
| 0–3 | phase only | 5σ | no | no |
| 4 | amplitude and phase | 4σ | yes | no |
| 5–6 | amplitude and phase | 4σ | yes | yes |
| 7–9 | amplitude and phase | 3σ | yes | yes |

The paper's Table 1 starts the threshold at 9–11σ and stops at 6–7.9σ, depending on two user settings for quality and robustness.
The code we ran goes from 5σ down to 3σ.
Not confirmed: whether the paper and the code measure σ the same way.

The tables of round 9 are the ones applied to the final image (B8): one gain table and one bandpass per coarse channel.
The gain tables in the output match round 9 exactly.
The bandpass tables match round 9 wherever round 9 kept a solution, but they carry no flags: the 20 % (97.28 MHz) and 46 % (98.56 MHz) of entries round 9 flagged are filled in, and 15 % of all entries are exactly 1. How they are filled is not confirmed.

Code: `do_selfcal.py` 418–776.

![B5.4](../figures/quiet2015/dec4_walkthrough/B5_4_schedule.svg)

*Figure B5.4. Top: the schedule as written in the pipeline's log; it is the same for both coarse channels.
wsclean continues the previous clean (`-continue`) in rounds 4, 6, 7 and 8, not in 5 and 9.
Middle: the dynamic range the pipeline logged after each round.
At 97.28 MHz it rises from 151 to 211 in the phase-only rounds, then to 228 in round 7, and ends at 222.
At 98.56 MHz it stays below 100 until round 4 and jumps to 169 in round 5, the first round in which the uv flags are taken back before the solve.
The pipeline wrote "Dynamic range converged. Changing calmode to 'ap'" after round 3 and lowered the threshold to 3σ after round 6.
Bottom: the flux inside 2 R☉ of each round's image.
At 97.28 MHz it moves from 25.7 to 25.4 kJy; at 98.56 MHz it drops from 27.4 to 25.5 kJy in round 5 and ends at 25.2 kJy.
The images themselves are in Figure A7b.*

## B6. Bandpass self-calibration (paper §3 step 2)

*Notebook: inside B5.3, in the amplitude-and-phase rounds.*

The bandpass from Cen A can be refined on the Sun.
The paper assumes that the Sun's total flux is the same across the 1.28 MHz of one coarse channel, and solves the bandpass B (B1) on that basis.

In the code we ran, this happens inside the intensity self-calibration, in every amplitude-and-phase round (rounds 4–9, step 6 of B5.3).
After the gains, a bandpass is solved against the same model over all snapshots together (`solint = inf`), with `solnorm = True`.
`solnorm` rescales the bandpass so that its mean amplitude is 1.
It is then flagged and divided by its median amplitude, like the gains.
The intention is that the total flux of the channel stays the same and only the variation across its 6 fine channels changes.
The data show it is not exact, because the median normalisation keeps the median gain at 1, not the flux:
at 97.28 MHz the short-baseline flux drops by 2.7 % (24.0 → 23.4 kJy) from round 3 to round 8, in all six channels alike;
at 98.56 MHz the image flux drops from 27.4 to 25.5 kJy in round 5, and the 98.96 MHz channel from 20.3 to 16.1 kJy.
At 98.80 and 98.96 MHz only 12 and 4 tiles have a bandpass solution, so the median there rests on very few tiles (Figure B6).

![B6](../figures/quiet2015/dec4_walkthrough/B6_bandpass_selfcal.svg)

*Figure B6. Left and middle: the bandpass solved on the Sun in round 9, one thin line per tile, thick lines the median of each feed.
Dotted: the medians of rounds 4–8, almost the same as round 9.
At 97.28 MHz the bandpass is flat to within 1 %: the Cen A bandpass had already removed the shape.
At 98.56 MHz only 12 and 4 tiles have a solution at 98.80 and 98.96 MHz (numbers at the bottom), against about 100 in the other channels; 46 % of the table is flagged.
The X and Y medians there move apart, to 0.93 and 1.04.
Right: what this does to the Sun's data on short baselines (10–30 λ), after round 3 (phase only, no bandpass yet, dashed) and after round 8 (solid).
At 97.28 MHz the six channels stay level, but all drop by 2–3 %, from about 24.0 to 23.4 kJy.
At 98.56 MHz the four good channels stay at 24.3 kJy, while 98.96 MHz falls from 20.3 to 16.1 kJy.
The gain tables of this step are in Figure A7 (right).*

## B7. Polarisation self-calibration (paper §3 step 3)

*Notebook: B7.1 steps 1–4 of one round, B7.2 steps 5–8, B7.3 an experiment, B7.4 rounds 1–7.*

The aim of this step is correct Stokes Q, U and V.
Kcross is already corrected (from Cen A, B3.5).
E, the primary beam, is known from the FEE model.
What remains is D: the leakage and the other errors of the beam model.
The paper finds D with a self-calibration that uses known properties of the quiet Sun:
- it has almost no linear polarisation;
- its circular polarisation is small.

This is the step that makes 98.56 MHz brighter than 97.28 MHz (A9).
In the pipeline run, the ratio of the two frequencies is 0.99 in the image of polarisation round 0.
It jumps to 1.26 in round 1 and is 1.27 at the end.

Code: `do_selfcal.py:788`, `selfcal_utils.py`, `calibration.py:977`.

### B7.1 One round

The data after the intensity self-calibration are copied into a new MS. Each round then:

1. **Images I, Q, U and V** with wsclean, cleaned down to 3σ.
2. **Corrects the image and the clean model for the primary beam** (E), with the FEE model.
3. **Measures the leakage.**
   It looks at the solar disc: pixels where I is above 10σ and T_B is at most 1 MK.
   There it takes the medians of Q/I, U/I and V/I.
   Because the quiet Sun should be almost unpolarised, these medians are taken as leakage from I.
4. **Subtracts the leakage** from Q, U and V, in the image and the model.
   Stokes I is not changed.
   Model Q, U and V below the noise are set to zero, so the model is almost pure Stokes I.
5. **Puts the beam back** into the model and lets wsclean compute its visibilities (`-predict`).
   This fills MODEL_DATA in all four correlations.
6. **Solves with QuartiCal** a full Jones matrix D for each tile (A7): a 2 × 2 complex matrix per 240 s and per fine channel, on baselines of 30.8–3000 m.
   The paper means D to be a small correction of the beam.
   A full Jones matrix, however, also contains the amplitude and phase of each feed, so in effect this is a complete new gain solution.
7. **Flags the table**: solutions more than 10σ above the median are replaced by the identity matrix (no correction).
8. **Normalises the table**, so that the corrections on average change nothing (Kansabanik et al. 2022, eq. 21). See B7.2.
9. **Applies it** with QuartiCal, into CORRECTED_DATA.

After rounds 1–2 the per-tile solutions settle.
The pipeline then copies CORRECTED_DATA into DATA and, in rounds 3–7, solves one Jones matrix shared by all tiles (`D.solve_per = array`).
The final table is the round-1 per-tile table times the round-7 shared table.

Not confirmed: the round-2 per-tile table is the one applied to the data, but the round-1 table is the one kept for the final image.

Code: `selfcal_utils.py:344` (`calc_leakage`), `:455` (`correct_leakage`), `flag_quartical_table`, `quartical_matrix_normalize`.

![B7.1](../figures/quiet2015/dec4_walkthrough/B7_1_round_flow.svg)

*Figure B7.1a. The nine steps of one round of polarisation self-calibration.*
*This is a schematic; it shows no data.*
*Blue boxes are imaging, orange boxes use the assumption that the quiet Sun is almost unpolarised, red boxes make the gain table, green applies it.*
*In round 0 of this run the measured leakage was Q/I −2.0 %, U/I +2.3 %, V/I +0.9 % at 97.28 MHz, and +0.9 %, +1.8 %, +0.7 % at 98.56 MHz.*

![B7.1](../figures/quiet2015/dec4_walkthrough/B7_1_round0_leakage.svg)

*Figure B7.1b. Polarisation round 0, steps 1–3, from the round-0 wsclean images the pipeline kept.*
*Left: Stokes I, Q, U and V of the five snapshots, before any beam or leakage correction.*
*The black contour marks the pixels used for the leakage: I at least 10σ and T_B at most 1 MK (about 1210 pixels at each frequency).*
*Right: the ratio Q/I, U/I and V/I of each of those pixels.*
*Measured on these images, the medians are +2.3 %, +1.9 %, −0.8 % (97.28 MHz) and −0.7 %, +1.5 %, −0.7 % (98.56 MHz).*
*The pipeline measures them after dividing out the beam (dashed lines), and gets −2.0 %, +2.3 %, +0.9 % and +0.9 %, +1.8 %, +0.7 %.*
*The difference, up to 4 % and even in sign for Q, is the beam's own conversion of I into Q; that is why the beam is divided out first.*

### B7.2 Why the normalisation makes the image brighter

Self-calibration cannot tell a brighter Sun from larger gains, so the overall scale of the solution must be fixed somehow.
The intensity self-calibration does it by dividing by the median gain amplitude (B5.3, step 5).
The normalisation of the polarisation step does something else.
It finds the one 2 × 2 matrix A that, multiplied onto every tile's Jones matrix gᵢ, brings them all as close as possible to the identity:

```latex
A = \arg\min_A \sum_i \left\| g_i A - \mathbb{1} \right\|^2
```

This sets the *average* Jones matrix to the identity, in a least-squares sense.
It does not set the *typical* gain amplitude to 1.
With one number per tile instead of a matrix, the formula becomes A = mean(g*) / mean(|g|²), where g* is the complex conjugate.
When the gains scatter in amplitude or in phase, mean(|g|²) is larger than |mean(g)|².
The normalised amplitudes then come out below 1 on average.

Applying the gains divides each visibility by the gains of its two tiles.
A typical |g| below 1 therefore raises the flux, by about 1/|g|².

|  | 97.28 MHz | 98.56 MHz |
| --- | --- | --- |
| Median \|g\| after normalisation | 0.955 | 0.885 (XX) |
| Spread of \|g\| (XX), 5 % to 95 % |  | 0.33 to 1.22 |
| Flux change when applied, round 0 | ×1.09 | ×1.22 (XX), ×1.11 (YY) |

The later rounds keep this level.
Each round builds its model from the image of the already brightened data, so the solve has no reason to bring the flux down.

Not confirmed: why the 98.56 MHz gains scatter so much more than the 97.28 MHz ones.

![B7.2](../figures/quiet2015/dec4_walkthrough/B7_2_normalisation.svg)

*Figure B7.2. The round-0 polarisation table as the pipeline kept it, after the solve, the flagging and the normalisation.*
*(a) The X-feed gains of every tile and fine channel in the complex plane.*
*At 98.56 MHz they scatter much more in amplitude and phase than at 97.28 MHz.*
*The normalisation makes mean g close to mean |g|² (0.795 and 0.784 at 98.56 MHz; 0.932 and 0.921 at 97.28 MHz), not |g| close to 1.*
*(b) The amplitudes after normalisation: median |g_xx| 0.955 and |g_yy| 0.958 at 97.28 MHz, 0.885 and 0.949 at 98.56 MHz.*
*At 98.56 MHz, 90 % of |g_xx| lie between 0.33 and 1.22.*
*(c) Applying the table multiplies each baseline by 1/(|gᵢ||gⱼ|).*
*The median factor is ×1.09 for XX and YY at 97.28 MHz, and ×1.22 (XX) and ×1.11 (YY) at 98.56 MHz.*

### B7.3 What the notebook does here: round 0, and an experiment

The notebook redoes polarisation round 0 in full (notebook B7.1 and B7.2).
It keeps the QuartiCal table after the solve, after the flagging and after the normalisation, and shows the distribution of |g| for each.
It then applies the table and measures the change in flux on short baselines.

As an experiment that is not part of P-AIRCARS, it also applies the same table after dividing each feed's gains by their median amplitude, as the intensity self-calibration does.
If the normalisation is the cause of the brightening, the flux should then stay where it was.

![B7.3](../figures/quiet2015/dec4_walkthrough/B7_3_experiment.svg)

*Figure B7.3. The experiment, predicted from the pipeline's round-0 table.*
*Coloured bars: the flux change the table makes as P-AIRCARS normalised it (×1.09, ×1.09, ×1.22, ×1.11).*
*Grey bars: the same table after dividing each feed's gains by their median amplitude (×1.00, ×1.00, ×0.96, ×1.00).*
*These are medians of 1/(|gᵢ||gⱼ|) computed from the table, not a measured flux.*
*Not confirmed: the notebook's apply and its measurement on 10–100 m baselines have not been run on this Mac yet.*

### B7.4 Rounds 1–7

The notebook does not redo rounds 1–7.
It shows them from the pipeline's kept products: the Stokes I flux and the measured leakage per round.

![B7.4](../figures/quiet2015/dec4_walkthrough/B7_4_rounds.svg)

*Figure B7.4. Polarisation rounds 0–7, from the pipeline's kept images, leakages and tables.*
*(a) Round r images the data calibrated by rounds 0 to r−1.*
*The flux goes from 25.34 to 27.80 kJy at 97.28 MHz and from 25.16 to 35.04 kJy at 98.56 MHz between the round-0 and round-1 images, and stays there (27.23 and 34.58 kJy in round 7).*
*The ratio of the two frequencies goes from 0.99 to 1.26, and is 1.27 in round 7.*
*(b) At 98.56 MHz the measured Q leakage jumps from +0.9 % in round 0 to −17.0 % in round 1; from round 4 on, all leakages are near 0.*
*(c) Median gain amplitude of each round's kept table.*
*Rounds 3–6 hold one matrix shared by all tiles.*
*The round-7 table is exactly the round-1 per-tile table times the round-7 array matrix (they agree to 10⁻¹⁵); it is the table copied to out/…/caltables.*

## B8. The final image (paper §4.2, §6.2)

*Notebook: B8.1–B8.6, the same steps as below.*

All tables found so far are applied to the whole observation, averaged to 2 s.
Then one image of 10 s is made per coarse channel.
It is made at the time of the AIA 193 Å image, 03:52:26.5–03:52:36.5 UT.
AIA is the ultraviolet imager on NASA's Solar Dynamics Observatory, and its 193 Å images show the corona for comparison.

The paper first makes a shallow image (cleaned to 10σ) and checks its dynamic range.
If the dynamic range is much lower than during calibration, it calibrates once more before the deep image.
The notebook reproduces the single wsclean command the pipeline logged for this image.

### B8.1 Cut out the data

The whole observation after the quack, 03:50:05–03:54:47:
- is averaged to 2 s;
- keeps the same 6 fine channels per coarse channel;
- has its phase centre moved to the Sun.

The pipeline cuts long observations into pieces of at most 240 s.
This one is 282 s long, and int(282 / 240) = 1, so it stays one piece.

Code: `do_target_split.py`.

![B8.1](../figures/quiet2015/dec4_walkthrough/B8_1_cut.svg)

*Figure B8.1. (a) The amplitude on 10–100 m baselines in the raw Sun MS, one point per 0.5 s step (582 steps, 03:50:01.25–03:54:51.75 UT).*
*The black line is the same averaged to 2 s, as the pipeline does: 03:50:05–03:54:47 UT, 141 steps.*
*Orange: the ends that are left out; green: the 10 s of the final image.*
*The 282 s are shorter than 2 × 240 s, so they stay one piece.*
*(b) The phase centre moves 0.57° from the pointing of the raw MS (RA 249.284°) to the Sun (RA 249.896°, Dec −22.151°).*

### B8.2 Apply the calibration

1. The Cen A bandpass (with the attenuation factor) and the cross-hand phase.
   The result is copied into a new MS, so DATA now holds Cen-A-calibrated data.
2. The round-9 tables of the intensity self-calibration: gains (G) and bandpass (B).
   The gains exist once per minute, at the snapshots.
   For the time steps in between they are interpolated along a straight line.
3. QuartiCal applies the final polarisation table (D) to CORRECTED_DATA.

In step 2 the notebook uses its own round-9 tables.
In step 3 it uses the pipeline's final polarisation table, because B7 only redoes round 0.
It keeps a copy of the data from before step 3, to image the same 10 s without the polarisation correction.

Code: `do_apply_basiccal.py`, `do_apply_selfcal.py`.

![B8.2](../figures/quiet2015/dec4_walkthrough/B8_2_apply.svg)

*Figure B8.2. (a) The three tables, in the order the pipeline applies them (schematic).*
*(b) The final intensity gains of six tiles at 98.56 MHz: one solution per snapshot, one per minute.*
*Each 2 s step gets the value on the straight line between the two neighbouring snapshots.*
*Not confirmed: that the steps after the last snapshot (after 03:54:06) keep the last value; this is how the figure draws them.*
*(c) The final polarisation table raises the flux by ×1.04 (XX) and ×1.08 (YY) at 97.28 MHz, and by ×1.31 and ×1.35 at 98.56 MHz (median of 1/(|gᵢ||gⱼ|) over baselines).*

### B8.3 Flag (paper §5)

1. Broken tiles (again only where the tile is ANTENNA1).
2. 4 s at each end of the observation. On the 2 s steps the saved flags show 3 steps (6 s) flagged at each end.
3. Zeros. This also removes Tile015, whose data are all zero (B3.2).
4. The uv-plane flagger of B5.3 step 8, on CORRECTED_DATA.
   It uses 50 bins of baseline length and runs three times, at 20, 15 and 10 MAD.

Code: `flows.py:1779`, `pipeline/flagging.py`, `uvflagger.py:239`.

![B8.3](../figures/quiet2015/dec4_walkthrough/B8_3_flag.svg)

*Figure B8.3. Flags of the 2 s target data, from the flag versions the pipeline saved.*
*(a) The 10 broken tiles are flagged only where they are ANTENNA1, so tile 034 loses all its baselines and tile 166 only a few.*
*Tile015 is not in the list but has all-zero data in the raw MS, so the zero clip flags it fully.*
*(b) The quack flags the first three and the last three 2 s steps (6 s at each end).*
*In between, 6.3 % of the cross-correlations are flagged.*
*(c) Before the uv-plane flagger, 10.3 % of the cross-correlations are flagged at both frequencies.*
*The flagger adds 0.1 % at 97.28 MHz and 0.5 % at 98.56 MHz, mostly in the last two fine channels at 98.56 MHz.*

### B8.4 Image (paper §6.2)

The wsclean settings the pipeline used:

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

At 97.28 MHz the pixel is 66.2″, the baselines 10–934.8 λ and the taper 117.8 λ.

Code: `do_imaging.py`.

![B8.4](../figures/quiet2015/dec4_walkthrough/B8_4_image.svg)

*Figure B8.4. The final 10 s images, before primary-beam correction.*
*At 98.56 MHz: peak 888 Jy/beam (1.24 MK), 34.1 kJy within 2 R☉.*
*At 97.28 MHz: peak 724 Jy/beam (1.01 MK), 26.9 kJy.*
*On the disc, 98 % of the pixels lie within 1 to 19 Jy/beam in Q, and within ±7 Jy/beam in U and V (about 2 % and 1 % of the peak in I).*
*Also shown: the clean model and the residual at 98.56 MHz.*
*Bottom right: the extra weight per baseline length set by `-minuv-l 10`, `-maxuv-l 947` and `-taper-tukey 119` (a schematic of the settings, drawn from the logged command).*

### B8.5 Primary-beam correction (E)

The FEE beam is computed with hyperbeam for the sweet-spot pointing of the observation, at its start time.
It assumes all dipoles work.
The beam is evaluated across the image and divided out as a full Jones matrix in every pixel.
Leakage is not corrected again here, because B7 already did that.
The beam at the Sun is about 0.96 at both frequencies, so this step hardly changes their ratio.

Code: `single_image_mwapbcor.py:35` (`get_pbcor_image`).

![B8.5](../figures/quiet2015/dec4_walkthrough/B8_5_pbcor.svg)

*Figure B8.5. The beam gain, measured as the image divided by the beam-corrected image, where I is above 10 % of the peak.*
*It is 0.958 at 97.28 MHz and 0.957 at 98.56 MHz, and varies by about 1 % across the Sun.*
*The flux rises from 26.9 to 28.1 kJy and from 34.1 to 35.6 kJy; the ratio of the two frequencies stays 1.267.*
*The beam-corrected images lie one pixel (65″) higher than the uncorrected ones, and at 97.28 MHz also one pixel to the side, although their headers are the same; the figure shifts them back before dividing.*
*Not confirmed: which of the two is placed correctly.*

### B8.6 Solar coordinates

The image is in sky coordinates (right ascension and declination).
P-AIRCARS converts it to **helioprojective** coordinates: arcseconds from the centre of the Sun, as seen from the MWA.
It rotates the image by the solar **P angle**, the tilt of the Sun's rotation axis on the sky, so that solar north is up.
The result is saved as `*_HPC.fits`, in Jy per beam.

Code: `make_data_products.py`, `mwa_ploting_utils.py:708`, `:814`.

![B8.6](../figures/quiet2015/dec4_walkthrough/B8_6_hpc.svg)

*Figure B8.6. (a) The beam-corrected image at 98.56 MHz in sky coordinates, celestial north up.*
*Solar north points 15.0° to the east (the P angle at 03:52:26.5 UT).*
*(b) The same image as the pipeline's `*_HPC.fits`, rotated so that solar north is up.*
*The dotted circle is the optical limb, 973″ as seen from the MWA on that day.*

## B9. The two frequencies through the pipeline

*Notebook: B9.*

The ratio of the Sun's total flux at 98.56 MHz to that at 97.28 MHz (A9) is 1.06 with the Cen A tables only, 0.99 after the intensity self-calibration, and jumps to 1.26–1.27 in the polarisation self-calibration.
The values below are from the pipeline runs on calculon.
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

The last two rows come from two other runs with all 24 coarse channels.
They agree with this run at 97.28 MHz but not at 98.56 MHz (1.47 against 1.27); why is not confirmed.

We also compared all 24 coarse channels with and without the polarisation self-calibration.
Flux was measured within 2 solar radii (R☉) of the centre.
The polarisation self-calibration raised the flux:
- ×1.56 at 98.56 MHz;
- ×1.12 and ×1.07 at 160.00 and 161.28 MHz;
- 2–10 % at the other channels below 125 MHz.

From 131 to 241 MHz it changed the flux by less than 7 %.
The images without it are on the 4 December page of the quiet-Sun gallery.

![B9](../figures/quiet2015/dec4_walkthrough/B9_two_frequencies.svg)

*Figure B9. (a) The total flux within 2 R☉ of both coarse channels after each step of the kept run, with their ratio.*
*With the Cen A tables only, the ratio is 1.06 (25.66 and 27.25 kJy).*
*It is 0.99 after the intensity self-calibration and in the round-0 polarisation image.*
*It jumps to 1.26 in the round-1 image and stays at 1.27 to the end, also in the final 10 s image (26.90 and 34.08 kJy) and after beam correction (28.08 and 35.59 kJy).*
*(b) Two other runs, with all 24 coarse channels, with and without the polarisation self-calibration.*
*The polarisation self-calibration raises the flux ×1.56 at 98.56 MHz, ×1.12 and ×1.07 at 160.00 and 161.28 MHz, and ×1.06 at 97.28 MHz.*

---

## Found in the code, not confirmed by a test

- The reset at the start removes all flags of the Sun MS, including the 10 broken tiles (B2).
  The notebook shows what this does to the PSF and the peak; whether it is intended is not known.
- Broken tiles are flagged only where they are ANTENNA1 (B3.2, B8.3).
- The first-round flagging of Cen A first removes all flags, including the interference channels flagged by hand (B3.4).
- The Cen A model may be computed for the start of the observation rather than of the cut-out data (B3.3).
- The polarisation self-calibration keeps the round-1 per-tile table for the final image, not the round-2 one that was applied (B7.1).
- The test that decides when the leakage has converged appears to be inverted.

## Where the code differs from the paper

These are differences between the paper's description and the code we ran (3.0.7), not necessarily errors.

- The paper requires the calibrator to have the same attenuation as the Sun.
  The code accepts 1 dB against 14 dB and corrects by 13 dB (B3, B3.6).
- The steps we reproduce have no rₐ check and no ankflag; flagging uses CASA and the uv-plane flagger (B2).
- No search for a reference time; five fixed snapshots, one per minute (B4).
- Position fixed by a starting model at the optical Sun, not by aligning the radio disc afterwards (B5.2).
- Clean thresholds 5σ to 3σ instead of 9–11σ to 6–7.9σ (B5.4); shortest baseline 10 λ instead of 3 λ (B5.1).
- D is solved as a full Jones matrix, so it also carries the gains of each feed (B7.1).

## Open questions

- Why do the 98.56 MHz gains scatter so much more than the 97.28 MHz ones (B7.2)?
- Would normalising the polarisation solutions by their median amplitude, as the intensity self-calibration does, remove the brightening?
  The notebook's experiment in B7.3 tests this for round 0.
- The final image time is given two ways: 03:52:26.5–36.5 UT (B8) and 03:52:25.5–35.5 UT (B8.4). The image header says DATE-OBS 03:52:26.5; the target MS was not kept, so this is not settled.
- The beam-corrected images lie 1 pixel (65″) north of the uncorrected ones, and at 97.28 MHz also 1 pixel in x, although their headers are identical (Figure B8.5). The HPC images are made from them.
- The 97.28 MHz final image is 290 × 290 pixels, although the logged wsclean command asks for 294 × 294.
- The solar radius used in the notebook helpers (`wt.py`, 958″) is the value for July; on 4 December 2015 it is 973″. Fluxes "within 2 R☉" use the smaller circle.
- Whether and how to report the normalisation and the reset to the P-AIRCARS developers is André's decision.

---

## List of terms

| Term | Where explained |
| --- | --- |
| amplitude, phase | A2 |
| ANTENNA1, ANTENNA2 | A6 |
| attenuation, dB | A8 |
| bandpass | A7, B1 |
| baseline, uv distance, λ | A2 |
| brightness temperature, MK | A4 |
| calibration, gain, solution interval, reference tile | A7 |
| calibrator, Cen A, GLEAM-X, hyperdrive | A7 |
| CASA, split, gaincal, bandpass, applycal | A6 |
| clean, deconvolution, threshold, σ, residual, multiscale | A2 |
| coarse channel, fine channel, filter roll-off | A3 |
| correlations XX, XY, YX, YY | A2 |
| cross-hand phase (Kcross) | B1, B3.5 |
| DATA, MODEL_DATA, CORRECTED_DATA | A6 |
| D, E, G, B (Jones factors) | B1 |
| dirty image, PSF, synthesised beam | A2 |
| dynamic spectrum, spectrogram | A9 |
| dynamic range | A2 |
| extend, tfcrop, rflag | B3.2, B3.4 |
| feeds X and Y, tile, dipole, sweet-spot pointing | A1 |
| flag, flagging, weights | A6 |
| flux density, Jy, Jy per beam | A4 |
| helioprojective, P angle | B8.6 |
| interferometer, correlator, visibility | A2 |
| Jones matrix | A7 |
| MAD | B5.3 |
| mask | B5.2 |
| measurement set (MS), obsid, scan, metafits | A6 |
| phase centre | B4.1 |
| phase-only, amplitude-and-phase | A7 |
| polarisation, Stokes I, Q, U, V, leakage | A5 |
| polarisation self-calibration, QuartiCal | A7, B7 |
| primary beam, FEE model, hyperbeam | A7 |
| quack | B2 |
| quiet Sun, corona | A4 |
| RFI | A8 |
| self-calibration | A7 |
| smearing | B2 |
| snapshot | B4 |
| uv plane | A2 |
| wsclean | A2 |
