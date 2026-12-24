# Weak-burst imaging with P-AIRCARS (plan, 11 December 2026)

Goal: apply the weak-burst method of Sharma et al. 2022 (ApJ 937, 99, §4) to
visibilities calibrated by P-AIRCARS, and compare the result with the paper's
CASA imaging on the same scan, band and frames.

Status (19 December 2026): our CASA remake (prep 395643, imaging 395644) completed on
11 December: 592 CASA frames of the residual, none skipped; 5,904 samples
newly flagged by the residual step (window with too few valid samples).
Examined on 19 December against the Sharma's residual maps (section at the end). Our P-AIRCARS run 395664: P-AIRCARS intensity self-cal succeeded
(dynamic range 431) and applycal completed, then the job crashed in the
residual step (python-casacore loaded next to casatools in one process:
`free(): invalid pointer`). The residual now runs in its own process; our P-AIRCARS run
resubmitted as 423274, self-cal tables kept. 423274 ended 19 Dec 16:02
(local) with P-AIRCARS reporting "No image is made" (log
`~/mwa/logs/wb-routeC_423274.log`). WSClean itself did run with the P-AIRCARS
settings (26.8″ pixels, 720², Briggs 0, auto-mask, column RESIDUAL_DATA) and
wrote all 592 frames, `imaging_C-t0000…t0591-image.fits`, in the work folder
`/scratch/andre_csillaghy/mwa/weakbursts/1133148288_187-188/`; the P-AIRCARS
step after WSClean did not find them (cause not checked). Compared on 20 December
(section at the end): 19 bursts in common. The bandpass self-cal table
raised the flagged fraction from 39.5% to 54.8%: to check.

**Decision (André, 11 December 2026):** option b, comparing our CASA remake against
our P-AIRCARS run. Both start from Rohit's calibrated measurement set
`new_ms/239MHz/1133148288_187-188.ms`. No ASVO request. First run: 240 MHz,
scan 1133148288 (03:24:31–03:29:27).

## The paper's method (§4), in five steps

1. Per baseline, channel and correlation: remove outliers beyond 5σ, then
   subtract a 15 s running median from Re and Im separately. The remainder is
   the impulsive part V_i(t).
2. Image V_i every 0.5 s over the ~2 MHz of each band (CASA). Drop frames whose
   off-Sun noise jumps (~8%). Convert to T_B (Mohan & Oberoi 2017).
3. Check that the off-Sun noise falls as 1/√N when N frames are averaged (Fig. 6).
4. A detection is a pixel > 5 σ_map, > 6σ of its own light curve, in a feature
   at least one beam in size. Bursts = separate runs in time, scaled by pixels
   per beam (Figs. 7, 8, 10; Table 2).
5. Duration = consecutive frames above 6σ (§4.4); maps averaged over all frames
   and over bursts only (Figs. 11, 12).

Only step 1 and the imaging part of step 2 depend on the pipeline. Steps 3–5
are the same code (`solarburst.bursts`) for every route.

## The P-AIRCARS route

