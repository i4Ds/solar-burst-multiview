# 1 December 2015: why 3C444 fails as calibrator

**In short.** We tried to calibrate the quiet-Sun observation of 1 December 2015
with the calibrator 3C444 instead of Cen A. It works at 79–125 MHz and at 160 MHz.
It fails at 131–146 MHz and above 175 MHz. The cause is the Sun itself: during
the 3C444 scan the Sun shines into the data, and P-AIRCARS's sky model leaves it
out. The calibration then mistakes the Sun's power for telescope gain. The bad
bands are exactly the bands where the Sun is brighter than 3C444 in that scan.

![Gain error and Sun brightness per frequency](../figures/quiet2015/dec1_3c444/walkthrough/dec1_3c444_W5_summary.svg)

*Blue: gain from 3C444 divided by gain from Cen A (1 = they agree). Orange: the
Sun divided by 3C444, measured in an image of the 3C444 scan. Red bands: where
the 3C444 calibration failed.*

This note is on the gallery as the deep dive "1 December 2015: calibrating with
3C444" (`scripts/deepdive_site.py`).

## Part A: background

**Observations.**

| | Obs ID | Time (UT) | Role |
|---|---|---|---|
| Sun | 1132976944 | 03:48–03:53 | target |
| Cen A | 1132966928 | 01:02 | calibrator used for the gallery |
| 3C444 | 1132988648 | 07:04 | calibrator tested here |

**What a calibrator does.** Each tile amplifies the signal by its own unknown
factor, the *gain*. Each tile also has its own response across frequency, the
*bandpass*. We observe a source whose sky we know, compare what the telescope
measured with what it should have measured, and solve for the gains. We then
divide the Sun data by these gains.

**Why a missing source spoils it.** The solver assumes the data hold only the
sources in the sky model. If a bright source is missing from the model, its
power ends up in the gains. They come out too large. An image scales with the
gain squared, so gains 20 times too large make the Sun 400 times too faint.

**The sky model.** P-AIRCARS simulates the calibrator field from a catalogue of
radio sources (GGSM) with the MWA beam model. It only uses sources within the
main beam of the pointing. The Sun is not in that catalogue.

**The tile beam.** An MWA tile is 16 dipoles in a 4 × 4 grid, 1.1 m apart. The
tile is steered by small delays per dipole. Besides the main lobe, the tile
picks up sky in weaker *sidelobes*. At high frequency, the dipoles are so far
apart (in wavelengths) that a second full-strength lobe appears elsewhere on
the sky, the *grating lobe*. The further the tile is steered from the zenith,
the lower the frequency at which this happens.

**How bright things are.** 3C444 is 57 Jy at 200 MHz (catalogue). The quiet Sun
is 30,000 Jy at 108 MHz and about 100,000 Jy at 217 MHz (integrated from our
Cen A maps). So the Sun is 300 to 2400 times brighter than 3C444. Even a weak
sidelobe on the Sun can match 3C444.

## Part B: the investigation, step by step

### B1. The oddity

Two full P-AIRCARS runs used 3C444, one in Stokes I only and one with
polarisation calibration. They are compared with the gallery maps (Cen A).
At 108 and 160 MHz the maps agree with the Cen A maps (peak 0.93–1.04 MK
against 0.90–1.03 MK). At 217 and 240 MHz the Sun is nearly blank: 0.003 MK
against 1.2–1.5 MK, about 400 times too faint.

![Maps: Cen A against 3C444](../figures/quiet2015/dec1_3c444/dec1_3c444_vs_cena.svg)

*Left: the gallery map (Cen A). Middle: 3C444, Stokes I. Right: 3C444 with
polarisation calibration. Same colour scale, 0–1.4 MK.*

All 24 channels of the Stokes I run, with AIA 193 Å and every band's 50 %
contour in the first panel:

![All 24 channels, 3C444, Stokes I run](../figures/quiet2015/dec1_3c444/dec1_3c444_nopolcal_I.png)

*Stokes I run (no polarisation calibration). Good at 79–120 and 160–161 MHz;
patchy at 131–146 MHz; nearly blank above 175 MHz.*

The same for the run with polarisation calibration:

![All channels, 3C444, polarisation run](../figures/quiet2015/dec1_3c444/dec1_3c444_polcal_I.png)

*Polarisation run, Stokes I shown. 22 of 24 channels have an image (none at
119.03 and 161.28 MHz). Besides the failures of the Stokes I run, 107.52 MHz is
empty and 131.84 MHz is far too bright (12.9 MK).*

The polarisation run's losses at 107.52, 119.03, 131.84 and 161.28 MHz are not
studied here. At 107.52 MHz self-calibration converged (dynamic range 590), yet
the final image has no Sun (peak 5 Jy/beam against 765 at 108.80 MHz), and
P-AIRCARS's disk detection then correctly finds no disk.

### B2. The gains are wrong

We compare the bandpass gains P-AIRCARS solved from each calibrator. The same
tiles on the same day should give about the same gains.

![Bandpass gain per frequency, both calibrators](../figures/quiet2015/dec1_3c444/walkthrough/dec1_3c444_W1_gains.svg)

- 79–120 MHz: the two agree within 2 %.
- 160 MHz: within 7 %.
- 131–146 MHz: the median is close, but the tiles scatter widely (10–90 %
  range 0.3–4.6 against 1.0–1.5 for Cen A).
