# Calibrating the 42 quiet-Sun days of 2013 (22–24 December 2026)

The noon quiet-Sun list (`configs/quiet/quiet_noon_2013_2015.csv`) has 42 days
in 2013 (project G0002, MWA Phase I). None has a calibrator with the same
channels within 24 h. This note lists what the archive has, tests how stable
the bandpass is over days and months, and recommends a way to calibrate 2013.

## Result in short

- **Same channels, any time:** 31 days (set A, 23 Aug – 1 Nov 2013) use a
  channel set that no calibrator scan ever used. The other 11 days (set B,
  4–28 Nov 2013) share their channels with the G0002 scan `3C444_picket`
  1082757616 (28 Apr 2014), 152–176 days later (`HydA_picket` 1082800816
  follows 12 h later).
- **Some channels, within hours:** every day has calibrator scans of other
  projects (mostly G0009 and G0008) 5–30 h away. Each scan covers 2–6 of the
  24 Sun channels. Together, the scans within ±1 day cover a median 8 channels
  (set A) and 18 channels (set B); within ±7 days 16 and 22.
- **Bandpass over days:** Cen A bandpasses 2 to 7 days apart agree to 2–6 % in
  tile amplitude and 4–21° in tile phase.
- **Bandpass over months:** across 3 weeks to 17 months, tile amplitudes still
  agree to 3–12 %, but tile phases scatter by 31–110° (random phases: 133°).
- **Full test, first form (bandpass applied outside P-AIRCARS):** at 217 MHz
  every calibrator, and no calibrator, gives images like the standard run. At
  108 and 160 MHz every variant is blurred, the same-day calibrator included:
  on this path the self-calibration throws out all 16 tiles beyond 1 km. So
  this form cannot judge the far calibrators against the standard run. Why
  P-AIRCARS drops the far tiles here is not confirmed.
- **Full test, second form (calibrator through P-AIRCARS's own step, 24 h
  limit lifted in a private copy):** a calibrator 7 days away gives the same
  images as the same-day one (flux within 6 %, correlation 1.000). One 440
  days away gives the right structure but a wrong brightness (×1.23–2.61) and
  3–4 times lower DR at 160 and 217 MHz.
- **Flux scale without a calibrator:** the Oberoi et al. 2017 method (short
  baselines, sky model, known tile beam) gives the Sun's flux from the raw
  data. With the paper's baselines (≈10 wavelengths) it agrees with the
  standard run to 0–15 % at 108, 160 and 217 MHz. Scaled to it, the 440-day
  images look like the standard run. P-AIRCARS already computes this flux,
  but on longer baselines where the Sun is resolved: 1.9 times too low at
  217 MHz.
- **Recommendation:** give P-AIRCARS, through its own calibrator step, the
  nearest calibrator scan that has each channel, even months away (needs the
  24 h limit lifted), and scale every image to the Oberoi flux of its own
  data on ≈10 λ baselines. A calibrator within about a week needs no scaling.

## 1. What the archive has

Source: MWA TAP `mwa.observation` (22 Dec 2026), all scans with
`calibration='True'` up to September 2016 (end of Phase I), plus the
`calibrator` rows of `data/G0002_2013_2015_good_only.xlsx`, plus G0002 scans
named after a calibrator source (PicA, CenA, HydA, 3C444, HerA, PKS2356-61,
VirA; not 3C392). The last group adds scans such as `3C444_picket` that are in
neither of the other two. Each needs archived
data, not deleted, mode HW_LFILES. Script: `scripts/qs2013/calibrator_catalogue.py`.
Table: `configs/quiet/calibrators_2013.csv` (one row per day) and
`configs/quiet/calibrators_2013_perchannel.csv` (one row per day and channel).

The 2013 days use two channel sets:

| set | days | channels (coarse channel numbers) | MHz |
|---|---|---|---|
| A | 31 (23 Aug – 21 Sep, 1 Nov), drift scans `Sun_drift_picketfence` | 62,63,70,71,79,80,90,91,101,102,114,115,129,130,146,147,165,166,186,187,211,212,232,233 | 79–298 |
| B | 11 (4–28 Nov), `Sun` | 62,63,69,70,76,77,84,85,93,94,103,104,113,114,125,126,139,140,153,154,169,170,187,188 | 79–241 |