| # | Step | Tool | Notes |
|---|---|---|---|
| P1 | Calibrator solutions, split target at 0.5 s / 160 kHz, phase centre on the Sun, sidereal correction | P-AIRCARS A1–A4, B1–B3 | No AOFlagger (`no_rfi`). |
| P2 | Intensity self-cal only | P-AIRCARS B4, `int_solint` | No polarisation self-cal: on 4 Dec it changed the flux ×1.09 / ×1.39 between two channels (commit 1150153). |
| P3 | Apply calibrator and self-cal gains to the 0.5 s data | P-AIRCARS C1–C4 → `CORRECTED_DATA` | Gains interpolated linearly in time (see risk 1). |
| P4 | Running-median subtraction on `CORRECTED_DATA`, all four correlations | `solarburst.subtract.running_median` (ours), new column `RESIDUAL_DATA` | Keeping XX, XY, YX, YY gives Stokes V of the bursts as well. Needs vectorising: the current loop is per baseline. |
| P5 | Image `RESIDUAL_DATA` every 0.5 s, Stokes I and V | `run-mwa-imaging --datacolumn RESIDUAL_DATA --timeres 0.5 --pol IQUV`, `--no_multiscale` | Same cell, size and weighting as the P-AIRCARS total-intensity images of the scan. Remove WSClean `-no-negative` (risk 2). |
| P6 | Image `CORRECTED_DATA` at 0.5 s too | same, total intensity | Gives σ_map and flux scale of the full Sun, and a second variant: image-plane subtraction (total frame minus 15 s running median of frames). |
| P7 | Jy/beam → T_B with the beam of each frame | `scripts/pipelines/paircars.py` (Rayleigh–Jeans) | Report bursts in σ_map and Jy too, not only T_B: the paper's T_B carries the unexplained ×9.48 (`imaging.tb_scale`). |
| P8 | Frame rejection, detection, durations, maps | `solarburst.bursts` (fixed, see below) | Same code and thresholds for all routes. |

### Changes needed in `solarburst.bursts` before any comparison

- Minimum feature size = pixels per beam (now 3 pixels, the paper says one PSF).
- Durations (§4.4), noise vs √N (Fig. 6), T_B histogram (Fig. 8).
- A burst catalogue (time, position, peak, size, duration, Stokes V/I) so the
  routes can be cross-matched event by event.

## Comparison

Same scan, same band, same 0.5 s frames:

| Pipeline | Calibration | Subtraction | Imaging |
|---|---|---|---|
| Sharma's residual maps | Rohit's CASA | as published (`Tb_*_sub.p`) | CASA, 200² × 25″ |
| Our CASA remake | Rohit's calibrated MS | our 15 s running median | CASA tclean, superuniform |
| Our P-AIRCARS run | P-AIRCARS self-cal | our 15 s running median (P4) | WSClean via P-AIRCARS |
| Our P-AIRCARS run, image-plane subtraction | P-AIRCARS self-cal | 15 s running median of frames | WSClean via P-AIRCARS |

Measures:

- off-Sun σ_map per frame and its fall with √N (Fig. 6), in Jy/beam;
- detections per band: count, positions (match within one beam and one
  frame), peak in σ_map and in Jy, durations;
- bursts found by one pipeline but not another, each shown as a frame;
- maps of Figs. 7, 11, 12 side by side, with AIA 193 Å;
- Stokes V/I of the matched bursts (our P-AIRCARS run only).

Our CASA remake against Sharma's residual maps isolates the subtraction;
our P-AIRCARS run against our CASA remake isolates calibration and imager;
the two P-AIRCARS variants test visibility- versus image-plane subtraction.

## Risks to check first

1. **Self-cal gain steps.** Intensity self-cal solves amplitude and phase every
   60 s. A step in the gains at a solution boundary is a step in V(t), which a
   15 s median leaves as a residual for ~7 s. Check: residual rms per frame
   against time, with solution boundaries marked. Fixes: linear interpolation,
   or subtract before the self-cal gains are applied (equivalent when the gains
   are constant within 15 s).
2. **WSClean settings for residual images.** P-AIRCARS adds `-no-negative` for
   Stokes I and cleans to 1σ with auto-masking. A residual image is mostly
   noise with both signs; `-no-negative` biases it positive. Run without it, or
   use the dirty image (bursts are near point-like) and compare.
3. **Self-cal absorbing bursts.** A 0.5–4 s burst carries little weight in a 60 s
   solution, but a bright one can. Check: the brightest bursts with and without
   self-cal gains.
4. **Flux scale.** P-AIRCARS has no Haslam/Oberoi flux scale. Compare bursts in
   σ_map first; T_B only after the scale is fixed.

## Data

