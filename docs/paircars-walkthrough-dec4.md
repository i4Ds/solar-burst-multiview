# P-AIRCARS calibration walkthrough, 4 December 2015

This document goes with the notebook `walkthrough/paircars_walkthrough.ipynb`.
The notebook redoes every calibration step of P-AIRCARS 3.0.7 one at a time.
It uses the same CASA, wsclean, hyperdrive and QuartiCal calls and parameters as the pipeline.
After each step it plots what changed and compares the result with the products the pipeline kept.
This document explains each step in words: what it does, why, which numbers it uses, and what we found odd in it.

The order follows the paper that describes the pipeline:
Kansabanik, Bera, Oberoi & Mondal 2023, *Tackling the Unique Challenges of Low-frequency Solar Polarimetry with the Square Kilometre Array Low Precursor: Pipeline Implementation*, ApJS, arXiv:2209.06666 ("the paper").
Each section names the paper section it belongs to.
It also says where the code we ran does something other than what the paper describes.
The earlier walkthrough of the Zenodo sample (Pictor A, 2015-03-27) is [paircars-calibration-walkthrough.md](paircars-calibration-walkthrough.md).

Online copy of this document: https://claude.ai/artifact/2shXZ8iUBdvNvzx5SaBpS2

## What the notebook works on

|  | Sun | Calibrator |
| --- | --- | --- |
| Source | quiet Sun | Centaurus A |
| Obsid | 1133236216 | 1133236576 |
| Time (UT, 4 Dec 2015) | 03:50:00–03:54:52 | 03:55:59–03:57:51 |
| Receiver attenuation (ATTEN_DB) | 14 dB | 1 dB |
| Data | 0.5 s, 40 kHz averaged to 160 kHz | 4 s, 160 kHz |

Only the coarse-channel pair 76-77 is used: 97.28 MHz (channel 76) and 98.56 MHz (channel 77).
This pair shows the problem we found on 11 December.
The two channels agree after the Cen A calibration and after the intensity self-calibration.
The polarisation self-calibration then makes 98.56 MHz too bright (×1.56 in the final 10 s image).
Without it, both are 0.93–0.98 MK.

In the Cen A data, four channels with FM-band interference are flagged: 98.0, 98.16, 98.8 and 98.96 MHz.
That interference is in the Cen A scan only.

The notebook compares against the pipeline run `1133236216_ch76-77_keep` on calculon (11 December 2026).
That run kept every intermediate product:
- the split measurement sets;
- the tables of every calibration round;
- the images of every self-calibration round.

## How to run it

- **Where:** on the Mac, in the Colima container `paircars` (see [paircars-mac.md](paircars-mac.md)).
  The notebook runs inside the container, in a separate env `paircars_nb`.
  That env has the same P-AIRCARS commit as calculon (fd52fd4ce) plus JupyterLab.
  The env `paircars` is not changed.
- **Install:** `walkthrough/mac/setup_nb.sh`.
  **Start:** `walkthrough/mac/jupyter.sh`, then open the link it prints.
- **Data:** copied from calculon to `P-AIRCARS-data/walkthrough/paircars`.
  This holds the Sun and Cen A measurement sets and the kept products of the pipeline run.
- The notebook only reads its inputs.
  Everything it writes goes to `P-AIRCARS-data/walkthrough/paircars/walkthrough/1133236216_ch76-77`.
- A full run takes a few hours, mostly for the 10 intensity self-calibration rounds per channel.
  Each cell can be rerun on its own once the cells above it have run.

## How to read it

Each step names the P-AIRCARS file and line it reproduces, e.g. `calibration.py:977`.
The line numbers refer to `paircars/` in the calculon checkout (fd52fd4ce).
"Notebook: Part n" gives the matching part of the notebook.
"Not confirmed" marks what the code suggests but nobody has tested yet.