Set B is the set of every 2014–2015 day in the list.
Set A was used only by the G0002 Sun drift scans (509 scans, 23 Aug 2013 –
10 Jan 2014). No calibrator scan, flagged or not, ever used it.

The figure shows, for each day and channel, how far away the nearest
calibrator scan with that channel is.

![Time to the nearest calibrator, per day and channel](../figures/quiet2013/coverage_map.svg)

| set | channel-days | < 6 h | 6–24 h | 1–7 days | 7–30 days | > 30 days |
|---|---|---|---|---|---|---|
| A | 744 | 0 | 252 | 258 | 164 | 70 |
| B | 264 | 88 | 90 | 64 | 0 | 22 |

Channels far from any calibrator: set A 186 and 187 (238–239 MHz, 39–249
days) and 211–233 (270–298 MHz, 7–71 days); set B 187 and 188 (239–241 MHz,
152–176 days, only the April 2014 picket scans).

The nearby scans are night-time calibrator scans of other projects, with
contiguous 30.72 MHz bands (G0009 22 days, G0008 7, G0003 3, G0010 3, others
7, counting the nearest scan per day). Each is about 45 GB in the archive and
none is on calculon or on André's drive.

Could the drift scans calibrate themselves on a source passing through the
beam? No. All 509 are daytime scans (01–04 UT). In 483 the Sun is within 8° of the pointing; in the other 26, within 28°.
The brightest source that comes within 20° is 3C273 (about 1° to 19°).

## 2. Test (a): a calibrator days or months away

### Bandpass stability

P-AIRCARS keeps the calibrator bandpass of every run
(`calibrators/caltables/calibrator_<obsid>_ch_<n>.bcal`). On calculon there
are tables for 11 Phase I calibrator scans, all with channel set B: Cen A on
1, 3, 4 and 8 December 2015 and 27 August 2014, Hyd A 17 September 2014,
Her A 15 October 2014, Vir A 12 July 2014, and 3C444 on 26 March, 1 and
3 December 2015. No new run was needed.

For each pair of scans, channel and polarisation: the ratio of the two gains
of each tile (mean over the fine channels). Then the spread of that ratio
over the tiles, after removing the common scale and phase (robust standard
deviation). Scripts: `scripts/calculon/qs2013/bpass_collect.py` (calculon),
`scripts/qs2013/bpass_stability.py`.

![Tile gain scatter between two calibrator scans against their time distance](../figures/quiet2013/bandpass_stability.svg)

| scans | days apart | tile amplitude scatter | tile phase scatter |
|---|---|---|---|
| Cen A 1 Dec – Cen A 3 Dec 2015 (same pointing) | 2.0 | 1.7 % | 6.2° |
| Cen A 3 Dec – Cen A 8 Dec 2015 | 5.0 | 2.2 % | 4.4° |
| Cen A 1 Dec – Cen A 8 Dec 2015 | 7.0 | 2.2 % | 4.1° |
| Cen A 4 Dec (low pointing, 46°) – Cen A 1/3/8 Dec | 1.1–3.9 | 4.9–5.5 % | 15.5–21.0° |
| Hyd A 17 Sep – Her A 15 Oct 2014 | 28 | 10.7 % | 30.9° |
| Cen A 27 Aug – Hyd A 17 Sep 2014 | 21 | 5.3 % | 97.7° |
| Hyd A 17 Sep 2014 – Cen A 1–8 Dec 2015 | 440–447 | 6.1–7.5 % | 37.3–58.2° |
| Cen A 27 Aug 2014 – Cen A 1–8 Dec 2015 (same pointing) | 461–468 | 3.1–6.3 % | 99.2–103.4° |
| any pair with a 3C444 scan | 0.25–414 | 19–57 % | 33–117° |

Medians over 24 channels and 2 polarisations.

What this shows:

- Within a week the bandpass hardly changes. The phase changes most when the
  pointing changes (4 Dec Cen A, elevation 46°, against 74–76° on the other
  days). That the pointing is the cause is not confirmed.
