# Calibrating the 42 quiet-Sun days of 2013 (22 December 2026)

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
- **Self-calibration without a calibrator:** P-AIRCARS has this path
  (`--no_basic_cal`); our CASA remake has none. One P-AIRCARS run without a
  calibrator (2025 Phase III data, 2 October 2026) did not apply its
  self-calibration solutions.
- **Recommendation:** calibrate each channel with the nearest calibrator scan
  that has it (P-AIRCARS already takes several calibrators, each for its own
  channels), and let the solar self-calibration fix the phases. Use a calibrator
  days or months away only for channels nobody observed nearby. Before
  self-calibration, a bandpass 7 days away gives 4–5 times lower dynamic range
  than a same-day one, and one more than a year away 10–20 times lower. The
  full P-AIRCARS test on 1 December 2015, which tells whether self-calibration
  makes up for this, did not run (memory and a node failure); it is fixed and
  waits for André's go.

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

### Full test (array job 427439, 22 December 2026): did not run

`scripts/calculon/qs2013/full-test.sbatch`: 1 December 2015 Sun (1132976944),
recipe v2 options, pairs 84-85, 125-126, 169-170, four variants:

| variant | bandpass applied before P-AIRCARS | P-AIRCARS |
|---|---|---|
| near | Cen A, same day (−2.8 h) | `--no_basic_cal` |
| d7 | Cen A 8 Dec 2015 (+7 days) | `--no_basic_cal` |
| d440 | Hyd A 17 Sep 2014 (−440 days) | `--no_basic_cal` |
| none | none | `--no_basic_cal` |

The reference is the existing recipe-v2 run with Cen A (`qs2_1132976944_ch*`).
`near` checks that applying the bandpass outside P-AIRCARS gives the same
result. Compare peak T_B, total flux, dynamic range and the tests of
`solarburst.qa`.

Why outside P-AIRCARS: P-AIRCARS drops any calibrator more than 24 h from the
target (`master_flow.py`, `abs(cal_obsid - target_obsid) < 24 * 3600`).

None of the 12 tasks produced an image:

| tasks | what happened | cause |
|---|---|---|
| 0–8 (near, d7, d440) | killed after 47 s | out of memory: applying the bandpass read the whole scan (4.8 million rows, about 10 GB of visibilities) at once into an 8 GB job |
| 9 (none, 84-85) | P-AIRCARS job failed after 0 s, no result | node `calc-c-007` failed at 15:09:51; 36 jobs started on it in that second all failed (exit 0:53) |
| 10–11 (none, 125-126 and 169-170) | data copy failed after 0 s | same node failure |

Fixes, ready but not submitted:

- `snap_cal.py` applies the bandpass in blocks of 100,000 rows. On 30 s of
  data it gives the same result as before (largest difference 1e-7 of the
  peak, same flags). Job memory raised to 16 GB.
- The calibrated copy is written to a temporary name and renamed when done,
  so a killed run never leaves an uncalibrated copy that a rerun would take
  as calibrated. The partial copies of 427439 have to be deleted first.
- The quiet-Sun controller deleted the raw 1 December 2015 pair data on
  22 December at 15:45 (its cleanup step, `controller.py` line 630). The
  three uncalibrated full-scan copies made by the `none` tasks survive
  (582 time steps, 291 s each) and are now the input.

Cost: 12 P-AIRCARS runs. The controller's self-calibration runs on this day
took 2.5–3.7 h per pair, so at 4 at a time the test takes about 8–11 h.
24 copies of 4.2 GB on `/scratch` (39 TB free). Data and tables are all on
calculon; no ASVO request.

## 3. Test (b): solar self-calibration without a calibrator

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

The `none` variant of the full test is test (b).

## 4. Recommendation for 2013

1. **Nearest calibrator per channel (option c).** For every 2013 day, give
   P-AIRCARS the calibrator scans within ±24 h that cover its channels. It
   already accepts several calibrators and uses each for its overlapping
   channels. This calibrates a median 8 of 24 channels per day in set A and
   18 in set B, with calibrators 5–30 h away.
2. **The other channels:** a calibrator further away, applied before P-AIRCARS
   as in the test (Section 2), or self-calibration only. Which of the two,
   the full test decides. Channels 186/187 (set A) and 187/188 (set B) have no
   calibrator within a month.
3. **Not recommended:** one far same-channel calibrator for whole days. For
   set A it does not exist. For set B (`3C444_picket` or `HydA_picket`, 5–6 months) the tile
   phases from it would be mostly wrong, and a 3C444 bandpass can carry the
   Sun (Section 2).

What this needs:

- André's go for the full test (12 P-AIRCARS runs on calculon, about 8–11 h).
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
| full test | `scripts/calculon/qs2013/full-test.sbatch` |
| figures | `scripts/qs2013/figures.py`, `scripts/qs2013/snap_figure.py` → `figures/quiet2013/` |
