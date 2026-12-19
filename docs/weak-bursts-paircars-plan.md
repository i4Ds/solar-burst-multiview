# Weak-burst imaging with P-AIRCARS (plan, 11 December 2026)

Goal: apply the weak-burst method of Sharma et al. 2022 (ApJ 937, 99, §4) to
visibilities calibrated by P-AIRCARS, and compare the result with the paper's
CASA route on the same scan, band and frames.

Status (19 December 2026): route B (prep 395643, imaging 395644) completed on
11 December: 592 CASA frames of the residual, none skipped; 5,904 samples
newly flagged by the residual step (window with too few valid samples).
Examined on 19 December against the paper cube (section at the end). Route C 395664: P-AIRCARS intensity self-cal succeeded
(dynamic range 431) and applycal completed, then the job crashed in the
residual step (python-casacore loaded next to casatools in one process:
`free(): invalid pointer`). The residual now runs in its own process; route C
resubmitted as 423274, self-cal tables kept. 423274 ended 19 Dec 16:02
(local) without an image: its log `~/mwa/logs/wb-routeC_423274.log` ends
"No image is made for ms : .../1133148288_187-188/C.ms", 0 images; cause not
checked (daily review, 19 Dec evening). The bandpass self-cal table
raised the flagged fraction from 39.5% to 54.8%: to check.

**Decision (André, 11 December 2026):** option b, comparing route B against
route C. Both start from Rohit's calibrated measurement set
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

| Route | Calibration | Subtraction | Imaging |
|---|---|---|---|
| A, paper | Rohit's CASA | as published (`Tb_*_sub.p`) | CASA, 200² × 25″ |
| B, CASA remake | Rohit's calibrated MS | our 15 s running median | CASA tclean, superuniform |
| C, P-AIRCARS | P-AIRCARS self-cal | our 15 s running median (P4) | WSClean via P-AIRCARS |
| C′, P-AIRCARS image plane | P-AIRCARS self-cal | 15 s running median of frames | WSClean via P-AIRCARS |

Measures:

- off-Sun σ_map per frame and its fall with √N (Fig. 6), in Jy/beam;
- detections per band: count, positions (match within one beam and one
  frame), peak in σ_map and in Jy, durations;
- bursts found by one route but not another, each shown as a frame;
- maps of Figs. 7, 11, 12 side by side, with AIA 193 Å;
- Stokes V/I of the matched bursts (route C only).

B against A isolates the subtraction (scan mean vs running median, open
question); C against B isolates calibration and imager; C against C′ tests
visibility- versus image-plane subtraction.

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

Options for route C:

- **a.** ASVO conversion of one paper scan, 1133148288 (0.5 s, 160 kHz,
  `no_rfi`, ~50 GiB like 1133149192), plus its calibrator: full P-AIRCARS from
  raw, compared with the published bursts.
- **b.** P-AIRCARS self-cal and imaging (B4 onwards) on Rohit's calibrated
  measurement set: no download, but not a full P-AIRCARS run.
- **c.** 1133149192, already on calculon: no download, no published
  bursts (routes B and C only).

First run, whichever option: 240 MHz (the most bursts), one 5 min scan.

## Implementation (11 December 2026)

| Piece | File | State |
|---|---|---|
| Running-median residual (two-pass 5σ clip, flags kept, writes a column) | `src/solarburst/residual.py`; `subtract.running_median` now calls it | tests pass locally and on calculon (`tests/test_residual.py`) |
| Detector: beam-sized islands (`min_pix="beam"`), durations, event catalogue, `floor` for Jy/beam | `src/solarburst/bursts.py` | synthetic test passes; figure defaults unchanged |
| MS preparation on scratch (base, B, C self-cal input, C apply) | `scripts/calculon/weakbursts/prep.py` | |
| Route B imaging, CASA tclean per 0.5 s, Rohit's 2022 settings from FITS HISTORY | `scripts/calculon/weakbursts/casa_frames.py`, `routeB.sbatch` | submitted: prep 395643, imaging array 395644 |
| Route C: P-AIRCARS intensity self-cal only, applycal, residual, `run-mwa-imaging` | `paircars_selfcal.py`, `routeC.sbatch` | submitted: 395664, after prep 395643 |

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
- `run-mwa-selfcal` always runs polarisation self-cal; route C calls
  `do_selfcal.main(..., do_polcal=False)`. `run-mwa-imaging` adds
  `-no-negative` for Stokes I (risk 2): route C runs it as is first.

## Route B against the paper (19 December 2026)

Figure: `figures/weakbursts/routeB_vs_paper.png` (`.svg`), made by
`scripts/weakbursts_routeB.py` and `scripts/weakbursts_routeB_fig.py` from a
Sun-centred crop of the 592 route B frames (`crop_frames.py`, run on calculon).

Measured:

- **The Sun is not at the phase centre.** In Rohit's published image of this
  scan the disk centroid is 1945″ east and 108″ south of the image centre
  (ephemeris: 2058″ east, 7″ south). Route B frames were re-cropped on the Sun.
- **Route B:** 592 frames, beam 1.96′ × 1.81′, off-Sun noise 0.0076 Jy/beam,
  flat in time except two single frames. 30 bursts with the PSF size rule,
  most of them near the north-east limb (sky orientation), brightest 63σ at
  03:27:59.75 UT.
- **Paper cube** (`Tb_20151203_187-188_sub.p`, this scan): 296 frames, i.e.
  1 s, not the 0.5 s of the paper; beam stored 4.55′ × 4.25′ (the published
  FITS of the scan: 3.16′ × 3.10′; paper Table 1: 3.15′ × 3.08′). Every frame
  carries large-scale disk structure (+2500 K north, −1000 K south), and its
  off-Sun noise grows steadily from 0.13 to 1.5 times its median over the
  scan. A 15 s running median would not leave either. Subtraction of one fixed
  reference would; which reference is not confirmed.
- **No burst matches** between the two cubes with the pixel scale used so far
  (25″ for the paper cube, as in `maps.load_sub_cube` and Figures 7–12).
- **A transform fits the three brightest route B bursts:** the paper cube's
  pixel 1.8–2.0 times larger than 25″ (45–50″) and a rotation of 16–20°
  (P angle 15.4°, i.e. solar north up): correlation 0.43, 0.28, 0.38 against
  −0.05 for the old assumption. A test against Rohit's total-T_B pickle does
  not decide the scale (0.47 at 50″, 0.43 at 25″). Not confirmed. If it
  holds, Figures 7–12 of the reproduction show the bursts at half their true
  distance from Sun centre.

Size rule (paper §4.3, criterion 3): read literally ("island ≥ one beam") it
leaves 0 bursts in the paper cube and 13 in route B; with 3 pixels, 87 and 14.
`min_pix="psf"` keeps islands at least half the area a point source of the
same peak would have above the same threshold: 78 and 30.