The paper's six scans (1133148288 … 1133150088) exist on calculon only as
Rohit's calibrated CASA measurement sets; no ASVO conversion of them is on the
NAS (`configs/calculon_obs.csv`). Scan 1133149192 (03:39:35–03:44:31) has
0.5 s conversions (ASVO jobs 1124199, 1124500), but it is the five minutes the
paper left out, so it has no published bursts to compare with.

Options for our P-AIRCARS run:

- **a.** ASVO conversion of one paper scan, 1133148288 (0.5 s, 160 kHz,
  `no_rfi`, ~50 GiB like 1133149192), plus its calibrator: full P-AIRCARS from
  raw, compared with the published bursts.
- **b.** P-AIRCARS self-cal and imaging (B4 onwards) on Rohit's calibrated
  measurement set: no download, but not a full P-AIRCARS run.
- **c.** 1133149192, already on calculon: no download, no published
  bursts (our CASA remake and our P-AIRCARS run only).

First run, whichever option: 240 MHz (the most bursts), one 5 min scan.

## Implementation (11 December 2026)

| Piece | File | State |
|---|---|---|
| Running-median residual (two-pass 5σ clip, flags kept, writes a column) | `src/solarburst/residual.py`; `subtract.running_median` now calls it | tests pass locally and on calculon (`tests/test_residual.py`) |
| Detector: beam-sized islands (`min_pix="beam"`), durations, event catalogue, `floor` for Jy/beam | `src/solarburst/bursts.py` | synthetic test passes; figure defaults unchanged |
| MS preparation on scratch (base, B, C self-cal input, C apply) | `scripts/calculon/weakbursts/prep.py` | |
| Our CASA remake imaging, CASA tclean per 0.5 s, Rohit's 2022 settings from FITS HISTORY | `scripts/calculon/weakbursts/casa_frames.py`, `routeB.sbatch` | submitted: prep 395643, imaging array 395644 |
| Our P-AIRCARS run: P-AIRCARS intensity self-cal only, applycal, residual, `run-mwa-imaging` | `paircars_selfcal.py`, `routeC.sbatch` | submitted: 395664, after prep 395643 |

Facts found on the way:

- Rohit's `1133148288_187-188.ms`: 592 × 0.5 s (03:24:33.25–03:29:28.75),
  64 × 40 kHz (238.72–241.24 MHz), 128 tiles, phased on the Sun, 39% flagged.
  CORRECTED_DATA has his Cen A bandpass (phase only, amplitude 1).
- The published 2022 FITS (`1133148288_187-188.0223.image.FITS`) were made by
  CASA 5.3 `imager::clean`: 1024², 50″, SuperUniform, Hogbom, gain 0.1,
  niter 8000, threshold 0, phase centre of the MS.
- `new_ms/fits_residual/` are CLEAN residuals of those images, not images of
  subtracted visibilities.
- P-AIRCARS self-cal reads the target metafits for the primary beam. The
  1133148288 metafits was fetched from the MWA metadata service (https; the
  http URL returns a 301 page, not the file) into the work folder. Its delays
  and attenuation (14 dB) equal those of 1133149192.
- `run-mwa-selfcal` always runs polarisation self-cal; our P-AIRCARS run calls
  `do_selfcal.main(..., do_polcal=False)`. `run-mwa-imaging` adds
  `-no-negative` for Stokes I (risk 2): our P-AIRCARS run runs it as is first.

## Our CASA remake against Sharma's residual maps (19 December 2026)

Figure: `figures/weakbursts/routeB_vs_paper.png` (`.svg`), made by
`scripts/weakbursts_routeB.py` and `scripts/weakbursts_routeB_fig.py` from a
Sun-centred crop of the 592 our CASA remake frames (`crop_frames.py`, run on calculon).

Measured:

- **The Sun is not at the phase centre.** In Rohit's published image of this
  scan the disk centroid is 1945″ east and 108″ south of the image centre
  (ephemeris: 2058″ east, 7″ south). Our CASA remake frames were re-cropped on the Sun.
