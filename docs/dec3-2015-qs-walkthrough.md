# 3 December 2015 on the quiet-Sun pipeline: what went wrong and why

Sun observation 1133149192 (03:39–03:44 UT, the scan of Sharma & Oberoi 2020, Figure 4),
calibrator Cen A 1133139776. All 24 coarse channels (12 pairs), recipe v2:
P-AIRCARS with calibrator, intensity and polarisation self-calibration, 10 s images.
Written with the method of [deep-dive-template.md](deep-dive-template.md).

## 1. The oddities and the check

The first run (22 Dec 2026) gave two odd results:

- **Only 6 of 12 pairs made images** (expected 12).
- **All 6 working pairs were rated "poor".** Every one failed the same check, C03:
  "interference in the calibrator data", at 50–220 σ (the fail limit is 12).

Smallest data set that shows both: pair 93-94 (119–120 MHz).
Tracked quantities: the number of runs that finish, and the C03 value of Cen A.

![R0](../figures/quiet2015/dec3_rerun/R0_maps_first_run.svg)

*Figure R0. The 6 pairs that finished in the first run, mean of 28 × 10 s,
with AIA 193 Å in the first panel.
All bands show the quiet Sun about 1.3–1.5 R☉ across, with peaks of 0.8–1.0 MK,
brightest in the south-west.*

## Part A. Background

**Channel pair.** P-AIRCARS runs on two neighbouring coarse channels at once.
A coarse channel is 1.28 MHz wide and is made of 32 fine channels of 40 kHz.

**Edge and centre channels.** The MWA's filter that cuts out each coarse channel
is weaker at both edges, and the centre fine channel carries a spike.
The archive's conversion (Birli) flags these channels: 2 at each edge and the centre one.
Flagged means "do not use".

**Dask workers.** P-AIRCARS splits its work over small helper jobs ("workers"),
each with a fixed share of memory. If a worker needs more, it is killed.
After 4 killed workers the step gives up.

**Fix library.** When a run fails, the controller reads the log, matches it to a
known problem (F1, F2, ...) and retries with a change.
F2 "out of memory" doubles the memory per worker. F19 "no result" retries unchanged.

**The `.reset` marker.** At its start P-AIRCARS removes every flag from its input
files and sets all weights to 1. It then leaves a marker file `.reset` in the file.
A file that already carries the marker is left alone.

## Part B. Step by step

### B1. Every first try ran out of memory

![R1](../figures/quiet2015/dec3_rerun/R1_attempts.svg)

*Figure R1. Every P-AIRCARS run of 22 Dec 2026, one row per pair. The number in a bar is the memory per worker.*

- All 12 first tries had 3.85 GB per worker. 11 of them were killed while
  cutting the Sun data into time pieces (`KilledWorker` in the log).
- The retries with 7.7 GB (fix F2) worked for every pair that got a clean retry:
  93-94, 103-104, 113-114, 125-126, 153-154, 169-170.
- The same happens on other days: the controller log shows the F2 retry on
  12 of 12 pairs for 1093148224, 1094959208 and 1097380880.
  So every pair of every day starts with a wasted run of 20–60 min.

### B2. Why the retries of the other 6 pairs failed

| Pair | First try | Retry |
|---|---|---|
| 62-63, 69-70, 76-77 | out of memory | died in 10 s at 11:47: the shared scratch disk was not reachable from node calc-c-005 |
| 139-140 | out of memory | the same at 12:57, on calc-c-003 |
| 84-85 | out of memory | P-AIRCARS waited 2 h for workers that never started; cancelled. Its third try's worker job died in 1 s on calc-c-007 |
| 187-188 | its worker job died in 1 s on calc-c-007, so no log at all | retried with the same memory (F19, not F2), then out of memory |

None of these failures comes from the data. They are memory, two short
outages of the scratch disk, and node calc-c-007 (7 jobs died there with exit
code 53 on 22 Dec, also the 2013 calibrator test).

### B3. Cen A loses its flags at the start of P-AIRCARS

![R2](../figures/quiet2015/dec3_rerun/R2_cena_flags.svg)

*Figure R2. Cen A, pair 93-94, median Stokes I per fine channel on 50–500 m baselines.
Top: the file as unpacked from the archive copy; grey channels are flagged.
Bottom: the same file after P-AIRCARS started; nothing is flagged.
Red arrows: the channels check C03 reports as interference.*

- The unpacked Cen A file has 10 of 64 fine channels flagged (edges and centres)
  plus 7 % of all data (flagged tiles).
