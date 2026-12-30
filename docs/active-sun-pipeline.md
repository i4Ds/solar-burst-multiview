# MWA bursts pipeline (proposal, 29 Dec 2026)

Status: **agreed by André on 30 Dec 2026** ("Agree, go ahead"), first day 26 Nov 2024. It builds on the quiet-Sun pipeline (André, 29 Dec 2026: "it is building up on this one"). Its development session is a sub-session of the quiet-Sun session and reports to it; André decides.

André, 29 Dec 2026: quiet and active Sun are related, and all solar activity is kept.
A noise storm found by the quiet pipeline moves to the bursts pipeline. There, every
burst is imaged at the highest time resolution and marked so it can be found again.

## Why

GOES and Learmonth/e-Callisto checks let noise storms into the quiet-Sun list.
26 Nov 2024 has one compact source of 120–5700 MK in the scan mean, a total flux
3–200× a quiet disk, and V/I of 94–99 % with Q and U near 0. André decided (29 Dec
2026): such days go to an active-Sun list, are not marked poor and not dropped, and
an active-Sun pipeline runs beside the quiet-Sun one.

André's answers on 29 Dec 2026:

- The product is always at the best resolution the archive has, with new ASVO
  requests where needed. A finer MS replaces the older one.
- Full Stokes (I, Q, U, V).
- The gallery is called **mwa-bursts**. It takes in all the burst work done so far
  (October 2026 in Perth, the 30 Sep 2022 flare).
- Every MS requested from ASVO goes to one place.
- The work is integrated with the STIX work. Every burst is shown with the other
  observatories (STIX, e-Callisto, GOES, AIA).

Figures: `figures/active/qs_days_peak_tb.png` (the 14 quiet-pipeline days, six
above 10 MK), `figures/active/october_bursts_contact.png` (the 21 October events).

## Burst work that already exists

| What | Where | Content |
|---|---|---|
| October board | `~/mwa-board/board.json`, calculon `~/mwa/board`, `~/mwa/products` | 22 events, 35 finished products: 4 s Stokes I at channel 127 at the burst peak; 1449551392 at 2 s in 11 channels |
| Archive events | `docs/archive-events.md`, `docs/burst-imaging-plan.md` | the same events with positions, T_B and GOES/STIX notes |
| 30 Sep 2022 flare | i4Ds/mwa-flares, `scripts/flare_site.py`, `docs/burst025s-significance.md` | 0.25 s, 2 s and 10 s bursts at 144 MHz on AIA, STIX |
| STIX–MWA | i4Ds/STIX-MWA `_results/` | STIX flares during MWA observations (4,354; 123 M/X with archived MWA data), e-Callisto burst list and ranking |
| Noise storms | `/scratch/andre_csillaghy/qs/<obsid>/` | quiet-pipeline products of the storm days, 10 s full Stokes |

All of these go into mwa-bursts. The October products are shown as they are, with
their recipe (4 s, one channel, Stokes I), until the new pipeline has redone them.

What of this is in the bursts pipeline now (29 Dec 2026), and what is not yet:

| October work | Now | Not yet |
|---|---|---|
| e-Callisto burst ranking (549 bursts, STIX-MWA `ecallisto_mwa_bursts`) | in the list, group `ecallisto_burst` (504 observations, 2023–2026) | its ASSA spectrograms beside each burst |
| STIX flares during MWA (123 M/X) | in the list, group `stix_flare` | STIX light curve and position beside each burst |
| October board (22 events, 35 products, 28 movies, 1 judgement) | in the list, group `burst_event`; contact sheet | products on the mwa-bursts gallery |
| STIX-MWA code (`helper_functions/stix.py`, `ecallisto.py`, `spectrogram.py`, `compare_mwa_stix_locations.py`) | named as the context step | called from the context step (step 6) |
| 30 Sep 2022 flare (mwa-flares) | listed | moved into mwa-bursts |

The "not yet" column is the context step and the gallery. Both are built with the
first day.

## One place for the data

- Every ASVO product goes to `/mnt/nas05/data02/MWA_data/data/mwa_data2` (already the
  quiet pipeline's `download_to` and the October watcher's target).
- One ledger: `configs/asvo_jobs.csv` (every job, its parameters, its tar),
  `configs/calculon_obs.csv` (every tar on the NAS). Both pipelines read them before
  any request; a tar already there is never requested again.
- Best resolution: the raw visibilities (`submit-vis`) where the archive has them,
  converted on calculon with Birli `--no-rfi` at the native resolution
  (Phase III Sun 0.25 s / 160 kHz; Phase I 0.5 s / 40 kHz). Calibrators: one MS at
  their best resolution, shared by every day that uses them.