- **Our CASA remake:** 592 frames, beam 1.96′ × 1.81′, off-Sun noise 0.0076 Jy/beam,
  flat in time except two single frames. 30 bursts with the PSF size rule,
  most of them near the north-east limb (sky orientation), brightest 63σ at
  03:27:59.75 UT.
- **Sharma's residual maps** (`Tb_20151203_187-188_sub.p`, this scan): 296 frames, i.e.
  1 s, not the 0.5 s of the paper; beam stored 4.55′ × 4.25′ (the published
  FITS of the scan: 3.16′ × 3.10′; paper Table 1: 3.15′ × 3.08′). Every frame
  carries large-scale disk structure (+2500 K north, −1000 K south), and its
  off-Sun noise grows steadily from 0.13 to 1.5 times its median over the
  scan. A 15 s running median would not leave either. Subtraction of one fixed
  reference would; which reference is not confirmed.
- **No burst matches** between the two cubes with the pixel scale used so far
  (25″ for the Sharma's residual maps, as in `maps.load_sub_cube` and Figures 7–12).
- **A transform fits the three brightest our CASA remake bursts:** the Sharma's residual maps's
  pixel 1.8–2.0 times larger than 25″ (45–50″) and a rotation of 16–20°
  (P angle 15.4°, i.e. solar north up): correlation 0.43, 0.28, 0.38 against
  −0.05 for the old assumption. A test against Rohit's total-T_B pickle does
  not decide the scale (0.47 at 50″, 0.43 at 25″). Not confirmed. If it
  holds, Figures 7–12 of the reproduction show the bursts at half their true
  distance from Sun centre.

Size rule (paper §4.3, criterion 3): read literally ("island ≥ one beam") it
leaves 0 bursts in the Sharma's residual maps and 13 in our CASA remake; with 3 pixels, 87 and 14.
`min_pix="psf"` keeps islands at least half the area a point source of the
same peak would have above the same threshold: 78 and 30.

## How Sharma's residual maps were made (found 20 December 2026)

Rohit's folder `/mnt/nas05/data02/rohit/20151203_sub_old/` holds the 2020
work behind the residual maps: for each of the eight paper bands the six scans
merged (`<ch>_merged.ms`), the subtracted data (`_merged_subvs_*.ms`), the
images, and `Tb/Tb_20151203_<ch>_sub.p` (byte-identical to
`20151203_MWA/Tb_new/`). At 240 MHz (`239MHz/*.last`, January–February 2020):

| Step | What was run | Paper |
|---|---|---|
| Subtraction | CASA `subvs`, `mode="linear"`, `subtime1="03:24:36~03:24:37"`, applied in 19 time pieces up to 04:02:29: one fixed second at the start of the first scan is subtracted from all data | §4.1: 15 s running median per baseline |
| Imaging | `tclean` of `187-188_merged_subvs_all_fixvis.ms`, one image per 1 s, natural weighting, 2048² × 50″, Hogbom, niter 20000 | §4.2: 0.5 s; weighting not stated |
| Beam | natural weighting: 4.55′ × 4.25′ (stored in the pickle) | Table 1: 3.15′ × 3.08′ (SuperUniform total images) |

Consequences:

- The fixed reference explains the large-scale disk structure in every map and
  the off-Sun noise growing through the scan.
- The pixel is 50″ (tclean `cell`). Confirmed on 20 December 2026: Rohit's
  own frame plot (`Tb/pngs_240MHz/pngs/contour_0100.png`, 03:26:13) matches
  pickle frame 100 at 50″ and not at 25″. Fixed in `maps.load_sub_cube`
  (docstring), `configs/sharma2022.yaml` (`fig7.cell_arcsec: 50`) and
  `figures.py`; Figures 7, 11 and 12 remade. Figure 9 does not use these maps
  and is unchanged.
- Orientation: at 50″ for both, the three brightest bursts of our CASA remake
  correlate best with Sharma's maps when rotated 20° (correlation 0.42, 0.13
  unrotated). Sharma's maps are therefore close to solar north up (P angle
  15.4°); not confirmed from a script, the one that wrote the pickles was not
  found.
