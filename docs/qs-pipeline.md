# Quiet-Sun archive pipeline (calculon)

The same steps for every observation in `configs/quiet/quiet_noon_2013_2015.csv`.
P-AIRCARS is the only method (decided 10 December 2026).

## Steps per observation

1. **locate**: find the data on the NAS. ASVO only if nothing is there, at most
   3 ASVO jobs on the account at once. Requests and downloads run ahead of the
   processing, for the next days in the list. Downloaded days wait as "ready",
   at most 6 on scratch (`days_ready_ahead`); data on the NAS do not count.
2. **extract**, **derive**: unpack; read time range, Sun position and reference
   tile from the data. Data converted with AOFlagger on are rejected.
3. **pc_self**, per channel pair: P-AIRCARS with the calibrator, polarisation
   calibration, self-calibration, full Stokes, 10 s maps over the scan
   (the 4 December 2015 recipe, `configs/quiet/recipe.yaml`).
4. **pc_xfit**, per day, once every pair has run: the calibrator's cross-hand
   phase fitted over all coarse channels with P-AIRCARS's own fit
   (`fitted_crossphase`). P-AIRCARS fits it itself only when the calibrator
   channels are 40 kHz or less; then this step does nothing. Figure
   `23_pc_xfit`: the phase per channel and the fit.
   **pc_xp**, per pair, only when the fit was made: the pair run again with the
   fitted phase (fix F23). The first run is kept under `out/pass1/`. The
   attenuator-scaled bandpass tables go with it; a run that warns that they
   are missing fails.
   **pc_xsun**, per day, once every pair has its run: the cross-hand phase
   checked on the Sun (fix F25). At these frequencies the Sun shows no linear
   polarisation, so where Stokes V is strong (a noise storm) U should be about
   zero. The angle between U and V, where I is above half its peak, is the
   phase error. **pc_xs**, per pair, only when that angle is above 10° and the
   polarisation above 2 % of I: the pair run again with the phase corrected by
   the angle. The run before is kept under `out/pass2/`. Without a storm the
   Sun cannot tell, and the calibrator phase stays.
5. **pc_check**, per pair: the calibrator imaged with its own solutions
   (test C07). Skipped without a calibrator.
6. **pc_qa**, per pair: the 26 tests of `docs/qa-tests.md`. A failed test
   marks the pair `poor`, except the known ones in `quality.not_poor`
   (I09, I10). D04 (broken tiles) counts since the patch was installed on 19 Dec 2026.
7. **figs**, **cleanup**: figures for the page; visibilities removed.

## Data on the NAS (19 Dec 2026)

`/mnt/nas05/data02/MWA_data/data` holds the MWA tars (`mwa_data`, `mwa_data2`;
`quiet_sun` is empty). Of the 305 catalogue days, 9 have their Sun observation
there, all in `mwa_data2`. Five also have their calibrator: 12 Jul 2014,
26 Mar 2015, and 1, 4 and 8 Dec 2015 (1 and 4 Dec are done). `mwa_data2`
also has 17 other 2014–2015 observations from catalogue days, at other hours
than the catalogue's noon one. The rest of both folders is 2022–2026.
The other 296 days need ASVO. Target resolution stays 0.5 s / 40 kHz.

What the NAS copies of the three new days are (locate, 19 Dec 2026):

| Day | Sun | Calibrator |
|---|---|---|
| 12 Jul 2014 | 10 s / 160 kHz, AOFlagger on: rejected | 4 s / 160 kHz, AOFlagger on: rejected |
| 26 Mar 2015 | 0.5 s / 160 kHz, AOFlagger off: used (see below) | 4 s / 160 kHz, off: accepted |
| 8 Dec 2015 | 0.5 s / 160 kHz, AOFlagger off: used (see below) | 4 s / 160 kHz, off: accepted |

Every observation needs 0.5 s / 40 kHz. The 160 kHz NAS copies of 26 March,
1 December and 8 December 2015 (Sun and calibrator) are exceptions for these
observations only, so they are not downloaded again (André, 21 Dec 2026;
`controller.yaml` `resolution_exceptions`, the one list the controller and test
D02 both read; D02 reports them as a warning). No other day accepts 160 kHz. 12 Jul 2014
had AOFlagger on in both NAS copies; André allowed a new ASVO request for its
Sun and calibrator (19 Dec 2026, `controller.yaml` `rerequest`, the only
exceptions to the never-re-request rule).