| This document | Paper | Notebook |
| --- | --- | --- |
| 1. Measurement equation | §3 | — |
| 2. Bad data and flags | §4.1.1, §5 | Part 1 |
| 3. Flux-density calibration with Cen A | §4.1.5 | Part 2 |
| 4. Reference times: the self-calibration data | §4.1.2, §4.1.3 | Part 3 |
| 5. Intensity self-calibration, G | §3 step 1, §4.1.4, §6.1 | Part 4 |
| 6. Bandpass self-calibration, B | §3 step 2 | Part 4 (a&p rounds) |
| 7. Polarisation calibration, Kcross, E, D | §3 step 3 | Part 5 |
| 8. Imaging block | §4.2, §6.2 | Part 6 |
| 9. The two channels through the pipeline | — | Part 7 |

## 1. The measurement equation (paper §3)

Each visibility V′ᵢⱼ that the array measures is the true visibility Vᵢⱼ seen through the 2×2 Jones matrices of the two tiles:

V′ᵢⱼ = Jᵢ Vᵢⱼ Jⱼ† + noise

The paper splits each Jones matrix into five terms:

Jᵢ(ν, t, l) = Gᵢ(t) · Bᵢ(ν) · Kcross(ν, t) · Dᵢ(ν, t) · Eᵢ(ν, t, l)

The table shows where each term is found in this run.

| Term | Meaning | Found in this run by |
| --- | --- | --- |
| Gᵢ(t) | time-dependent gain of each tile (instrument and ionosphere) | Cen A bandpass first (§3), then intensity self-calibration, one solution per minute (§5) |
| Bᵢ(ν) | bandpass of each tile | Cen A bandpass, carrying the absolute flux scale (§3), then bandpass self-calibration (§6) |
| Kcross(ν) | phase between the X and Y feeds, common to all tiles | Cen A, from the XY and YX correlations (§3.5) |
| Eᵢ(ν, t, l) | primary beam of the tile, direction-dependent | FEE beam model, in the image plane (§7, §8.5) |
| Dᵢ(ν, t) | error of the beam model, incl. polarisation leakage | QuartiCal polarisation self-calibration (§7) |

The paper lists three calibration steps: intensity self-calibration (G), bandpass self-calibration (B), and polarisation calibration (Kcross, E, then D).
In this run, Cen A comes first and sets the flux scale (paper §4.1.5).

## 2. Bad data and flags (paper §4.1.1, §5)

*Notebook: Part 1.*

The paper finds bad data with a dynamic spectrum of rₐ.
rₐ is the mean amplitude on the longest 10 % of baselines divided by that on baselines shorter than 20 m.
It flags with its own flagger, ankflag.
The steps the notebook reproduces do not compute rₐ.
They flag with CASA (`tfcrop`, `rflag`, `extend`) and with P-AIRCARS's uv-bin flagger.

Before any calibration, P-AIRCARS reads three things from the metafits and the measurement sets: the receiver attenuation, the bad tiles and the averaging.

**Receiver attenuation.** The Sun is observed with 13 dB more attenuation than Cen A (14 dB against 1 dB), so that the receivers do not saturate.
All the calibration solved on Cen A therefore has to be scaled by those 13 dB before it is applied to the Sun (section 3.6).
This single number sets the absolute flux scale of every solar image.

**Bad tiles.** The metafits lists 11 tiles flagged by the observatory: Tile034, 075, 102, 107, 121, 142, 144, 153, 157, 163 and 166.

**Raw spectra.** The notebook plots the raw amplitude on baselines of 10–100 m.
The quiet Sun is about 30′ across, so these baselines barely resolve it, and their amplitude follows the total flux.
Before calibration the numbers are in correlator units, not Jy.

**Averaging** (`master_flow.py` 875–950).
P-AIRCARS chooses the averaging so that bandwidth and time smearing stay small out to twice the solar diameter.
It caps the averaging at 160 kHz and 2 s.
Here that means:
- no channel averaging, because the data are already at 160 kHz;
- 2 s in time, for the target data only (section 8);
- 8 integrations of 0.5 s (4 s) cut at each end of a scan ("quack"), where the data are often bad.