- The copy P-AIRCARS used has **no flags at all**.
  The log says why: "Resetting previous flags and weights", then
  "Restoring flags of measurement set: .../qs_1133139776_ch93-94/...".
- The outermost edge channels are up to 30 % weaker; the centre channel is 4 % stronger.
  Check C03 compares each channel with its neighbours and so sees them as interference.
  All 8 channels it names are edge or centre channels.
- P-AIRCARS does not flag the edges again: its calibrator flagging says
  "Measurement set is already frequency averaged. Not flagging coarse channel edges."
- The recipe asks for this: its P-AIRCARS options start with `--do_forcereset_weightflag`,
  which clears the flags even when the `.reset` marker is there.

### B4. Why the earlier fix does not cover this

The 4 December deep dive found flags lost at two places, and the fix (patch bb30cde,
our P-AIRCARS default since 19 Dec) covers only the second:

| Place | What it does | Fixed? |
|---|---|---|
| 1. Start of the run (`reset_weights_and_flags`) | clears all flags of Sun and calibrator, when `--do_forcereset_weightflag` is set | no: the quiet-Sun recipe sets it |
| 2. Calibrator flagging after each bandpass round (`run_postcal_flag`) | cleared all flags before flagging again | yes: bb30cde keeps the flags already there |

The 4 December reference run of the walkthrough (pair 76-77, `cenaflag`) was started
*without* the reset option, so the Cen A flags survived place 1 and the patch kept them at place 2.
The 24-channel 4 December run and the quiet-Sun recipe both run *with* the reset,
so the patch has nothing left to keep (as noted on 19 Dec: "its Cen A copy had no hand flags to keep").

## Tracked quantities

| Step | Runs that finished | C03, Cen A 93-94 |
|---|---|---|
| Unpacked Cen A file (10 channels flagged) | – | not measured; edges and centre flagged, spectrum smooth |
| First tries, 3.85 GB per worker | 0 of 12 | – |
| Retries, 7.7 GB per worker | 6 of 12 (the other 6 hit cluster faults) | 50.5 σ (fail) |
| Rerun of the 6 failed pairs (started 23 Dec) | running | – |

## Found in the code, not confirmed by a test

- **The calibrator flags are cleared on every quiet-Sun day.** Shown on 3 Dec
  (Figure R2). Other days pass C03 (1093148224, 1097380880) and fail it
  (1089174016, 1094959208); why they differ is not checked.
- **Effect on the maps: not confirmed.** The bandpass is solved per fine channel,
  so weak edge channels may be calibrated out. Flagged tiles that come back could
  disturb the calibration. Not tested.

## Where the code differs from the 4 December recipe

- The 4 December reference run (pair 76-77) ran without `--do_forcereset_weightflag`, so the Cen A flags were kept.
  The quiet-Sun recipe runs with it, so they are cleared at the start.

## Open questions

1. Does keeping the Cen A flags change the 3 Dec maps?
   Test: one pair (93-94) without `--do_forcereset_weightflag`, everything else identical.
   That also keeps the Sun's flags (broken tiles); on 4 December that made the PSF 9 % wider
   (walkthrough B2.5). A reset of the Sun only would keep that part as it is.
2. Should the default memory per worker be 7.7 GB (recipe `--mem_frac 0.20`),
   so that no day starts with a wasted run?
3. Why do some days pass C03 although their calibrator flags are cleared too?

## Rerun

On 23 Dec the 6 failed pairs were reset in the controller with 7.7 GB per worker.
The visibilities had been cleaned up, so they are unpacked again from the NAS copies
(no ASVO request). The calibrator is handled exactly as in the first run, so all 12
pairs are made the same way. The test of open question 1 is a separate run.

## Where it is in the code

| What | Where |
|---|---|
| Flag reset at the start | P-AIRCARS `master_flow.py:954`, `utils/casatasks.py:39` (`reset_weights_and_flags`); switched on by `--do_forcereset_weightflag` in `configs/quiet/recipe.yaml` |
| Edge flags skipped for the calibrator | P-AIRCARS `pipeline/flows.py:337-348` |
| Calibrator copy for P-AIRCARS | `scripts/calculon/qs/steps.py` (`pc_run`) |
| Memory per worker | `configs/quiet/recipe.yaml` (`--mem_frac`), fix F2 in `scripts/calculon/qs/fixes.py` |
| Check C03 | `solarburst/qa/tests/calibrator.py` (`calibrator_interference`) |
| Figures | `scripts/dec3_rerun_figs.py`, data in `figures/quiet2015/dec3_rerun/data/` |