## P-AIRCARS version

Every job uses the install named in recipe `paircars.version` (`new`:
calculon-new, upstream `ddd88cb` + 6 patches). The stage jobs set it
themselves; `pc_run` refuses another version and records it in
provenance.json. Before 19 Dec 2026 a `PAIRCARS_ENV` inherited from the
shell that started the controller made the first gate runs (26 Mar and 8 Dec
2015) use the old install. Those runs were stopped and moved to
`/scratch/andre_csillaghy/paircars/old_version_20261219`, and the days restarted.

## P-AIRCARS runs from Slurm jobs (20 Dec 2026)

The controller starts P-AIRCARS from inside Slurm jobs, on compute nodes. The
Prefect server and its database run on the login node. On 19 Dec this went wrong:

- `run-mwa-paircars` looks for the server at `0.0.0.0:4260`, which on a compute
  node is the compute node itself. It found nothing, started a second server and
  database on `calc-c-001`, and rewrote the shared settings file. That server
  stopped with its job (20:05). From then on every run, ours and the other
  session's, got "500 Internal Server Error".
- 22 runs at once also strained the server, and two runs started in the same
  millisecond got the same P-AIRCARS job id.

What changed:

| Change | Where |
|---|---|
| P-AIRCARS is submitted through `paircars_submit.py`. It checks the login-node server and its database and never starts a server. | `scripts/calculon/overnight/paircars_submit.py`, `burst_series.sh` |
| The controller starts no P-AIRCARS run while the server or its database does not answer. | `controller.py` `prefect_ok` |
| At most 8 P-AIRCARS runs at once. | `controller.yaml` `limits.paircars_runs` |
| Submissions one at a time, 5 s apart. | `burst_series.sh` |
| P-AIRCARS logs are kept at clean-up (`out/<run>/logs`). | `steps.py` `cleanup` |
| Two jobs writing `metrics.json` at once no longer crash or lose values. | `common.py` |

## ASVO requests: giant-squid 3 (20 Dec 2026)

ASVO changed its request interface in November and December 2026. Our
giant-squid 2.5.0 (in the MWA image) still sent `no_rfi=true`, but ASVO stored
`no_rfi: false`, so the 12 July 2014 jobs 1151441 and 1151442 came back with
AOFlagger on. A request made on the website (job 1152009) kept it off.

| Change | Where |
|---|---|
| Requests and downloads use giant-squid 3.0.1, from its Python package in `~/mwa/giant-squid-3.0.1/venv` (the 3.0.1 program needs a newer system library than the nodes have). | `common.py` `giant_squid`, `controller.py`, `steps.py` `download` |
| The recipe's `asvo_params` are passed as 3.0 options (`no_rfi=true` gives `--no-rfi`). | `common.py` `asvo_options` |
| After each request the controller reads the settings ASVO stored. A job without `no_rfi` is marked `rejected` and never downloaded. | `controller.py` `asvo_step` |

The new ASVO default time step is 2 s; we always give `--avg-time-res`.

**12 July 2014 Sun, 2 s.** André accepted ASVO job 1152009 (2 s / 40 kHz,
AOFlagger off) for 1089174016 as an exception; 0.5 s can be requested later.
It is listed in `controller.yaml` `resolution_exceptions`; test D02 shows it as a warning.

## Fix library

`configs/quiet/fixes.yaml` lists every problem solved by hand so far (F1–F23),
with its symptom and what the pipeline does about it.

- A failed stage is retried only if a library entry says a retry helps
  (out of memory: twice the memory; node failure or cancel; database timeout).
- A failure no entry matches is not retried. It appears under "New problems"
  in `~/qs/fixes.md`, written every controller tick.
- After the tests, the entries the failed tests point to are listed on the page.

A problem fixed by hand gets an entry before the next run.

## Files