- Still no burst in common between the two detection lists (§4.3 rules). At
  our four brightest bursts, Sharma's map of the same second reads 15–22 ×
  σ_map, but those pixels drift so much over the scan (fixed reference) that
  the peaks reach only about 2.5σ in time, not the 6σ needed. Panel c of the
  figure shows no clear compact source there either. A shared burst is not
  confirmed.
- `applycal.last` applies self-cal tables (`selfsol_soln_1133148288/`) to a
  one-second test set (03:26:27); whether the imaged data were self-calibrated
  is not confirmed.
- A one-hour search of the whole tree timed out (`~/mwa/weakbursts/rohit_scripts.txt`
  on calculon is partial); `20151203_sub_old/` was then read directly.

## Our P-AIRCARS run against our CASA remake (20 December 2026)

Figure: `figures/weakbursts/paircars_vs_casa.png` (`.svg`, numbers in `.json`),
made by `scripts/weakbursts_paircars.py`. Same scan, band and 0.5 s frames;
same detector (§4.3 rules, PSF size rule).

| | Our CASA remake | Our P-AIRCARS run |
|---|---|---|
| Calibration | Rohit's Cen A calibration | P-AIRCARS intensity self-cal |
| Imager | CASA tclean, superuniform, 50″ | WSClean via P-AIRCARS, Briggs 0, 26.8″ |
| Beam | 1.96′ × 1.81′ | 2.36′ × 2.08′ |
| Off-Sun noise per frame (median) | 7.6 mJy/beam | 10.7 mJy/beam |
| Bursts | 30 | 45 |
| Found by both (same frame, < 1 beam) | 19 | 19 |

- The 19 common bursts include all of the brightest ones. Positions agree to
  6–37″ for the bright ones, and peak/σ_map agrees within about 20% (panel f).
- 26 bursts only in our P-AIRCARS run: 11 lie in three frames whose off-Sun
  noise is 1.5–3.9 times the median (frames 83, 578, 579), which the frame
  cut did not drop; 13 lie more than 1500″ from Sun centre.
- 11 bursts only in our CASA remake, at 5–18σ_map.
- P-AIRCARS shifted the whole image: its frames lie 2107″ west and 109″ north
  of where their FITS headers put them (same to ±10″ on six bright bursts).
  Cause, confirmed in the P-AIRCARS code: its self-cal starts from a Gaussian
  Sun at the measurement-set phase centre (`make_qs_model`,
  `msmd.phasecenter(0)`). Its own pipeline normally moves the phase centre to
  the Sun first; we started from Rohit's set, whose phase centre is about
  2000″ off the Sun. A pure shift is exactly an antenna phase, so the images
  are otherwise fine; absolute positions from this run need the shift. The crop
  (`crop_frames.py ... 112 6 0 "imaging_C-t*-image.fits"`) corrects it.
- P-AIRCARS reported "No image is made" after WSClean had written all 592
  frames; cause not checked.

## Who is right? A check in the visibilities (20 December 2026)

Our CASA remake and our P-AIRCARS run share the data, the running-median
subtraction and the detector, so their agreement does not decide between them
and Sharma's residual maps. This check shares none of that: Rohit's calibrated
visibilities (base.ms), averaged over channels, are phased towards each
detected burst and averaged over baselines longer than 100 λ (the smooth disk
drops out). No imager, no CLEAN, no background subtraction. A static
calibration cannot make a 0.5 s spike, so a real burst must give a spike at its
position and time. Controls: the same times at 8 positions two beams away.

Figure: `figures/weakbursts/vis_check.png` (`.svg`, numbers in `.json`), made
by `scripts/weakbursts_vis_check.py` from `vis_reduce.py` output.