**Reset of flags and weights** (`master_flow.py:954`, `casatasks.py:39`).
Before any calibration, P-AIRCARS unflags the whole input MS and sets all weights to 1, unless the MS carries a `.reset` marker.
For the Sun this removes every flag in the raw data (15.4 % of the data), including the 11 tiles the observatory flagged.
Those tiles therefore take part in the whole self-calibration (sections 5–7).
They are flagged again only in the target data (section 8.3), and then only where they are ANTENNA1.
The Cen A copy carries `.reset`, so its flags, including the four interference channels, are kept.
The pipeline does this in place on its input.
The keep run used a copy of the Sun MS for that reason, and the notebook does the same.

What this changes: the notebook first ran without the reset, with the 11 tiles flagged.
The self-calibration then gave the same flux (within 1 %) but a larger beam (337″ against 310″) and a 16 % higher peak.

## 3. Flux-density calibration with Cen A (paper §4.1.5)

*Notebook: Part 2.*

The paper uses a calibrator observation for the absolute flux scale, if one exists "with the same spectral and attenuation configuration" as the Sun.
Here the attenuation differs (1 dB against 14 dB).
The code accepts the calibrator and corrects for the difference (section 3.6).

The Cen A calibration yields two tables per coarse channel:
- a bandpass: one complex gain per tile, channel and feed;
- a cross-hand phase: one phase per channel, common to all tiles.

The bandpass carries the absolute flux scale to the Sun.

### 3.1 Split one MS per coarse channel

`do_target_split.py`, `casatasks.py:196`.

- **Channels:** each coarse channel has 8 channels of 160 kHz.
  The first and the last are dropped (filter roll-off), which leaves 6: `0:1~6` for channel 76 and `0:9~14` for channel 77.
- **Time:** `get_timeranges` drops 9 integrations (quack + 1) at each end and keeps the rest as one range, 03:56:39–03:57:11.
  The calibrator is averaged to 10 s.
- Weights are set to 1 (`initweights`) and exact zeros are flagged (`clip`, `clipzeros`).

### 3.2 Flag the calibrator

`flows.py` 337–380, `pipeline/flagging.py`. In this order:

1. **Bad tiles** from the metafits (`utils/flagging.py:123`, `flag_badants`).
2. **Zeros** (`clip`).
3. **tfcrop:** outliers above 5σ in time and in frequency, against a line in time and a polynomial in frequency.
4. **extend:** a time or a channel that is more than 80 % flagged is flagged whole, in all four correlations.
5. **uv range:** the sky model (GLEAM-X) is only valid between 112 m and 3000 m.
   The code turns that into 36.3–972.8 λ, using channel 76, and flags shorter baselines (`basic_cal.py:702`).

Two things in this step look wrong in the code:

- `flag_badants` flags a bad tile only on rows where it is ANTENNA1.
  Rows where it is ANTENNA2 stay unflagged.
  The notebook plots both fractions per tile.
- Channel 77 reuses the λ range computed for channel 76.
  At 98.56 MHz that is 1.3 % shorter in metres, a negligible difference here.

### 3.3 The sky model of Cen A

`import_model.py:51`, `import_hyperdrive_model`.

P-AIRCARS does not use a flux-density standard for Cen A.
Instead, hyperdrive (`vis-simulate`) predicts the visibilities of the 1000 brightest sources of the GLEAM-X sky model (`GGSM.txt`).
It does so through the MWA tile beam (FEE model), at 160 kHz and 10 s.
The result is copied into MODEL_DATA row by row.
The model is therefore the *apparent* sky: Cen A and the rest of the field as the tiles actually see them, in all four correlations.

Not confirmed: hyperdrive is not given the start time of the split data.
It may simulate from the start of the observation (03:55:59), while the split data start at 03:56:39.

### 3.4 Bandpass, round 1

`basic_cal.py` 112–163 and 296–482.

One complex gain per tile, channel and feed is solved over the whole 32 s against the model.
There is no gain solution first.
Settings: uv range 36.3–972.8 λ, `solint = inf`, the reference tile is the first tile with data, `solnorm = False`, `minsnr = 3`.

The table is applied.
The residual (corrected data minus model) is then flagged with `rflag` at 6σ, followed by `extend`.