| What | Where |
|---|---|
| Recipe | `configs/quiet/recipe.yaml` |
| Limits, resources, day list (`gate`) | `configs/quiet/controller.yaml` |
| Fix library | `configs/quiet/fixes.yaml`, `scripts/calculon/qs/fixes.py` |
| Tests | `src/solarburst/qa/`, `configs/qa/` |
| Controller | `scripts/calculon/qs/` (install: `bash scripts/calculon/qs/install.sh`) |
| Status on calculon | `~/qs/status.md`, `~/qs/fixes.md` |
| Page (Mac) | `scripts/qs_pull.py`, `scripts/qs_compare.py`, `scripts/qs_page.py` |

## Wrapper replaced while it ran (20 Dec 2026, fix F22)

8 of the 26 Mar 2015 pairs finished in P-AIRCARS ("Successful", images written) but were marked
failed with "no result line". `install.sh` had replaced `~/mwa/qs/bin/burst_series.sh` on the NFS
home (same content, new file time). A bash on a compute node that is still reading the old file
then stops without an error at its next read. A test on calc-c-004 showed this: the lines after
the loop never ran, exit code 0. Now each run copies the wrapper to `/scratch/<user>/qs/jobs/` and
runs the copy, `install.sh` keeps file times and compares content, and such a failure is retried once.

## Cross-hand phase over the band (22 Dec 2026, fix F23)

On 26 Mar 2015 the calibrator 3C444 is a 160 kHz copy. P-AIRCARS then keeps one
raw cross-hand phase per channel, and inside 195.8 MHz these scatter by up to
330°. Stokes V came out as U there. Fitted over the whole band, the same pair
gave V/I +0.61 instead of −0.01 (deep dive, `docs/deepdive-mar26-2015.md`).
The steps `pc_xfit` and `pc_xp` now do this for every day whose calibrator
channels are wider than 40 kHz.

- 26 Mar 2015: all 12 pairs run again with the fit (André, 22 Dec 2026). The
  visibilities are extracted again from the NAS tars (the clean-up had removed them).
- 1 and 8 Dec 2015 (Cen A, 160 kHz): also run again with the fit (André,
  22 Dec 2026). 8 Dec is extracted again from the NAS tars; 1 Dec still had its
  visibilities.
- The other finished days are not touched. A finished day runs new steps only
  when its states are reopened.

## Cross-hand phase checked on the Sun (28 Dec 2026, fix F25)

On 1 Dec 2015 the Cen A cross-hand phase is −16° to −5° up to 180 MHz and
jumps to +21°, +137° and +130° at 196, 216 and 239 MHz. With it the noise
storm's V came out partly as U (U/I −5.5 to −6.5 %), with the wrong sign at
216–241 MHz. Why the calibrator phase jumps is not confirmed.

The three pairs were run again with the phase set to −11.3°, the median Cen A
phase at 130–180 MHz. U/I went to −0.3, −0.5 and −0.9 %; V/I is +10.1, +12.5
and +13.2 %; I did not change. These runs are now the 1 Dec results (André,
28 Dec 2026); the runs before are under `out/pass2/`.

The steps `pc_xsun` and `pc_xs` do this for every day still in processing.
Run on the 1 Dec maps from before the rerun, `pc_xsun` picked the same three
pairs and gave −13.5°, −15.1° and −14.9°. It also picked 178 MHz (angle
−10.7°), which was not run again. Days already cleaned up are not checked
(state `skip`); they are checked only on André's go.

## Phase III days, 2024–2026 (24 Dec 2026)

The controller also reads `configs/quiet/quiet_noon_phase3_2024_2026.csv` (506 days). The steps are
the same. What differs for MWAX data:

| | Phase I | Phase III |
|---|---|---|
| Sun as stored | 0.5 s / 40 kHz possible | 0.25 s / 160 kHz |
| Sun conversion | 0.5 s / 40 kHz | 0.5 s / 160 kHz, 160 kHz edge flag |
| Calibrator conversion | 0.5 s / 40 kHz | 2 s / 160 kHz (stored at 2 s / 10 kHz) |
| MS per conversion | two coarse channels (`ch84-85`) | one coarse channel (`ch101`) |

AOFlagger stays off for both. The values are in recipe `data.mwax` and QA limits `data.mwax`.
A calibrator at 160 kHz means the cross-hand phase step (pc_xfit, F23) runs for every day.

First days (gate): 27 Dec 2025 (Hyd A, calibrator already on the NAS), 7 Oct 2025 and
13 Jun 2026 (3C444). All three are quiet in GOES and radio and within 15 min of noon.