| Bursts from | Number | Spike > 5σ in the visibilities | > 3σ |
|---|---|---|---|
| Our CASA remake | 30 | 53% | 83% |
| Our P-AIRCARS run | 45 | 42% | 58% |
| Sharma's residual maps | 99 | 0% | 1% |
| Controls (two beams away) | | 0–8% | 0–15% |

- Our brightest burst (03:27:59.75) is plain in the raw phased visibilities
  (panel a). The visibility spike grows with the image peak (panel d).
- None of Sharma's 99 bursts shows a spike. This holds with slack: best of
  four rotations (0°, 15.4°, 20°, 25°), nine offsets of ±60″ and three time
  shifts of ±1 s gives 7% above 5σ, against 5% for controls searched the same
  way.
- So the bursts in Sharma's residual maps of this scan are not impulsive
  emission in the data. Most likely they come from the fixed-reference
  subtraction (they cluster in the first 65 s, near the reference second).
  That cause is not confirmed; the fixed-reference test below checks it.
- Limits: one scan, one band; the 99 come from our detector run on his maps,
  not his own list (which we do not have); his maps' orientation is a fit.

## Fixed-reference test: Sharma's maps reproduced (21 December 2026)

Our data (base.ms) with Rohit's subtraction: the mean of one fixed second
subtracted from every integration (03:24:37-03:24:38; his 03:24:36 is the
flagged start of the scan in this set), then CASA tclean every 1 s with natural
weighting, niter 20000, 50″ (his `tclean.last`). Steps `F` and `fimage` in
`prep.py` / `routeB.sbatch`. Figure: `figures/weakbursts/fixedref_vs_sharma.png`,
made by `scripts/weakbursts_fixedref.py`.

| | Sharma's residual maps | Our fixed-reference remake |
|---|---|---|
| Frame-by-frame correlation within 2500″ (median) | | 0.95 (ours 30 s later: 0.91) |
| Correlation of the rms-over-time maps | | 0.96 |
| Off-Sun noise, 95th / 5th percentile over the scan | ×11.6 | ×9.2 |
| Bursts found by our detector | 99 | 169 |
| Sharma's bursts also found in ours (±1 s, one beam) | | 39 |
| Beam | 4.55′ × 4.25′ | 2.94′ × 2.68′ |

- The maps look the same (panels a, b), with the same large-scale pattern over
  the disk and the same steady rise of the noise through the scan (panel d).
  Our running-median remake has flat noise.
- So Sharma's residual maps are what this subtraction gives on these data. The
  difference from our remakes is the subtraction, not the data or the imaging.
  Together with the visibility check, the 99 bursts in his maps are artefacts of
  that subtraction (the slowly changing Sun and ionosphere left in), not
  impulsive emission.
- Our fixed-reference remake has a smaller beam than his (natural weighting in
  both); his 2020 set merges six scans and may differ in flags or uv coverage.
  Not checked.
- Open: whether the paper's figures and numbers (§4.3-4.5, Figs 7-12) came from
  these maps or from a running-median product we have not found. The paper
  describes the running median (§4.1).

## Our P-AIRCARS run with the phase centre on the Sun (21 December 2026)

Rerun 424700: copy of base.ms moved to the Sun with P-AIRCARS's own
`move_to_sun` (`prep.py sun`), then self-cal, apply, residual and imaging as
before, WSClean capped to the job's 16 CPUs (`CPU_FRAC`). Work folder
`/scratch/andre_csillaghy/mwa/weakbursts/1133148288_187-188_sun/`. P-AIRCARS
again reported "No image is made" after WSClean wrote all 592 frames.
Figures: `paircars_sun_vs_casa.png`, `vis_check_sun.png`.