Round 1 exists only to find bad data.
Its post-calibration flagging (`single_ms_flag` with `restore_flag = True`, `pipeline/flagging.py:121`) first **removes all flags** in the MS.
It then flags only what rflag finds.
The bad-tile, tfcrop and uv-range flags of 3.2 are lost, and so are the four interference channels we flagged by hand.
This is the most likely reason why 98.795 MHz ends up only 4 % flagged in the pipeline's calibrator MS, although it was 100 % flagged in the input.
The notebook plots the flags per channel before and after.

### 3.5 Bandpass, round 2, and the cross-hand phase

`basic_cal.py`, `crossphasecal.py:168`.

Round 2 solves the bandpass again, from the raw data (round 1 only changed the flags).
It then measures the **cross-hand phase**, Kcross: the phase difference between the X and the Y feed.
There is one value per channel, the same for all tiles.
It is taken from the XY and YX correlations against the model, which assumes Cen A is unpolarised.
It is stored as a B-type table, `kcrosscal`.
No polarisation leakage is solved on Cen A.

### 3.6 Join the two channels and scale for the attenuation

`calibration.py:154` and `:1089`.

- **`interpolate_bpass`** joins the tables of channels 76 and 77 (12 channels).
  Every flagged entry is filled by linear interpolation across frequency, separately in real and imaginary part, and all flags are cleared.
  A tile that is flagged everywhere gets the gain 1.
- **`scale_bandpass`** multiplies all gains by 10^(−13/20) = 0.224.
  Applying the table divides the visibilities by |g|², so the Sun's data go up by 1/0.224² = 19.95.
  That is exactly the 13 dB of extra attenuation.

The result, `calibrator_1133236576_ch_<c>.bcal.att14.0`, is what is applied to the Sun, together with the cross-hand-phase table.

## 4. Reference times: the data for self-calibration (paper §4.1.2, §4.1.3)

*Notebook: Part 3.*

The paper chooses a reference time and frequency (RTF) for the gain solutions, using the dirty image with the highest dynamic range.
For bandpass and polarisation it chooses a quiet-Sun time (BPRT, T_B between 10⁵ and 10⁶ K).
The steps the notebook reproduces do not search for these times.
Each coarse-channel pair is calibrated on its own.
The self-calibration uses five 0.5 s snapshots spread over the whole scan, one per minute, and not the 10 s you ask to image.
On 4 December the Sun is quiet during the whole scan, so every snapshot meets the paper's BPRT condition.

### 4.1 Five snapshots, one per minute

`do_target_split.py`, `ms_metadata.py:66`.

After the quack cut, `get_timeranges` takes one 0.5 s integration every 60 s (the gain solution interval), for at most 240 s.
That gives 03:50:05.75, 03:51:05.75, 03:52:05.75, 03:53:05.75 and 03:54:05.75.
Each solution interval of the self-calibration therefore contains exactly one snapshot.

The phase centre is then moved to the Sun with `chgcentre` (`move_to_sun`).
The solar position is astropy's apparent Sun at the middle of the data.

### 4.2 Apply the Cen A tables

`do_apply_basiccal.py:171`.

The attenuation-scaled bandpass and the cross-hand phase are applied (`applycal`, linear interpolation, `calflag`, weights unchanged).
The data are now in Jy on the Cen A scale, which is the GLEAM-X flux scale.

P-AIRCARS has a second flux scaling, the MWA reference bandpass.
Because the MS is marked as calibrated, it skips it (`fluxscale_mwa = False`, `do_selfcal.py:226`).
The Cen A tables are the only absolute flux reference in this run.

## 5. Intensity self-calibration, G (paper §3 step 1, §4.1.4, §6.1)

*Notebook: Part 4.*

`do_selfcal.py:73`, `selfcal_utils.py:1239` (`selfcal_round`).

Ten rounds correct the antenna gains on the Sun itself.
Each round goes image → model → solve → apply.
The gains are normalised so that the Cen A flux scale is kept.
After this part, the 98.56 / 97.28 MHz flux ratio is 0.99 in the pipeline run.