- When a finer MS of an observation exists, the coarser MS is deleted. Each
  deletion is listed and confirmed by André first.

## What it reuses

The bursts pipeline is the quiet-Sun controller (`scripts/calculon/qs/`) run a second
time with its own settings. It needs no new controller.

| | Quiet Sun | Bursts |
|---|---|---|
| Day list | `configs/quiet/*.csv` | `configs/active/active_days.csv` |
| Recipe | `configs/quiet/recipe.yaml` | `configs/active/recipe.yaml` |
| Limits | `configs/quiet/controller.yaml` | `configs/active/controller.yaml` |
| Code on calculon | `~/mwa/qs/bin` | `~/mwa/active/bin` (its own copy) |
| State and products | `/scratch/andre_csillaghy/qs/<obsid>/` | `/scratch/andre_csillaghy/active/<obsid>/` |
| P-AIRCARS run names | `qs2_<obsid>_ch<n>` | `as1_<obsid>_ch<n>` |
| Controller job | `qs-controller` | `as-controller` |
| Status | `~/qs/status.md` | `~/active/status.md` |

Its own copy of the code means an install never replaces a file the quiet-Sun jobs
are reading (fix F22).

## Shared things

- **P-AIRCARS server.** One Prefect server, at most 8 P-AIRCARS runs at once for both
  pipelines. Both controllers count the runs of both (`qs-pc_*` and `as-pc_*`) against
  `paircars_runs: 8`, and each caps its own with `paircars_own`: 5 quiet, 3 bursts
  (André, 30 Dec 2026).
- **ASVO.** At most 3 jobs on the account, any origin. Both controllers count every
  job on the account (`giant-squid list`), and read, count and submit inside one shared
  lock (`~/qs/locks/asvo.lock`), so two ticks cannot both submit. Each controller
  downloads and re-requests only the jobs in its own root.
- **CPUs and scratch.** Quiet 768 CPUs, bursts 192: 960 together, to be told to André
  before the quiet pipeline resumes.

## Intake: where the days come from

Two lists, both read only by the bursts pipeline:

1. `configs/active/active_days.csv` (from `scripts/active_list.py`): the days known
   today, in groups (noise storms, bright frames, radio bursts, October events,
   STIX M/X flares, GOES-active Phase III days).
2. The quiet pipeline's hand-off list, live on calculon since 29 Dec 2026 (André's
   go; quiet side commit 951d417, `scripts/calculon/qs/activity.py`, thresholds in
   `configs/quiet/recipe.yaml` `activity:`):
   - per day `/scratch/andre_csillaghy/qs/<obsid>/activity.json`: `verdict`
     (`quiet`, `active` or `unknown`), `reasons` (compact source, V/I, frame
     variability, burst frames), the thresholds used, and per channel the peak over
     the disk, the largest V/I, the frame max/min ratio, compact yes/no, the burst
     frames in the 10 s maps and active yes/no. `unknown` means no maps (a failed
     run); such a day is never handed over on that alone.
   - all days `/scratch/andre_csillaghy/qs/active_handoff.csv`, one row per active
     day, columns `obsid,date,made,reasons,active_channels,quiet_root,cleanup_ok`
     (`reasons` and `active_channels` separated by `;`). The quiet side rewrites it
     whole each tick (temporary file, then rename), so a read never sees half a file.
   Its rules: a noise storm = median brightest point ≥ 3× the disk level, median
   |V/I| ≥ 0.3, at most 30 beams, in ≥ 2 channels. A burst = a 10 s frame ≥ 2× the
   channel median and ≥ 3× the disk level, seen within 6 s in a channel ≥ 5 MHz
   away. Bright frames in both channels of one pair at 178 MHz (12 Jul 2014,
   1 Dec 2015) are in the TV/DAB band and are not counted. `bright_channels`
   (median brightest point ≥ 10 MK) is reported only, not a reason. Its burst times
   are 10 s frames, pointers for where to look; the native-step burst catalogue
   below is the real one.

   First hand-off (29 Dec 2026): 12 days, all finished by the quiet run. Eight were
   already in `active_days.csv`; four came only from the hand-off (26 Mar 2015,
   14 and 18 Dec 2024, 2 Jan 2025) and form the group `quiet_handoff`. A copy is
   `configs/active/quiet_handoff.csv`; `active_list.py --handoff` reads it, and the
   column `quiet_handoff` gives the quiet side's reasons for every day it handed
   over. Figure: `figures/active/quiet_handoff_days.png`.

   André (29 Dec 2026): "we will keep two separate lists for now". The quiet list
   does not change; the hand-off adds days to the bursts list.