- Over months the amplitudes stay within about 10 %, but the tile phases are
  mostly lost. A far calibrator gives a usable amplitude bandpass, not a usable
  phase. Self-calibration on the Sun has to find the phases.
- The phase scatter does not grow steadily with time. Cen A 27 August 2014
  disagrees by about 100° with every other scan, even with Hyd A three weeks
  later, while Hyd A agrees with December 2015 to 37–58°. A change in the
  array between those dates, or a problem with that one table, could explain
  it. Not confirmed.
- The 3C444 bandpasses disagree with everything, even on the same day. This
  matches the 1 December 2015 3C444 finding (commit `92bac0f`): the Sun in the
  3C444 data pulls the bandpass.

### Images before self-calibration (job 427430)

Snapshot images of the 1 December 2015 Sun (1132976944, 10 s from the middle
of the scan) with each bandpass and with none, before any self-calibration.
WSClean, 1024 px of 0.5′, Briggs 0, 3000 iterations
(`scripts/calculon/qs2013/snap-test.sbatch`). Peak within 1° of the Sun; rms
2–4° from the Sun; DR = peak / rms.

![Snapshot images with each bandpass](../figures/quiet2013/snapshot_bandpass.svg)

| bandpass | 108 MHz peak (Jy/beam) | DR | 217 MHz peak (Jy/beam) | DR |
|---|---|---|---|---|
| Cen A, same day (−2.8 h) | 33.2 | 230 | 45.6 | 154 |
| Cen A, +7 days | 25.9 | 49 | 33.7 | 36 |
| Hyd A, −440 days | 14.7 | 14 | 17.4 | 10 |
| Cen A, −461 days | 17.3 | 11 | 18.5 | 6 |
| none | 4.6 | 9 | 5.1 | 5 |

What this shows:

- A bandpass 7 days away loses a quarter of the peak and gives 4–5 times
  lower DR than the same-day one.
- Bandpasses more than a year away give 10–20 times lower DR. In three of
  their four images the peak lies 44–48′ from the Sun centre, well outside the
  disc (only Hyd A at 108 MHz peaks on the Sun, 4′ off). So the brightest
  feature in those images is not the Sun.
- With no bandpass the Sun is barely there (DR 5–9).
- All of this is before self-calibration. Whether self-calibration starting
  from the far bandpass reaches the same-day result is what the full test
  measures.

### Full test, first form: bandpass applied outside P-AIRCARS (23–24 December 2026)

`scripts/calculon/qs2013/full-test.sbatch`: 1 December 2015 Sun (1132976944),
recipe v2 options, pairs 84-85 (108 MHz), 125-126 (160 MHz), 169-170
(217 MHz), four variants. P-AIRCARS refuses any calibrator more than 24 h from
the target (`master_flow.py`, `abs(cal_obsid - target_obsid) < 24 * 3600`), so
in this form our own script divides the Sun data by the calibrator bandpass,
and P-AIRCARS then runs with `--no_basic_cal` (self-calibration only).

| variant | bandpass applied before P-AIRCARS |
|---|---|
| near | Cen A, same day (−2.8 h), the same scan the standard run uses |
| d7 | Cen A 8 Dec 2015 (+7 days) |
| d440 | Hyd A 17 Sep 2014 (−440 days) |
| none | none |

The reference is the standard run (`qs2_1132976944_ch*`): the same Cen A scan,
but through P-AIRCARS's own calibrator step. `near` is the control: it should
reproduce the reference.

The first submission (427439, 22 Dec) ran out of memory and lost three tasks
to a node failure. After the fixes (bandpass applied in blocks of 100,000 rows,
16 GB, atomic write, input from the surviving full-scan copies) it ran as
427973/427978. Three runs were then overwritten by a second P-AIRCARS start
(see below) and were run again (429089–429092).

![Images of the first form](../figures/quiet2013/fulltest_outside.png)

Median over the 28 images (10 s each, 4.6 min), ratio to the standard run:

| band | variant | total flux | peak T_B | DR (standard run) | correlation with the standard image |
|---|---|---|---|---|---|
| 108 MHz | near | ×1.42 | ×1.19 | 1011 (677) | 0.988 |
| | d7 | ×1.33 | ×1.12 | 1101 (677) | 0.990 |
| | d440 | ×1.87 | ×1.53 | 1203 (677) | 0.987 |
| | none | ×0.91 | ×0.75 | 1235 (677) | 0.987 |
| 160 MHz | near | ×0.53 | ×0.46 | 1282 (740) | 0.993 |
| | d7 | ×0.54 | ×0.48 | 1252 (740) | 0.992 |
| | d440 | ×0.01 | ×0.01 | 18 (740) | 0.754 |
| | none | ×1.19 | ×0.81 | 1726 (740) | 0.968 |
| 217 MHz | near | ×1.10 | ×0.91 | 1572 (1301) | 0.999 |
| | d7 | ×1.07 | ×0.91 | 1570 (1301) | 0.999 |
| | d440 | ×1.28 | ×0.88 | 472 (1301) | 0.988 |
| | none | ×0.92 | ×0.60 | 1288 (1301) | 0.992 |

What this shows:

- At 217 MHz every variant looks like the standard run, the far calibrators
  and no calibrator included (correlation 0.988–0.999).
- At 108 and 160 MHz every variant is blurred, `near` included. The restoring
  beam is 15′ (near, d7 at 108 MHz) against 4.8′ in the standard run, and
  8–26′ against 3.5′ at 160 MHz.
- The cause is in the self-calibration tables: on this path it throws out
  every tile beyond 1 km. At 108 MHz the standard run drops 15 of 128 tiles
  (9 of the 16 beyond 1 km), `near` 58 and `d7` 57 (16 of 16). At 160 MHz
  none drops 72, d7 44 (standard run 14). At 217 MHz `near` drops 22 (16 of
  16; standard run 3).

![Tiles used by the self-calibration at 108 MHz](../figures/quiet2013/fulltest_tiles_108MHz_outside.png)

- So the first form handicaps every calibrator in the same way. It compares
  the calibrators with each other, not with the standard run. Why P-AIRCARS
  throws out the far tiles on this path is not confirmed.
- d440 at 160 MHz failed: its first P-AIRCARS start was cancelled by the
  watchdog while self-calibration was still running, and one of its two
  channels kept only partial tables.
- Watchdog bug found on the way: `burst_series.sh` waited for "P-AIRCARS
  execution is finished", which upstream P-AIRCARS never writes (it ends with
  "pipeline is successfully executed"). After a finished run whose jobs hung,
  the watchdog cancelled it and started P-AIRCARS again; that second start
  crashed in self-calibration (`flows.py` line 813) and imaged without
  solutions over the good images. This hit 3 of the 12 runs. `burst_series.sh`
  now stops at either line (24 Dec 2026). In the quiet-Sun archive only 2 of
  96 runs show a second start, and neither was damaged.

### Full test, second form: calibrator through P-AIRCARS's own step (24 December 2026)

`scripts/calculon/qs2013/calpath-test.sbatch`, submitted 24 December 2026 as
array 429839 on André's go. The calibrator now goes through P-AIRCARS's own
calibrator step, exactly as in the quiet-Sun controller; only the calibrator
date changes: near (same day, control), d7 (+7 days), d440 (−440 days), the
same three pairs.

This needs P-AIRCARS to accept a calibrator more than 24 h away. A private
copy does that: `~/paircars/P-AIRCARS-qs2013` (local branch `qs2013-calmax`
of the shared clone, never pushed), with one change in `master_flow.py`
(limit 1000 days instead of 24 h), installed in its own conda env
(`paircars_qs2013_env`, a clone of `paircars_up_env`;
`scripts/calculon/qs2013/paircars-calmax-setup.sbatch`). The shared install
and the controller are not touched. The log of d7 shows "Starting basic
calibration subflow for calibrator OBSID: 1133571896", so the far calibrator
is used, not dropped.

All 9 runs finished on the first try (1.4–1.8 h each), with 56 images each
and the calibrator tables of the intended scan in their output.

![Images of the second form](../figures/quiet2013/fulltest_calpath.png)