| | First run (phase centre off the Sun) | Rerun (on the Sun) |
|---|---|---|
| Image shift against the headers | 2107″ W, 109″ N | none (bursts within 17-35″ of CASA) |
| Off-Sun noise per frame (median) | 10.7 mJy/beam | 10.4 mJy/beam |
| Brightest burst, peak / σ_map | 66 | 90 (CASA 62) |
| Bursts / found also by our CASA remake | 45 / 19 | 47 / 22 |
| Spike > 5σ in the visibilities (Rohit's calibration) | 42% | 30% (controls 9%) |

## Rohit's reply and what it changes (22 December 2026)

Rohit (via André): our rebuild of his method is wrong; the rms map of the
fixed-reference rebuild (panel e of `fixedref_vs_sharma.png`) is obviously not
a residual.

He is right that it is not a residual of impulsive emission. But it is what his
2020 product looks like. `figures/weakbursts/rms_three.png` shows the rms over
time of: (a) `Tb_20151203_187-188_sub.p`, the file we have called Sharma's
residual maps; (b) our rebuild with his 2020 settings; (c) our CASA remake with
the paper's §4.1 running median. (a) and (b) correlate at 0.94 and both show
the disk and limb structure; (c) is noise-like.

What his 2020 files record, checked on 22 December:

- `subvs` (his copy of suncasa, `scripts/suncasa-master/tasks/task_subvs.py`),
  `mode="linear"` with only `subtime1`: the average of the `subtime1`
  visibilities is subtracted from every integration. The smoothing parameters
  in `subvs.last` (flat, width 5) are used only in the lowpass and highpass
  modes. This is what our rebuild does.
- After the subtraction he applied six self-cal tables
  (`selfsol_soln_1133148288`, `casa-20200205-105241.log`) and imaged the
  corrected column (`casa-20200205-174509.log`). Our rebuild lacks this step.
  Each table holds one solution per antenna (fixed in time), so it cannot remove
  the time-varying disk structure.

So our earlier conclusion holds only for that file: the bursts our detector
finds in `Tb_20151203_187-188_sub.p` are not in the visibilities. It does not
show that Rohit's method or the paper is wrong. The paper's method (§4.1) is
what our CASA remake and our P-AIRCARS run implement; its bursts are in the
visibilities. Open, for Rohit: which files hold the residual images behind the
paper's Figures 6-12, and does `Tb_*_sub.p` belong to them.

## Our remake of the paper's residual images (§4.1-4.2), all bands and scans

Rohit says the residual images behind the paper are not on the NAS. So we
remake them with the method of §4.1-4.2, from Rohit's calibrated sets in
`new_ms/<band>/<obsid>_<ch>.ms`: 8 bands (161 MHz left out, as in the paper),
6 scans of about 296 s each (about 1,770 s per band, the span of the paper's
Fig. 10A).

- 15 s running median of Re and Im per baseline, 5σ clip (§4.1).
- One CASA image every 0.5 s with Rohit's clean settings (1024², 50″,
  superuniform, Hogbom).
- Crop around the Sun (ephemeris), T_B with `imaging.tb_scale`, solar north up.
- Frame cut on jumps of the off-Sun noise (median + 5 MAD): 1.9 % of frames,
  about 5 % with the empty scan edges (paper: ~8 %).

Code: `scripts/calculon/sharma_remake/` (array job on calculon),
`scripts/sharma_remake_cubes.py`, `scripts/sharma_remake_vs_paper.py`.

### Noise agrees with the paper's Fig. 6

| | 108 MHz | 240 MHz |
|---|---|---|
| Paper Fig. 6, one 0.5 s image | ~1,400 K | ~320 K |
| Our remake | 1,135 K | 81 K (one scan) |
| Sharma's residual-map file `Tb_*_sub.p` | 54-127 K | 185-236 K |

At 108 MHz our noise matches the paper. Sharma's file does not, one more
sign that it is not the paper's product. At 240 MHz our noise is 4× lower;
our beam is smaller (1.96′ against 3.15′ in Table 1), cause not confirmed.

### Deep dive: why our count map has one region where the paper has many

The oddity: at 108 MHz we find 67 bursts in 29 minutes, almost all in one
region near (−100″, 450″). The paper's Fig. 7A shows bursts over the whole disc.