### 5.1 Imaging parameters

The Cen-A-calibrated data are copied into a new MS (`split`, datacolumn corrected).
From now on, its DATA column holds the calibrated data.

| Parameter | 97.28 MHz | 98.56 MHz |
| --- | --- | --- |
| Pixel (3 per PSF) | 88.3″ | 87.1″ |
| Image size | 224 × 224 | 224 × 224 |
| Multiscale scales (pixels) | 0, 3, 9, 13 | 0, 3, 9, 14 |
| Scale bias | 0.6 | 0.6 |
| Solve uv range | 10–972.8 λ | 10–985.6 λ |

The paper excludes baselines below 3 λ by default, to keep out the Galactic diffuse emission (§6.1).
This run uses 10 λ.

### 5.2 Starting model and alignment (paper §4.1.4)

`selfcal_utils.py:199` and `:251`.

Self-calibration loses the absolute position.
The paper restores it by aligning the radio disc with the optical disc: the centre of mass of the region above 20σ is shifted to the phase centre.

The code we ran starts from a model instead of an image.
The model is a Gaussian at the phase centre, with an FWHM equal to the diameter of the radio Sun.
Its flux comes from a quiet-Sun polynomial in frequency (about 28 kJy here).
A phase-only `gaincal` on baselines shorter than 100 λ lines the data up on it.
This only centres the first image and the mask; round 0 then solves again from scratch.

The mask is a circle of 50′ radius around the peak of the dirty image (`image_utils.py:19`).
All cleaning stays inside it.

### 5.3 One round

1. Clear the model, unless the round continues the previous clean (`-continue`).
2. **wsclean** images CORRECTED_DATA inside the mask, down to the round's threshold (5, 4 or 3σ).
   It writes the clean model into MODEL_DATA.
   Phase-only rounds also use `-no-negative`.
3. From round 5 on, after the imaging: restore the flags saved before the previous round's uv-domain flagging, so the gains are solved without them (`selfcal_utils.py:1667`).
   The image itself is still made with those flags in place.
4. **gaincal** against that model, always from DATA.
   Solutions are not cumulative: each round's table is complete on its own.
   There is one solution per 60 s, which means one per snapshot, with `solnorm = True`.
5. **rflag** on the gain table (5σ).
   Then each feed's gains are **divided by their median amplitude** (`selfcal_utils.py:1820`).
   This is what keeps the Cen A flux scale: self-calibration may change the shape of the image, not its total flux.
6. In amplitude-and-phase rounds, also a **bandpass** (section 6).
7. **applycal** (`calonly`) into CORRECTED_DATA, then flag zeros.
8. From round 4 on: save the flags, then **uv-domain flagging** of the residual (`selfcal_utils.py:154`, `:2095`).
   This works per time, channel and correlation, in log-spaced uv bins, at 10, 7, then 5 times the median absolute deviation.