A day from the hand-off list is taken only when `cleanup_ok` is true. A day whose
pairs failed still gets it (a failed stage counts as finished after its retries). A
day that fails before any maps exist has verdict `unknown` and is never handed over;
if it matters (a known flare day), it comes in through `active_days.csv`. A day in
both lists is taken once. The bursts controller reads the hand-off file on
every tick, so a storm the quiet pipeline finds starts here without anyone's action.

## Days in both lists

The noise-storm days are also in the quiet catalogue. Rule: the bursts pipeline
takes a day only when the quiet pipeline has finished it (`cleanup.ok` under
`/scratch/andre_csillaghy/qs/<obsid>/state`, read only) or will never run it
(Phase III days that are not quiet, days not in the quiet catalogue). So the two
never process the same observation at the same time, and the quiet `queue()` is not
changed.

## Changes in the shared controller code

Defaults keep the quiet pipeline exactly as it is. The quiet-Sun session agreed in
principle on 29 Dec 2026 (decision is André's).

1. `common.py`: config folder from `QS_PROFILE` (default `quiet`); day list from
   `controller.yaml` `catalogue:`.
2. `steps.py` `pc_tag`: prefix from the recipe (`tag_prefix`, default `qs`).
3. `steps.py` calibrator folder (`CALDIR = paircars/data/qs_<cal>_ch<pair>`, read
   also by `cal_selfcheck.py`): the same prefix. Otherwise a day that moves to the
   bursts pipeline would run P-AIRCARS in, and clean up, the quiet pipeline's copy
   of the same calibrator.
4. `controller.py` `sbatch`: job-name prefix from `controller.yaml` (`job_prefix`,
   default `qs`).
5. `columns/__init__.py`: column modules from `controller.yaml` `columns:`
   (default `[paircars]`); the bursts pipeline adds `columns/bursts.py`.

A new test in `test_controller.py` checks that without `QS_PROFILE` and the new keys
the tags, job names, calibrator folders and column list are exactly today's. The
existing tests must pass before anything is pushed. `queue()` and the quiet limits
are not changed.

## Steps per day

1. **locate / ASVO / download**: the best-resolution data, as above.
2. **convert**: Birli `--no-rfi` at native resolution, one MS per coarse channel.
3. **calibrate**: the quiet recipe's calibration (calibrator, `pc_xfit`, `pc_xsun`).
   For a day the quiet pipeline already did at the same resolution, its tables are
   copied instead.
4. **image**, per channel: P-AIRCARS self-calibration and full-Stokes maps at the
   native time step over the whole scan.
5. **bursts**, per day: light curve of the brightest source per channel (I and
   V/I); background = 15 s running median; a burst = frames above it by more than
   5 σ of the off-Sun noise. Each burst is imaged at the native time step (0.25 s
   Phase III, 0.5 s Phase I), gets an ID and a row in the burst catalogue (below).
6. **context**, per burst: STIX (flare list, light curve, position), e-Callisto
   spectrum, GOES, AIA 193 Å, NOAA regions, from the STIX-MWA code.
7. **figs**: the standard map figure (one AIA 193 Å panel top left, then every
   channel) at the scan mean and at each burst; MWA dynamic spectrum from the maps
   beside e-Callisto and STIX; light curves; a movie.
8. **cleanup**: visibilities removed, maps and tables kept.

## Burst IDs and the burst catalogue

**ID:** `<obsid>_<YYYYMMDDThhmmss.s>_<MHz>`, e.g. `1419137296_20241225T043512.3_162.56`.

- Time: UTC centre of the peak frame, to 0.1 s.
- MHz: the channel centre as written in the FITS header of the product the burst
  is measured on, 2 decimals. Not from the coarse-channel number: P-AIRCARS shifts
  the fine-channel frequencies by about −0.2 MHz (12 Jul 2014 interference test).
- One ID per burst per channel. Bursts in several channels that overlap in time get
  one `event_id` (`<obsid>_<YYYYMMDDThhmmss.s>`, start of the earliest channel).
- The ID never changes. On a rerun a burst whose start–end interval overlaps an
  old one in the same channel keeps the old ID. This still works when the rerun
  uses a finer time step (0.5 → 0.25 s, or a finer MS from ASVO). When several new
  bursts fall inside one old one, the old ID becomes their `event_id` and each
  piece gets its own ID, noted `split from <old id>`. New bursts get new IDs;
  bursts no longer found keep their row, marked `gone` with the run that lost them.

The same ID names the burst's maps, figures, movie, gallery anchor and its STIX /
e-Callisto context, so a burst can be found from any of them.

**Catalogue:** `/scratch/andre_csillaghy/active/bursts.csv`, one row per burst, rebuilt
from per-day files `<root>/<obsid>/bursts/bursts.csv`; a copy goes into the repo
(`configs/active/bursts.csv`) and to the gallery.

| Column | Content |
|---|---|
| `burst_id`, `event_id`, `obsid` | as above |
| `t_start`, `t_peak`, `t_end`, `duration_s`, `n_frames` | UTC, from the native-step light curve |
| `freq_mhz`, `coarse_chan` | channel |
| `tb_peak_mk`, `flux_sfu`, `snr` | Stokes I at the peak frame |
| `vi`, `qi`, `ui` | polarisation fractions at the peak |
| `x_arcsec`, `y_arcsec` | helioprojective position of the peak |
| `dt_s` | time step used (0.25 or 0.5) |
| `origin`, `origin_test`, `note` | `solar` or `instrumental`, the test that set it, the evidence. A test on a single frame alone never sets `instrumental`. The only instrumental case with evidence so far is narrowband interference (< 0.2 MHz, one fine channel). |
| `stix_flare`, `ecallisto`, `goes_class` | context matches |
| `split_from` | old ID, if this burst is a piece of one |
| `products` | path of the burst's maps and figures |
| `run`, `status` | pipeline version that found it; `ok` or `gone` |

## First day

**26 Nov 2024, 1416628816**, the brightest noise storm (André, 29 Dec 2026: "26 Nov
2024 first"). Scan-mean peak 5734 MK, noise storm in 21 channels and bursts in 6 by
the quiet activity step. No STIX flare.

The quiet run used a 0.5 s MS. The best resolution, 0.25 s, needs a new ASVO request
for the raw visibilities (one job, counted against the limit of 3); the 0.5 s MS is
replaced by the finer one, deleted only after André confirms. The request, the
install and the run all wait for André's go.

Next: 25 Dec 2024, 1419137296 (type II, GOES M4.9, STIX flare, e-Callisto). Its raw
visibilities (ASVO 1114407) and a no-AOFlagger calibrator MS (1419161128, ASVO
1114408) are already on the NAS.

## The list

`configs/active/active_days.csv`, built by `scripts/active_list.py`. 840 observations
(29 Dec 2026), in this order:

| Group | Days | What |
|---|---|---|
| storm_imaged | 9 | quiet pipeline, scan mean above 10 MK in ≥ 5 channels: 27 Aug 2014, 15 Oct 2014, 26 Nov 2024, 14 Dec 2024, 18 Dec 2024, 2 Jan 2025, 7 Oct 2025, 27 Dec 2025, 13 Jun 2026 |
| storm_partial | 4 | quiet pipeline, above 10 MK in 1–4 channels: 21 Nov 2024, 5 Dec 2024, 7 Jan 2025, 10 Jan 2025 |
| frames_bright | 1 | 17 Sep 2014: single 10 s frames up to 8.9× the scan mean, frequency drift; solar or interference, not confirmed |
| quiet_handoff | 1 | handed over by the quiet activity step, in no group above: 26 Mar 2015 (storm in 3 ch, bursts in 5) |
| radio_burst | 13 | Phase III, GOES-quiet, Learmonth or ASSA burst in the scan |
| burst_event | 27 | the October candidates; 21 have a board product |
| ecallisto_burst | 504 | e-Callisto bursts (ASSA 56/57) during an archived MWA Sun observation, strongest first |
| stix_flare | 67 | STIX M/X flares seen from Earth during an archived MWA observation (G0060 snapshots left out) |
| goes_active | 214 | Phase III noon scans with a flare of C1 or above within 1 h |

A day is listed once, in its first group; the column `quiet_handoff` gives the quiet
side's reasons for every day it handed over. More quiet days were pulled since the
first list, so three hand-off days are now in storm_imaged.

21 Nov 2024 (storm_partial: one channel, 268.72 MHz, at 48 MK), and 7 and 10 Jan
2025, are quiet by the quiet side's storm and burst rules; its brightness may come from the Phase III flux scale
(not confirmed). It stays on the list until its maps are checked.

15 Oct and 27 Aug 2014 had bad maps in the old gallery; whether their bright source
is a storm or a calibration error is not confirmed. For stix_flare the first MWA
observation of the flare is listed; it may be a short snapshot.

Column `data`: 9 have the quiet run's tar, 41 a tar on the NAS, 5 are embargoed,
the rest need an ASVO request.