- Above 175 MHz: the 3C444 gains are 5 to 34 times larger.

### B3. The telescope did not change

Could the telescope itself have changed between 01:02 and 07:04? We compare the
raw data of the two scans, before any calibration.

![Gain ratio against raw signal ratio](../figures/quiet2015/dec1_3c444/walkthrough/dec1_3c444_W2_raw_vs_gain.svg)

The raw autocorrelations (each tile's total power) differ by at most a factor
of 2, smoothly across frequency. The cross-correlations are lower in the 3C444
scan, as expected for a fainter calibrator. Nothing jumps by 30. So the
3C444 gains are a wrong solution, not a real change in the telescope.

### B4. Where the Sun was

![Sky at the two calibrator scans](../figures/quiet2015/dec1_3c444/walkthrough/dec1_3c444_W3_sky.svg)

*The sky seen from the MWA. Centre: zenith. Edge: horizon.*

During the 3C444 scan, 3C444 was in the east at 51° elevation and the Sun in
the west at 48°, 81° apart. During the Cen A scan the Sun was also up, in the
east at 49°, 43° from Cen A.

### B5. The Sun is in the 3C444 data

We calibrated the 3C444 scan with the good Cen A gains and imaged half the sky
around 3C444. If the Sun leaks in, it must show up at its position.

![Half-sky images of the 3C444 scan at 108, 179, 217, 240 MHz](../figures/quiet2015/dec1_3c444/dec1_3c444_allsky.png)

*Top: half the sky (dashed line: horizon). Middle: 16° around the Sun.
Bottom: 16° around 3C444. Same colour scale in each column.*

![Half-sky images at 132, 145, 161 MHz](../figures/quiet2015/dec1_3c444/dec1_3c444_allsky_103-104_113-114_125-126.png)

Brightest point within 1.5° of each source (image units):

| MHz | Sun | 3C444 | Sun / 3C444 | 3C444 calibration |
|---|---|---|---|---|
| 108 | 8 | 45 | 0.2 | works |
| 132 | 196 | 37 | 5.3 | fails |
| 145 | 156 | 32 | 4.9 | fails |
| 161 | 9 | 29 | 0.3 | works |
| 179 | 532 | 25 | 21 | fails |
| 217 | 2887 | 96 | 30 | fails |
| 240 | 2082 | 100 | 21 | fails |

At 132 MHz and above 175 MHz, the brightest point of the whole half sky lies
0.2° from the Sun. Where the Sun is brighter than 3C444, the calibration
fails. Where it is fainter, the calibration works. No exception in seven bands.

### B6. Why the Sun gets in: the tile beam (not confirmed)

This step uses a rough tile model (dipole grid, ground plane, simple dipole),
not the full MWA beam model. It also wrongly predicts some leakage at
79–98 MHz, where calibration works. So it is a likely mechanism, not a finding.

![Rough tile beam for both pointings](../figures/quiet2015/dec1_3c444/walkthrough/dec1_3c444_W4_beam.svg)

- 3C444 pointing (top): at 217 MHz a grating lobe falls almost on the Sun
  (45 % of the main lobe). At 145 MHz the Sun sits in a sidelobe (4 %). At 108
  and 161 MHz it sits near a null.
- Cen A pointing (bottom): the Sun is in weak sidelobes only (0.05–2 %). Cen A
  is also much brighter than 3C444. Both would explain why Cen A works.

## What we take from this

- A calibrator scan taken while the Sun is up can be spoiled by the Sun, even
  80° away, when the tile beam happens to put a lobe on it.
- This is a bad choice of scan, not a problem of 3C444 as a source.
- Two quick checks catch it: compare the gains with another calibrator, or
  image the calibrator scan over half the sky and look at the Sun.

## Corrections to my earlier report

- I wrote that during the Cen A scan the Sun was behind the tile, 142° away.
  That is wrong. It was up, 43° from Cen A (B4). Why Cen A still works is
  explained in B6, but not tested.
- My first leakage test looked for the Sun at the wrong position. I had taken
  its direction as seen from the centre of the Solar System, which lies near
  the Sun. This is fixed; all numbers here use the Sun's direction from Earth.

## Not confirmed

- That the grating lobe and sidelobes are the path (B6): rough beam model only.
- Why Cen A works with the Sun 43° away: not imaged.

## Open questions

- Does a half-sky image of the Cen A scan show the Sun, and how bright?
- Is there another calibrator scan on 1 December 2015 with the Sun in a
  beam null? The rough beam model can rank candidates before any run.

## Where it is in the code

| What | Where |
|---|---|
| Gains per calibrator | `scripts/calculon/dec1_3c444/cmp_bcal.py` |
| Raw signal levels | `scripts/calculon/dec1_3c444/raw_levels.py` |
| Calibrate the 3C444 scan with Cen A gains | `scripts/calculon/dec1_3c444/calcopy.py` |
| Half-sky images (wsclean) | `scripts/calculon/dec1_3c444/allsky.sbatch` |
| Half-sky figures | `scripts/dec1_3c444_allsky.py` |
| Rough tile beam | `scripts/calculon/dec1_3c444/tile_beam.py` |
| Walkthrough figures | `scripts/dec1_3c444_walkthrough_figs.py` |
| Map comparison | `scripts/dec1_3c444_aia24.py` |
| P-AIRCARS sky model | `import_model.py` in P-AIRCARS (`hyperdrive vis-simulate` of GGSM) |