The notebook first restored the flags *before* the imaging.
Channel 77 then differed from round 5 on (28.1 kJy against the pipeline's 25.4 kJy).
With the order above, the notebook follows the code.

### 5.4 The schedule (paper §6.1)

The pipeline decides when to switch from phase-only to amplitude-and-phase, and when to lower the threshold, from the image's dynamic range (`do_selfcal.py` 418–776).
The notebook replays the schedule the pipeline logged, so both make the same choices.

| Rounds | Solve | Clean threshold | uv-domain flagging | Flags restored before the solve |
| --- | --- | --- | --- | --- |
| 0–3 | phase only | 5σ | no | no |
| 4 | amplitude + phase | 4σ | yes | no |
| 5–6 | amplitude + phase | 4σ | yes | yes |
| 7–9 | amplitude + phase | 3σ | yes | yes |

The paper's Table 1 starts the threshold at 9–11σ and stops at 6–7.9σ, depending on the quality and robustness factors.
The code we ran goes from 5σ to 3σ.
Not confirmed: whether the paper's σ and the code's σ are measured the same way.

The tables of round 9 are the ones applied to the target in section 8: one gain table and one bandpass per channel.

## 6. Bandpass self-calibration, B (paper §3 step 2)

*Notebook: Part 4, the amplitude-and-phase rounds.*

The paper solves the bandpass of each coarse channel on the Sun.
It assumes that the integrated solar flux density is constant across a coarse channel.
In the code we ran, this happens inside the intensity self-calibration, in every amplitude-and-phase round (rounds 4–9).
After the gain solve, a `bandpass` with `solint = inf` and `solnorm = True` is solved against the same model.
It is flagged and divided by its median amplitude per feed, like the gains (5.3, step 5).
`solnorm = True` and the median division leave the total flux of the channel unchanged.
Only the shape across the 6 channels changes.

## 7. Polarisation calibration, Kcross, E, D (paper §3 step 3)

*Notebook: Part 5.*

`do_selfcal.py:788`, `selfcal_utils.py`, `calibration.py:977`.

The paper first corrects Kcross and E, which are found independently.
Kcross comes from Cen A (3.5); E is the FEE beam model.
It then solves the remaining error D with a perturbative self-calibration.

This is the step that makes 98.56 MHz too bright.
In the pipeline run, the 98.56 / 97.28 MHz flux ratio is 0.99 in the image of polarisation round 0.
It jumps to 1.26 in round 1 and stays at 1.27 to the end of the self-calibration.

### 7.1 One round

The intensity-calibrated data are copied into a new MS. Each round then:

1. **Images I, Q, U and V** with wsclean, down to 3σ.
2. **Corrects the primary beam** (E) of the image and of the model (`run-mwa-singlepbcor`, FEE beam).
3. **Measures the leakage** (`calc_leakage`, `selfcal_utils.py:344`).
   On the disc, where I is above 10σ and T_B is at most 1 MK, the medians of Q/I, U/I and V/I are taken as instrumental leakage from I.
4. **Subtracts the leakage** from Q, U and V in the image and the model (`correct_leakage`, `:455`).
   Stokes I is not changed.
   Model Q, U and V below the noise are set to zero, so the quiet-Sun model is almost pure Stokes I.
5. Puts the beam back (`--restore`), writes the planes into wsclean's model files, and runs **wsclean `-predict`**.
   This fills MODEL_DATA in all four correlations.
6. **Solves with QuartiCal** a term `D` of type `complex`: a full 2×2 complex Jones matrix per tile.
   There is one per 240 s and 160 kHz, on 30.8–3000 m.
   The paper's D is a small error on the beam model.
   A full complex Jones matrix, however, also contains the amplitude and phase of each feed, so this is a complete gain solve.
7. **Flags the table** (`flag_quartical_table`): solutions more than 10σ above the median are replaced by the identity.
8. **Normalises the table** (`quartical_matrix_normalize`, Kansabanik et al. 2022 eq. 21). See 7.2.
9. **Applies it** with QuartiCal: J⁻¹ V J⁻ᴴ into CORRECTED_DATA.

After rounds 1–2 the per-tile solutions settle.
The pipeline then copies CORRECTED into DATA and solves one Jones matrix for the whole array in rounds 3–7 (`D.solve_per = array`).
The final table is the round-1 per-tile table times the round-7 array table.
Not confirmed: the round-2 per-tile table is the one applied to the data, but the round-1 table is the one kept for the target.

### 7.2 Why the normalisation makes the image brighter

The normalisation finds the one 2×2 matrix A that brings all tiles' Jones matrices gᵢ closest to the identity, and multiplies every tile by it:

```latex
A = \arg\min_A \sum_i \left\| g_i A - \mathbb{1} \right\|^2
```

This sets the least-squares *average* Jones matrix to 1.
It does not keep the typical gain amplitude at 1.
In the simplest (scalar) case, A = mean(g*) / mean(|g|²).
When the gains scatter in amplitude or in phase, mean(|g|²) is larger than |mean(g)|².
The normalised amplitudes then come out below 1.

Applying the gains divides each visibility by gᵢ gⱼ*.
A median |g| below 1 therefore raises the flux by about 1/|g|².

|  | 97.28 MHz | 98.56 MHz |
| --- | --- | --- |
| Median \|g\| after normalisation | 0.955 | 0.885 (XX) |
| Range of \|g_xx\|, 5–95 % |  | 0.33–1.22 |
| Flux change when applied, round 0 | ×1.09 | ×1.22 (XX), ×1.11 (YY) |

The later rounds keep this level.
Each round predicts its model from the image of the already brightened data, so the solve has no reason to bring it down.

The intensity self-calibration does not have this problem.
It divides each feed's gains by their median amplitude (5.3, step 5).

Not confirmed: why the 98.56 MHz gains scatter so much more than the 97.28 MHz ones.

### 7.3 What the notebook does here

The notebook redoes polarisation round 0 in full.
It keeps the QuartiCal table after each of the solve, the flagging and the normalisation, and shows histograms of |g| for each.
It then applies the table and measures the flux change on short baselines.

As an experiment that is not part of P-AIRCARS, it also applies the same table after dividing each feed's gains by their median amplitude, as the intensity self-calibration does.
If the normalisation is the cause, the flux should then stay where it was.

Rounds 1–7 are shown from the pipeline's kept products: the Stokes I flux and the measured leakage per round.

## 8. Imaging block (paper §4.2, §6.2)

*Notebook: Part 6.*

The tables found so far are applied to the full scan at 2 s resolution.
One 10 s image per channel is made at the time of the AIA 193 Å image (03:52:26.5–03:52:36.5 UT).

The paper's single imaging block first makes a shallow image (10σ).
It compares that image's dynamic range with the one reached during calibration.
If the dynamic range is too low, it calibrates again before the deep image.
The notebook reproduces the single wsclean call the pipeline logged for this image.

### 8.1 Split

`do_target_split.py`.
The whole scan after the quack cut, 03:50:05–03:54:47:
- is averaged to 2 s;
- keeps the same 6 channels per coarse channel;
- has its phase centre moved to the Sun.

The pipeline splits long scans into chunks of at most 240 s.
Here int(282 s / 240 s) = 1, so it makes a single MS.

### 8.2 Apply the calibration

`do_apply_basiccal.py`, `do_apply_selfcal.py`.

1. The Cen A bandpass (×0.224) and cross-hand phase (`calflag`).
   The corrected data are copied into a new MS, so DATA = Cen-A-calibrated.
2. The round-9 intensity self-calibration tables (G and B, `calonly`).
   The gain has one solution per 60 s and is interpolated linearly in time between the snapshots.
   The bandpasses of the two channels are first joined and interpolated, as for Cen A.
3. QuartiCal applies the final polarisation table (D) in place on CORRECTED_DATA.

In step 2 the notebook uses its own round-9 tables.
In step 3 it uses the pipeline's final polarisation table, because section 7 only redoes round 0.
It keeps a copy of the data before step 3, to image the same 10 s without the polarisation correction.

### 8.3 Flag (paper §5)

`flows.py:1779`, `pipeline/flagging.py`, `uvflagger.py:239`.

1. Bad tiles (again only where the tile is ANTENNA1).
2. 4 s at each end of the scan.
3. Zeros.
4. The uv-bin flagger on CORRECTED_DATA.
   It works per time, channel and correlation, in 50 log-spaced uv bins (metres), at 20, 15 and 10 times the median absolute deviation.

### 8.4 Image (paper §6.2)

`do_imaging.py`. The wsclean command is the one the pipeline logged:

| Parameter | Value (98.56 MHz) |
| --- | --- |
| Image | 294 × 294 pixels of 65.3″ (4 per PSF) |
| Weighting | Briggs 0 |
| uv range | 10–947 λ |
| Taper | Tukey, 119 λ |
| Time | `-interval 70 75`: 5 × 2 s, 03:52:25.5–03:52:35.5 |
| Frequency | all 6 channels in one plane |
| Stokes | I, Q, U, V imaged separately |
| Clean | multiscale 0, 4, 7 pixels; `-auto-threshold 1`, `-auto-mask 1.1`, no mask file |

At 97.28 MHz the pixel is 66.2″, the uv range 10–934.8 λ and the taper 117.8 λ.

### 8.5 Primary-beam correction (E)

`single_image_mwapbcor.py:35` (`get_pbcor_image`).

The FEE tile beam (hyperbeam) is used for the sweet-spot pointing, with all dipoles at unit gain, at the start time of the observation.
It is interpolated over the sky and applied as a full Jones matrix per pixel, J⁻¹ B J⁻ᴴ.
No leakage is corrected in the image, because the polarisation self-calibration already did that.
The beam gain at the Sun is about 0.96 in both channels, so this step hardly changes the ratio between them.

### 8.6 Helioprojective map

`make_data_products.py`, `mwa_ploting_utils.py:708` and `:814`.
The RA/Dec header is converted to helioprojective coordinates as seen from the MWA.
The map is rotated by the solar P angle so that north is up.
It is saved as `*_HPC.fits` in Jy/beam.

## 9. The two channels through the pipeline

*Notebook: Part 7.*

The 98.56 / 97.28 MHz ratio stays at 0.99–1.01 through every step except the polarisation self-calibration.
The values below are from the pipeline runs on calculon.
The notebook prints the same table from its own run at the end.

| Step | 98.56 / 97.28 MHz flux |
| --- | --- |
| After the intensity self-calibration (4 min of snapshots) | 0.99 |
| Polarisation self-calibration, image of round 0 | 0.99 |
| Polarisation self-calibration, image of round 1 | 1.26 |
| End of the polarisation self-calibration (round 7) | 1.27 |
| Final 10 s image, with polarisation self-calibration | 1.47 (41.39 / 28.07 kJy; peaks 1.54 / 1.05 MK) |
| Final 10 s image, without polarisation self-calibration | 1.01 (26.62 / 26.39 kJy; peaks 0.93 / 0.98 MK) |

Across all 24 coarse channels, the polarisation self-calibration raised the flux within 2 R☉:
- by ×1.56 at 98.56 MHz;
- by ×1.12 and ×1.07 at 160.00 and 161.28 MHz;
- by 2–10 % at the other channels below 125 MHz.

From 131 to 241 MHz it changed the flux by less than 7 %.
The images without it are on the 4 December page of the quiet-Sun gallery.

## Found in the code, not confirmed by a test

- The reset at the start unflags the whole Sun MS, including the 11 tiles the observatory flagged (section 2).
  The notebook shows the effect on the beam and the peak, but whether this is intended is not known.
- `flag_badants` flags a bad tile only where it is ANTENNA1 (3.2 and 8.3).
- The round-1 post-calibration flagging of Cen A first removes all flags, including the hand-flagged interference channels (3.4).
- The Cen A model may be simulated from the start of the observation rather than of the split data (3.3).
- The polarisation self-calibration keeps the round-1 per-tile table for the target, not the round-2 one that was applied (7.1).
- The test that decides when the leakage has converged appears to be inverted.

## Where the code differs from the paper

These are differences between the paper's description and the code we ran (3.0.7).
They are not errors in themselves.

- The paper's calibrator must have the same attenuation as the Sun; the code accepts 1 dB against 14 dB and scales by 13 dB (3, 3.6).
- No rₐ dynamic spectrum and no ankflag in the steps we reproduce; flagging is CASA plus the uv-bin flagger (2, 8.3).
- No search for a reference time; five snapshots, one per minute (4).
- Alignment by a Gaussian starting model at the phase centre, not by the centre of mass of the disc above 20σ (5.2).
- Clean thresholds 5σ to 3σ, not 9–11σ to 6–7.9σ (5.4); shortest baseline 10 λ, not 3 λ (5.1).
- D is solved as a full complex Jones matrix, so it also carries the feed gains (7.1).

## Open questions

- Why do the 98.56 MHz gains scatter so much more than the 97.28 MHz ones (7.2)?
- Would normalising the polarisation solutions by their median amplitude, as the intensity self-calibration does, remove the brightening?
  The notebook's experiment in 7.3 tests this for round 0.
- Whether and how to report the normalisation and the reset to the P-AIRCARS developers is André's decision.