Median over the 28 images, ratio to the standard run:

| band | variant | total flux | peak T_B | DR (standard run) | correlation | tiles dropped by self-cal (of 16 beyond 1 km) |
|---|---|---|---|---|---|---|
| 108 MHz | standard run | | | 677 | | 15 (9) |
| | near | ×1.00 | ×1.00 | 699 | 1.000 | 15 (9) |
| | d7 | ×1.00 | ×1.00 | 701 | 1.000 | 14 (9) |
| | d440 | ×1.45 | ×1.45 | 630 | 0.999 | 17 (9) |
| | none (first form) | ×0.91 | ×0.75 | 1235 | 0.987 | 58 (16) |
| 160 MHz | standard run | | | 740 | | 14 (10) |
| | near | ×1.00 | ×1.00 | 742 | 1.000 | 14 (10) |
| | d7 | ×1.06 | ×1.07 | 554 | 1.000 | 17 (12) |
| | d440 | ×2.61 | ×2.17 | 209 | 0.992 | 28 (15) |
| | none | ×1.19 | ×0.81 | 1726 | 0.968 | 72 (16) |
| 217 MHz | standard run | | | 1301 | | 3 (3) |
| | near | ×1.00 | ×1.00 | 1291 | 1.000 | 3 (3) |
| | d7 | ×1.00 | ×0.99 | 1270 | 1.000 | 3 (3) |
| | d440 | ×1.23 | ×1.10 | 349 | 0.977 | 8 (7) |
| | none | ×0.92 | ×0.60 | 1288 | 0.992 | 47 (16) |

![Tiles used by the self-calibration at 108 MHz, second form](../figures/quiet2013/fulltest_tiles_108MHz_calpath.png)

What this shows:

- The control works: the same-day calibrator through the private copy gives
  the standard run again (flux ×1.00, correlation 1.000). Lifting the limit
  changes nothing else.
- A calibrator 7 days away gives the same images as the same-day one in all
  three bands (flux within 6 %, correlation 1.000, same tiles kept).
- A calibrator 440 days away gives the right structure (correlation
  0.977–0.999) and keeps most far tiles, but the brightness is wrong: ×1.45,
  ×2.61 and ×1.23, and the two channels of a pair disagree (at 160 MHz 1.75
  and 2.86 times the Oberoi flux). DR is 3–4 times lower at 160 and 217 MHz.
- No calibrator at all loses the far tiles and the detail at 108 and 160 MHz.
- So the first form's blur came from applying the bandpass outside
  P-AIRCARS, not from the calibrator's distance.

Scaled to the Oberoi flux of its own data (Section 3), each channel
separately, the 440-day images look like the standard run:

![Hyd A 440 days away, as made and scaled to the Oberoi flux](../figures/quiet2013/oberoi_rescale_d440.png)

After scaling, the peak T_B is 0.99, 1.04 and 1.21 MK against 1.02, 0.90 and
1.49 MK in the standard run. The difference left is the 0–15 % by which the
standard run itself differs from the Oberoi flux.

## 3. Flux scale without a calibrator (Oberoi et al. 2017)

