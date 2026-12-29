# Active-Sun pipeline (proposal, 29 Dec 2026)

Status: **proposal, not agreed by André yet.** Nothing runs on calculon.

## Why

GOES and Learmonth/e-Callisto checks let noise storms into the quiet-Sun list.
26 Nov 2024 has one compact source of 120–5700 MK in the scan mean, a total flux
3–200× a quiet disk, and V/I of 94–99 % with Q and U near 0. André decided (29 Dec
2026): such days go to an active-Sun list. They are not marked poor and not dropped.
An active-Sun pipeline runs beside the quiet-Sun one.

Figure `figures/active/qs_days_peak_tb.png`: the 14 days the quiet pipeline has
imaged. Six are above 10 MK in the scan mean in at least 5 channels.

## What it reuses

The active pipeline is the quiet-Sun controller (`scripts/calculon/qs/`) run a
second time with its own settings. It needs no new controller.

| | Quiet Sun | Active Sun |
|---|---|---|
| Day list | `configs/quiet/*.csv` | `configs/active/active_days.csv` |
| Recipe | `configs/quiet/recipe.yaml` | `configs/active/recipe.yaml` |
| Limits | `configs/quiet/controller.yaml` | `configs/active/controller.yaml` |
| Code on calculon | `~/mwa/qs/bin` | `~/mwa/active/bin` (its own copy) |
| State and products | `/scratch/andre_csillaghy/qs/<obsid>/` | `/scratch/andre_csillaghy/active/<obsid>/` |
| P-AIRCARS run names | `qs2_<obsid>_ch<n>` | `as1_<obsid>_ch<n>` |
| Controller job | `qs-controller` | `as-controller` |
| Status | `~/qs/status.md` | `~/active/status.md` |
| Stop file | `~/qs/STOP` | `~/active/STOP` |

Its own copy of the code means an install of the active pipeline never replaces a
file the quiet-Sun jobs are reading (fix F22).

## Shared things and how they are shared

- **P-AIRCARS server.** Both pipelines use the one Prefect server on the login node.
  At most 8 P-AIRCARS runs at once, for both together. The active P-AIRCARS jobs carry
  the Slurm name `qs-pc_self`, so the quiet controller already counts them without
  any change to its code. The active controller counts both and starts at most
  3 runs of its own (`limits.paircars_runs_own`).
- **ASVO.** At most 3 jobs on the account, any origin; both controllers already count
  every job on the account. The active pipeline makes no ASVO request without
  André's go (`recipe.status: gate`).
- **CPUs and scratch.** The quiet limits stay as they are. The active pipeline has
  its own, smaller ones.

## Code changes needed in the shared controller code

All with defaults that keep the quiet pipeline exactly as it is now:

1. `common.py`: the config folder from `QS_PROFILE` (default `quiet`), the day list
   from `controller.yaml` `catalogue:` (default: the present quiet lists).
2. `steps.py` `pc_tag`: the run name prefix from the recipe (`tag_prefix`, default `qs`).
3. `controller.py` `sbatch`: the Slurm job name prefix from `controller.yaml`
   (`job_prefix`, default `qs`), and the active P-AIRCARS stage keeps `qs-pc_self`.
4. `columns/__init__.py`: the column modules from `controller.yaml` `columns:`
   (default `[paircars]`). The active pipeline adds `columns/active.py`.

`queue()` and the quiet limits are not changed. These changes are agreed with the
quiet-Sun session before they are made; the quiet pipeline picks them up only at
its next install.

## Steps per day

The quiet run of the same day has already done the calibration. The active run
starts from it.

1. **extract**: the Sun visibilities again from the tar the quiet run used
   (`source.json`). No ASVO request for days the quiet pipeline imaged.
2. **as_cal**, per channel: the final calibrator tables of the quiet run (after
   `pc_xp` / `pc_xs`) copied into the active run folder. P-AIRCARS then uses them and
   does not solve the calibrator again.
3. **as_img**, per channel: P-AIRCARS self-calibration on the Sun and full-Stokes maps
   at the time step agreed below, over the whole scan.
4. **as_burst**, per day: light curve of the brightest source in every channel
   (I and V/I), a 15 s running median as background, bursts = frames above it by
   more than 5 σ of the off-Sun noise.
5. **figs**: the standard map figure (one AIA 193 Å panel top left, then every
   channel) at the scan mean and at the brightest burst; the dynamic spectrum from
   the maps; light curves; a movie.
6. **cleanup**: visibilities removed, maps and tables kept.

Days not imaged by the quiet pipeline (radio_burst, burst_event, goes_active) run
the quiet steps first (calibrator, `pc_xfit`, `pc_xsun`) under the active root,
then the steps above.

## Product: to decide with André

| Choice | Proposal | Why |
|---|---|---|
| Time step | 0.5 s | The finest the data have: the Phase III conversions are 0.5 s, the Phase I ones 0.5 s or 2 s. 0.25 s for Phase III needs a new ASVO request. |
| Frames | every 0.5 s over the whole scan | 240–350 frames per channel; bursts picked from them afterwards. |
| Stokes | I, Q, U, V | V/I is what marks a noise storm. |
| Channels | all 24 | Same as the quiet run. |

## First day

26 Nov 2024 (1416628816): the brightest storm, Phase III, calibrator 3C444,
quiet run finished.

## Gallery

To decide with André: a page in i4Ds/mwa-flares, or an "Active Sun" section of the
quiet-Sun gallery i4Ds/mwa-quiet-sun.

## The list

`configs/active/active_days.csv`, built by `scripts/active_list.py` (29 Dec 2026).
275 days, in this order:

| Group | Days | What |
|---|---|---|
| storm_imaged | 6 | imaged by the quiet pipeline, scan mean above 10 MK in ≥ 5 channels: 27 Aug 2014, 15 Oct 2014, 26 Nov 2024, 7 Oct 2025, 27 Dec 2025, 13 Jun 2026 |
| storm_partial | 2 | imaged, above 10 MK in 1–2 channels: 21 Nov 2024, 5 Dec 2024 |
| frames_bright | 1 | 17 Sep 2014: single 10 s frames up to 8.9× the scan mean, with a frequency drift; solar or interference, not confirmed |
| radio_burst | 13 | Phase III, GOES-quiet, Learmonth or ASSA burst in the scan |
| burst_event | 27 | burst candidates of `docs/burst-imaging-plan.md` |
| goes_active | 226 | Phase III, a flare of C1 or above within 1 h |

15 Oct and 27 Aug 2014 had bad maps in the old gallery. Whether their bright
source is a storm or a calibration error is not confirmed.

Column `data`: 9 days have the quiet run's tar, 22 a tar on the NAS, 9 an ASVO job
submitted in October, 5 are embargoed, 230 need an ASVO request.

A day the quiet pipeline finishes later with a scan mean above 10 MK in ≥ 5 channels
goes to the list when `active_list.py` is run again.