**Test 1, the sign of the >5σ samples.** Noise gives both signs; bursts are
positive only. On the disc at 108 MHz, 912 samples are above +5σ_map and 910
below −5σ_map. At 240 MHz (one scan): 10,725 and 10,246. Only the one region
at 108 MHz has a clear positive excess. The rest of the disc has higher noise
than off the Sun (the self-noise of §4.2.2), but no excess of positive events.

![Positive and negative 5σ samples](../figures/sharma_remake/counts_pos_vs_neg.png)

**Test 2, two readings of criterion 2.** §4.3 says "In time, we impose a
threshold of 6σ" without saying which σ. We read it as 6× the temporal rms of
each pixel. It may be 6× σ_map, the off-Sun rms: the threshold was tuned to
reject features outside the disc. We ran both, and the second also on the
cube times −1, which holds only noise.

| | ours (5σ_map and 6σ_time) | 6σ_map only | 6σ_map only, cube × −1 |
|---|---|---|---|
| 108 MHz, disc pixel-events | 94 | 185 | 130 |
| 240 MHz (one scan), disc pixel-events | 130 | 4,377 | 3,990 |

At 240 MHz the "6σ_map only" reading gives a disc-filled count map that looks
like the paper's Fig. 7A. But the negated cube gives almost as many (91 %), so
most of these events are noise. At 108 MHz neither reading fills the disc.

![Count maps under two readings](../figures/sharma_remake/counts_two_readings.png)

Paper panels: Sharma et al. 2022, ApJ 937, 99, CC BY 4.0.

**Where this leaves us (not confirmed):**

- At 240 MHz the paper's disc-wide counts could come from a σ_map threshold
  applied where the disc noise is far above the off-Sun noise. Not confirmed:
  only one of six scans is done, and we do not know which σ the paper used.
- At 108 MHz the paper finds more bursts than either reading gives us, with
  the same noise. Not explained yet.
- Questions for Rohit: which σ is the "6σ" of criterion 2? Was the count of
  Fig. 7A tested on the negated images?

![108 MHz, our remake against the paper](../figures/sharma_remake/vs_paper_108MHz.png)

### Paper Fig. 10C in our remake: the drift burst and the 240 MHz train (24 Dec 2026)

Figure: `figures/sharma_remake/fig10c_found.png`. Scripts: `scripts/sharma_remake_events/`
(`extract.py` pools each band to 250" cells, `search.py` searches blindly, `fig10c_found.py` draws).
Each cell is measured against its own scatter over time; the disc is noisier than the sky, so
σ_map alone gives false multi-band events at 179-240 MHz.

- **Drift burst (§6.3.2).** The blind search finds one burst seen in 3 or more bands at the same
  place in the whole 30 min. It is the paper's type III: cell (−125", 375"), 145 → 108 MHz,
  61 kK at 120 MHz, 56 kK at 108 MHz (paper about 60 kK). It sits 4.5 s earlier on our time
  axis than in the paper (483.5-485 s against 488.5-490 s). The other events line up with no
  shift, so the paper's scan-2 time axis may be offset (not confirmed). At 0.5 s steps our
  drift is about 37 MHz/s; the paper gives 18.5 MHz/s.
- **240 MHz train (§6.3.1).** At cell (875", 625") on the north-west limb, our bursts at
  1500-1650 s fall at the paper's burst times with no shift (13 of the paper's 16 within 1 s).
  Our peaks are about 3× weaker (7 kK against 20 kK), close to our 4× lower 240 MHz noise.
- **Periodicity.** A Rayleigh test (burst times against the same number of random times in
  150 s) does not find a period, neither in our burst times (p ≈ 0.4) nor in the paper's own
  burst times read off Fig. 10C (p ≈ 0.24). The best trial period is 14.5 s, not the paper's
  20 s. The train is a real burst cluster; that it is periodic is not supported by this test.
- No other train in any band and cell passes the test (search.py, 150 s windows, ≥6 bursts).