Two papers from the same group bear on 2013 (in André's Zotero library):

- Oberoi, Sharma & Rogers 2017 (Solar Phys 292:75) get the Sun's total flux
  from the normalised cross-correlation of a short baseline, a sky model
  (Haslam 408 MHz) and the known MWA tile beam, receiver and ground
  temperatures. It needs no calibrator and does not depend on the tile gains.
  They show it on G0002 data of 3 September 2013, the same Phase I set-up as
  our 2013 days.
- Mohan & Oberoi 2017 (Solar Phys 292:168, AIRCARS, the ancestor of
  P-AIRCARS) scale their images to that flux. Their calibrator was 9 h from
  the Sun; the tile amplitudes came from the Sun itself, assuming identical
  tiles, followed by phase self-calibration.

P-AIRCARS already computes the Oberoi flux in every run (its "dynamic
spectrum", `paircars/utils/ds_utils.py`). On 1 December 2015 it uses three
baselines of 55–71 m (Tile011 to Tile012/013/014: the first three under
about 100 m in the data, not the shortest). At 217 MHz that is 39–52
wavelengths, where the Sun is partly resolved, and P-AIRCARS does not
correct for that (the paper does, Section 3.6). The paper used baselines of
about 10 wavelengths.

Test: the same P-AIRCARS code with its baseline choice replaced at run time
(`scripts/calculon/qs2013/oberoi_short.py`, no P-AIRCARS file changed), for
the six shortest baselines (8 m) and for the six closest to 10 wavelengths
(28 m at 108 MHz, 19 m at 160, 14 m at 217). Each estimate is divided by the
part of the Sun's flux its baselines see, taken from the shape of the
standard image (`scripts/qs2013/oberoi_compare.py`). Compared with the total
flux within 2 R☉ in every test image.

![Sun total flux from each calibration choice against the Oberoi flux](../figures/quiet2013/flux_spectrum_oberoi.svg)

Image flux divided by the Oberoi flux (medians over 4.6 min):

| baselines | 108 MHz standard / none | 160 MHz standard / none | 217 MHz standard / none |
|---|---|---|---|
| ≈10 λ (as in the paper) | 1.00 / 0.92 | 0.88 / 1.05 | 1.15 / 1.05 |
| 8 m (shortest) | 0.70 / 0.65 | 0.85 / 1.02 | 1.08 / 0.98 |
| 55–71 m (P-AIRCARS), corrected | 1.01 / 0.93 | 1.04 / 1.25 | 1.88 / 1.72 |

Oberoi flux with ≈10 λ baselines: 3.0, 5.9 and 8.8 SFU at 108, 160 and
217 MHz (the paper, September 2013: 1.7–2.6 SFU at 103–117 MHz, 4.9 at 148,
11.3 at 213).

What this shows:

- With the paper's baselines, the calibration-free flux agrees with the
  standard run (same-day calibrator) to 0–15 % in all three bands, and with
  the no-calibrator run to 5–8 %.
- The baseline choice matters. P-AIRCARS's own value is 1.9 times too low at
  217 MHz even after the correction. The 8 m baselines give 40 % more than
  the standard run at 108 MHz. Why is not confirmed; on 8 m baselines
  (2.9 wavelengths at 108 MHz) the galactic emission that the sky model has to
  remove is large.
- For 2013 this gives a flux scale that does not depend on any calibrator:
  scale each image to the Oberoi flux of its own data, as AIRCARS did. It
  needs only the visibilities of a few short baselines and the
  autocorrelations, which every 2013 observation has.
- It fixes the flux scale only, not the image quality: the no-calibrator run
  has the right flux at 108 MHz but is blurred.

## 4. Test (b): solar self-calibration without a calibrator

What the code does (P-AIRCARS `ddd88cb` + our patches, read on 22 Dec 2026):

- `--no_basic_cal`, or no calibrator in range, sets `has_cal = False`. The
  master flow then logs "No suitable calibrators" and goes straight to the
  self-calibration subflow (`master_flow.py`, `flows.py: selfcal_subflow`).
- Self-calibration then starts from the raw data, with no bandpass applied.
  It solves its own gain and bandpass tables (`intselfcal_*.bcal`).
- Polarisation leakage and the cross-hand phase come from the calibrator.
  Without one, P-AIRCARS tries "image-based crosshand phase calibration".
  How well that works for the recipe's full-Stokes run is not tested.
- Our controller already supports this: with an empty `cal` it adds
  `paircars.no_calibrator_extra: --no_basic_cal` (`scripts/calculon/qs/steps.py`).
- The flux scale then comes from the raw data and the self-calibration model
  only. How P-AIRCARS sets it without a calibrator is not confirmed.

Our CASA remake (`scripts/calculon/solve_cena_bandpass.py`,
`quiet-noon-bandpass.sbatch`) solves a bandpass on Cen A and applies it. It has
no self-calibration and cannot start without a calibrator.

Earlier evidence: one P-AIRCARS run without a calibrator, 28 February 2025
(Phase III, 1424757616, channel 127, run `20261002055510809`, agent log of
2 October 2026). The self-calibration reached a dynamic range of 10.5, then
reported "not successful", and the image was made without any solution.
Phase I and Phase III differ, so this does not decide the 2013 case.

The `none` variant of the full test is test (b). On 1 December 2015 it
self-calibrated and imaged in all three bands. Its flux is within 5–8 % of the
Oberoi flux (Section 3), but at 108 and 160 MHz its images are blurred: the
self-calibration threw out every tile beyond 1 km (Section 2).

## 5. Recommendation for 2013

1. **Nearest calibrator per channel (option c).** For every 2013 day, give
   P-AIRCARS the calibrator scans within ±24 h that cover its channels. It
   already accepts several calibrators and uses each for its overlapping
   channels. This calibrates a median 8 of 24 channels per day in set A and
   18 in set B, with calibrators 5–30 h away.
2. **The other channels:** a calibrator further away, through P-AIRCARS's
   own calibrator step (24 h limit lifted). Within about a week it gives the
   same images as a same-day one. Months away it gives the right structure
   but a wrong brightness, which point 3 fixes. Not self-calibration only (it
   loses the far tiles at 108 and 160 MHz), and not the first form's way
   (bandpass applied outside P-AIRCARS: blurred whatever the calibrator).
   Channels 186/187 (set A) and 187/188 (set B) have no calibrator within a
   month.
3. **Flux scale:** for every 2013 image, compute the Oberoi flux from its own
   data on baselines of about 10 wavelengths and scale the image to it (as
   AIRCARS did). On 1 December 2015 this matches the same-day calibrator to
   0–15 %. P-AIRCARS's built-in value uses longer baselines and is not good
   enough at 217 MHz.
4. **Not recommended:** one far same-channel calibrator for whole days. For
   set A it does not exist. For set B (`3C444_picket` or `HydA_picket`, 5–6
   months) the tile phases from it would be mostly wrong, and a 3C444
   bandpass can carry the Sun (Section 2).

What this needs:

- Lifting the 24 h limit for good: a change to
  P-AIRCARS, which is others' code. André reviews it and decides whether to
  propose it to the developers.
- The Oberoi flux on ≈10 λ baselines as a pipeline step (our own script,
  `oberoi_short.py`, around P-AIRCARS's code).
- ASVO conversions of the nearby calibrator scans (about 45 GB each in the
  archive, AOFlagger off), only after André's go, at most 3 jobs at a time.
  A day needs 1–8 scans. They are not on André's drive.
- A change to the controller to pass several calibrators per day (now one
  `cal_obs_id` per day).

## Files

| what | where |
|---|---|
| catalogue per day / per channel | `configs/quiet/calibrators_2013.csv`, `configs/quiet/calibrators_2013_perchannel.csv` |
| catalogue script | `scripts/qs2013/calibrator_catalogue.py` |
| bandpass tables → npz (calculon) | `scripts/calculon/qs2013/bpass_collect.py` |
| bandpass comparison | `scripts/qs2013/bpass_stability.py`, `configs/quiet/calibrators_2013_bandpass_pairs.csv` |
| snapshot test | `scripts/calculon/qs2013/snap-test.sbatch`, `snap_cal.py`, `snap_metrics.py` |
| full test, first form | `scripts/calculon/qs2013/full-test.sbatch`, `full_metrics.py` → `configs/quiet/calibrators_2013_fulltest_images.csv` |
| full test, second form | `scripts/calculon/qs2013/calpath-test.sbatch`, `paircars-calmax-setup.sbatch` |
| Oberoi scaling figure | `scripts/qs2013/oberoi_rescale_figure.py` |
| tiles kept by self-calibration | `scripts/calculon/qs2013/selfcal_tiles.py`, `scripts/qs2013/tiles_figure.py` |
| Oberoi flux | `scripts/calculon/qs2013/oberoi_short.py`, `oberoi-short.sbatch`, `scripts/qs2013/oberoi_compare.py` → `configs/quiet/calibrators_2013_oberoi_flux.csv` |
| figures | `scripts/qs2013/figures.py`, `snap_figure.py`, `fulltest_figure.py`, `tiles_figure.py`, `oberoi_compare.py` → `figures/quiet2013/` |
