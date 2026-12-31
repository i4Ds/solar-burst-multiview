# P-AIRCARS pull requests

The fork is [i4Ds/P-AIRCARS](https://github.com/i4Ds/P-AIRCARS) (moved from
ACsillaghy/P-AIRCARS on 24 Dec 2026). Its `master` follows upstream
(devojyoti96/P-AIRCARS). A pull request to upstream is opened only after André
has read it. The numbers in the first column are ours; GitHub's own numbers are
in the status column.

Upstream master is `908fa5a` (31 Dec 2026, with our PR 11 and PR 12 merged). Last checked on 31 Dec 2026.
Order for the ones not sent: 8, 9.

| # | Branch on i4Ds | Status |
|---|---|---|
| 1 | `calibration-fixes` | GitHub PR 8, open since 17 Dec 2026, no reply. Merges cleanly into `0073f19` |
| 2 | `cli-docs` | GitHub PR 13, opened by André on 31 Dec 2026 |
| 3 | `keep-calibrator-flags` | GitHub PR 9, merged (`e95a2c0`, 19 Dec 2026) |
| 4 | `timeranges-once` | GitHub PR 14, opened by André on 31 Dec 2026 |
| 5 | `badants-both-antennas` | GitHub PR 12, merged 31 Dec 2026 |
| 6 | `fix-indentation` | GitHub PR 11, merged 31 Dec 2026 |
| 7 | `match-tile-names` | GitHub PR 15, opened by André on 31 Dec 2026 |
| 8 | `report-skipped-polselfcal` | Not sent. Skipped polarisation self-calibration reported in the log; tested on 31 Dec 2026, ready |
| 9 | none (calculon only) | Not sent. Frames of exactly the requested length (`9af4148`, switch `PAIRCARS_EXACT_FRAMES`) |

Not needed any more: the CPU-time plugin on Slurm workers (calculon patch
`8323c74`) is registered by upstream since `cb89ca6`.

Branches 1, 2, 4, 7 and 8 each merge into `908fa5a` without conflict, and 8 with each of the others. The combination
has not been run on data.

Calculon runs upstream `ddd88cb` (6 Nov 2026) plus 11 patches of ours, not the
25 Dec version. Two of those patches have no section below:

* `48a8586`: `calc_uvtaper` stopped with an IndexError at low frequencies.
  Upstream no longer calls that function, so it probably needs no pull request.
* `9af4148`: frames of exactly the requested length (`PAIRCARS_EXACT_FRAMES=1`,
  off by default). Without it some 2024–2026 scans get 12–14 s frames instead
  of 10 s. Same change as `38ae5f83f` (tested on 18 Dec 2024, 88 MHz: 16 frames of
  9.9–10.1 s instead of 13 of 11.9–14.0 s), put on top of `c4a781cbc`. In production
  since 31 Dec 2026 about 11:08 (André: "OK the 10 s change, start the reruns"). The
  quiet-Sun recipe sets the switch; the bursts pipeline does not. Cause and test:
  [deepdive-storm-days.md](deepdive-storm-days.md), part 4.

**Production P-AIRCARS on calculon** (`~/paircars/P-AIRCARS-upstream`, branch
`calculon-upstream`) is `9af414803` since 31 Dec 2026: `9af414803` (exact frames, 9 below
in the table) on `c4a781cbc` (patch 8) on `9c7890c5c` (patch 7).

Copy one title and one body into GitHub when you open that pull request.

A leftover file from our 3.0.6 install, `~/.paircarspipe/prefect_slurm`,
sent one job to an old machine. Deleting that file fixed that. It is not
part of these pull requests.

Found on calculon (FHNW): Slurm cluster `calc-cpu`, partition `cpu-daily`,
login node Ubuntu 24.04, compute nodes Rocky 9. Data: MWA solar observation
1348547272 (G0002, 2022-09-30), calibrator 3C444 (1348574416), one coarse
channel.

## 1. Calibration

Branch `calibration-fixes`, based on `cb89ca6`. Commits `fafc1a9`, `6c54c82`. Open as PR 8.

**Title:** Keep self-cal and calibrator tables when polarisation is off

**Body:**

With `--no_polcal` there are two separate bugs.

Failure 1, at the end of self-calibration. Self-calibration has finished
and the solutions exist. The function then returns a polarisation result
that was never created, because polarisation was turned off. That crash
makes the pipeline report self-calibration as failed, and it does not
apply the solutions it just made.

Failure 2, on a second run, when the calibrator was already solved. The
program looks for a bandpass table and a cross-phase table for every
channel. The cross-phase table is produced only when polarisation
calibration is on, so with polarisation off the program decides the
calibrator work is unfinished. It reports that calibration failed and
continues without using the bandpass tables that are already on disk.

## 2. Commands and the manual

Branch `cli-docs`, based on `0073f19`. Commits `b46f3a0`, `79507d1`, `c44d913`, `d39fb6a`. Open as GitHub
[PR 13](https://github.com/devojyoti96/P-AIRCARS/pull/13).

**Title:** Make the commands and the manual match

**Body:**

The manual and the installed commands disagree in five places. This makes them match.

- `init-paircars-setup --datadir`, as in the manual, works again. The program only accepted `--configdir`, which still works.
- `init-paircars-prefect`, as in the manual, is now installed. `setup-paircars-prefect` stays.
- The Slurm example gave the metafits file without `--target_metafits`. It is corrected, with a note that each worker asks for 80 % of a node unless `--cpu_frac` and `--mem_frac` are lowered.
- The calibration example used `--solint` and `--uvrange`. The options are `--int_solint` and `--cal_uvrange`.
- `init-paircars-data` is now called `init-paircars-setup`.

Not changed: `run-mwa-movetosun` is in the manual and in `pyproject.toml`, but `pipeline/move_solarcenter.py` is not in the repository.

## 3. Calibrator flags

Branch `keep-calibrator-flags`, based on `cb89ca6`. Commit `1d8a407`. Merged as PR 9.

**Title:** Keep flags already set on the calibrator

**Body:**

After the first bandpass solution, the pipeline flags outliers in what is
left of the calibrator. That step starts by clearing every flag already in
the calibrator measurement set. Bad tiles, bad channels, and any flags set
before the run are removed. Only the new outliers are flagged.

Since 29 July 2026, a flagging step clears every flag already in the
measurement set unless it is told to keep them. The calibrator is flagged
before the bandpass, and the target is flagged after calibration, with
those flags kept. The residual after the first bandpass is flagged without
that instruction, so the existing flags are removed. This change tells that
step to keep them (`restore_flag` set to false in `run_postcal_flag`,
`pipeline/basic_cal.py`).

How we found it: MWA, 4 Dec 2015, Sun 1133236216 with Cen A 1133236576,
coarse channels 76–77. Four fine channels of Cen A carry FM interference
(98.00, 98.16, 98.80, 98.96 MHz). We flagged them before the run. After the
first bandpass they were unflagged. The bandpass at 98.80 and 98.96 MHz was
then solved from that interference. The Sun came out too faint in those
channels, and the polarisation self-calibration made them far too bright.
The final image at 98.56 MHz was 27 % brighter than at 97.28 MHz, where the
quiet Sun should be equally bright.

With this change and nothing else changed, the hand-set flags remain. The
calibrator bandpass has no solution at 98.80 and 98.96 MHz. Before, 127 and
13 tiles had a solution there, solved from the interference. The ratio of
the two final images is then 0.99 (27.78 / 28.07 kJy, flux within 2 solar
radii). It was 1.27.

## 4. Time ranges built once

Branch `timeranges-once`, based on `0073f19`. Commit `e604f52`. Open as GitHub
[PR 14](https://github.com/devojyoti96/P-AIRCARS/pull/14).

**Title:** Build the snapshot time list once, not once per time step

**Body:**

`get_timeranges` (`utils/ms_metadata.py`) builds the list of snapshot times inside a second loop, `for j in range(len(all_times))`. `j` is never used, so the same list is added once for every time step of the scan.

On an MWA Sun scan of 582 time steps (1133236216, 4 Dec 2015), with a 10 s snapshot every 60 s, the function returns 2910 time ranges instead of 5. This change removes the extra loop.

The selected data do not change. We compared the old and the new list for six settings: CASA selects the same rows every time. The benefit is a short list in the log and in the CASA selection, and about one second less per call on a Linux machine.

(Test: calculon, `/scratch/andre_csillaghy/paircars/pr_tests/timelist_20261231`, on one
baseline of the scan with all 582 time steps. 1.2 s before, 0.05 s after. The earlier
figure of 40 minutes was for the Mac container under emulation; it was not measured again.)

## 5. Broken tiles flagged on every baseline

Branch `badants-both-antennas`, based on `0073f19`. Commit `2ff04dd`. Open as GitHub
[PR 12](https://github.com/devojyoti96/P-AIRCARS/pull/12).

**Title:** flag_badants: flag a bad antenna as ANTENNA1 and as ANTENNA2

**Body:**

`flag_badants` (`utils/flagging.py`) flags the rows where the bad antenna
is `ANTENNA1`. A measurement set stores each baseline once, with the lower
index first, so an antenna is `ANTENNA2` on its baselines with every
lower-numbered antenna. Those rows stay unflagged. An antenna with index
i of n keeps about i/n of its baselines.

On the MWA calibrator observation 1133236576 (Cen A, 4 Dec 2015) the
metafits marks 11 tiles as bad. After `flag_badants` they were 10–85 %
flagged. With the change they are 100 % flagged. No other row changed and
no existing flag was removed.

The change reads `ANTENNA2` as well and flags rows where either antenna is
bad.

## 6. Indentation in do_imaging.py

Branch `fix-indentation`, based on `0073f19`. Commit `fe1c7a9`. Open as GitHub
[PR 11](https://github.com/devojyoti96/P-AIRCARS/pull/11).

**Title:** Fix tab indentation in do_imaging.py

**Body:**

Line 303 of `pipeline/do_imaging.py` is indented with a tab, the lines around
it with spaces. Python stops with an IndentationError, so imaging cannot be
imported. This PR just replaces the tab with spaces.

(`cb89ca6` had also broken `utils/imaging.py`; upstream repaired that file in
`0073f19`.)

## 7. Calibrator tables matched by tile name

Branch `match-tile-names`, based on `908fa5a`. Commit `aec6bbe`. Open as GitHub
[PR 15](https://github.com/devojyoti96/P-AIRCARS/pull/15).

**Title:** Match calibrator solutions to the Sun data by tile name

**Body:**

CASA `applycal` matches antennas by number. If the calibrator and the Sun were observed with different sets of tiles, the same number can be a different tile, and that tile then gets the solution of another one. No warning is given.

This happens on Phase III days. On 7 Oct 2025 (Sun 1443844816, calibrator 1443868424) and 27 Dec 2025 (Sun 1450843216, calibrator 1450817864) the Sun scan has 184 tiles and the calibrator scan 256. 56 of the 184 tiles have a different number in the calibrator table.

With this change, `run_all_applysol` (`pipeline/do_apply_basiccal.py`) compares the tile names first. If they match, nothing changes. If not, it applies a copy of the bandpass and crosshand phase tables, renumbered by tile name. The original tables are not modified. Sun tiles that are not in the calibrator table are listed in the log, and it stops with an error if no name matches.

Test on 10 s of each day, calibrator solutions only, no self-calibration:

| | 27 Dec 2025, 98.56 MHz | 7 Oct 2025, 153.52 MHz |
|---|---|---|
| Baselines with the right gain, before | 57 % | 58 % |
| Baselines with the right gain, after | 99 % | 99 % |
| Noise outside the Sun, before | 9 Jy/beam | 88 Jy/beam |
| Noise outside the Sun, after | 3 Jy/beam | 36 Jy/beam |

More data is flagged after the change (19 and 14 tiles are newly flagged). These tiles have no valid calibrator solution of their own; before, they were given the one of another tile.

On 7 Oct 2025 we also ran the full pipeline with an earlier version of this change. Without it, the final maps show one or two bright spots and no disk. With it, the quiet disk is back at 88, 154 and 226 MHz.

A unit test is included.

![](../figures/quiet2015/p3test/tilenames_two_days.png)

Test: calculon, `/scratch/andre_csillaghy/paircars/pr_tests/tilenames_20261231`. Differences
from the calculon patch below: always on, keeps the file ending of the tables, lists Sun
tiles missing from the calibrator table, stops when no name matches. The calculon copies end in `.byname`, so
P-AIRCARS logs "No crosshand phase solutions applied" although the table is applied; only
the log line is wrong.

### The calculon patch

Calculon clone `~/paircars/P-AIRCARS-upstream`, branch `calculon-upstream`, commits
`7c6e67db4` and `9c7890c5c` (30 Dec 2026), on top of `48a858694`.

- **What:** `match_caltable_antennas()` in `pipeline/do_apply_basiccal.py` copies the
  calibrator bandpass and cross-hand phase tables and renumbers their antennas by tile name
  into the antenna order of the Sun MS, before `applycal`.
- **Off by default.** It acts only when `PAIRCARS_MATCH_ANT_NAMES=1`. With the variable unset
  the behaviour is that of `48a858694`.
- **Why:** CASA `applycal` matches antennas by number. On 7 Oct 2025 the Sun scan has 184
  tiles and the calibrator 256, numbered differently, so 56 tiles (the LB* tiles) got
  another tile's solution. See [p3test-walkthrough.md](p3test-walkthrough.md).
- **First version failed.** `7c6e67db4` crashed when the variable was set: the table name
  arrives as a NumPy string and the copy failed ("Can't mix strings and bytes").
  `9c7890c5c` turns the names into plain strings. Tested on the 153.52 MHz table:
  256 rows in, 184 out, one per Sun tile.
- **Provenance:** runs started after 30 Dec 2026 05:50 record `7c6e67db4`, after 17:45
  `9c7890c5c`, instead of `48a858694`. With the variable unset they behave the same.
- **Used by:** the test runs `p3b2_1443844816_ch*` only (variable set). Control runs
  `p3c2_*` have it unset.

## 8. Skipped polarisation self-calibration reported

Branch `report-skipped-polselfcal`, based on `908fa5a`. Commit `7c660f3`.

**Title:** Report polarisation self-calibration when no disk is detected

**Body:**

When the quiet Sun disk is not detected in any measurement set, `do_selfcal.py` runs the polarisation self-calibration but does not use the result. The log then says "Total successful polarisation self-calibration: 0" and "Total failed polarisation self-calibration: 0", and there is no `.polselfcal_*` marker. The user cannot see that the solutions were left out, or that the self-calibration failed.

This change reports it. The solutions are still not applied.

- If the self-calibration finished, the log has a warning that its solutions are not applied, and a `.polselfcal_skipped_*` marker is written.
- If it failed, it is logged, marked and counted as failed, as when a disk is detected.
- The summary has one more line with the number of skipped ones.

Test: 18 Dec 2024 (Sun 1418529616), 88 MHz, self-calibration only, with and without this change. The gain and bandpass solutions are identical. The log now says 1 skipped. In another run, where QuartiCal had stopped with an error, it says 1 failed; before, it said 0.

We also tried applying the solutions on this scan. The Sun became 4 to 6 times brighter and the image noise much higher, so leaving them out looks right to us.

A unit test is included. Five older tests in `test_do_selfcal.py` already fail on master (for example, they use `do_full_selfcal`, which no longer exists); they are not changed here.

![](../figures/quiet2015/p3test/polselfcal_skipped.png)

Test: calculon, `/scratch/andre_csillaghy/paircars/pr_tests/polskip_20261231` (`run3_old`,
`run3_new`). Self-calibration only; the full pipeline was not run with this version. The maps
in the figure are from our calculon versions of 29 and 30 Dec 2026. Differences from the
calculon patch below: a failed self-calibration is counted as failed, not as skipped; the log
does not say "converged", because the self-calibration can also end at its last round without
converging; the marker file is empty. Our QA only reads the name of the marker, which is the same.

### The calculon patch

Calculon clone `~/paircars/P-AIRCARS-upstream`, branch `calculon-upstream`, commit
`c4a781cbc` (30 Dec 2026, André's own change), on top of `9c7890c5c`. **Always on: no
switch.** Patch file:
`scripts/calculon/polfix/0001-polselfcal-skip-nodisk.patch`.

- **What:** in `pipeline/do_selfcal.py`, when the quiet disk is not detected in any
  measurement set, P-AIRCARS runs the polarisation self-calibration but does not use its
  solution. Before, it dropped the result without a trace: no marker, "0 successful,
  0 failed", the run still "Successful". Now it logs a warning per measurement set, writes
  `.polselfcal_skipped_<ms>` with the reason, and logs a count of skipped ones. The
  solution is still not applied; nothing else changes.
- **Why not apply it:** a first version that kept and applied the solution (branch
  `polselfcal-no-disk`, `e61f4a5ba`, not used) made 18 Dec 2024, 88 MHz worse: flux within
  2 R_sun ×4.1–5.7 (13–79 → 72–323 kJy), disk Q/I −0.6 → +10 %, and the stored leakage
  table was all zeros.
- **Tested:** 18 Dec 2024, obs 1418529616, coarse channel 69, as the 28 Dec run
  (job 446964): skipped marker written, no `.dcal`/`.leakage`, the 13 maps identical
  to 28 Dec bit for bit. Our QA (S01, S04) reads the marker. S05 ("Quiet disk seen by
  the self-calibration") still finds P-AIRCARS's own warning "Quiet sun disk is not
  detected in any of the measurement set", which the patch keeps; the patch adds its
  own warning and a count of skipped measurement sets after it.
- **Provenance:** runs started after 31 Dec 2026 11:08 record `c4a781cbc` instead of
  `9c7890c5c`. Maps are the same; only the log and the marker differ. Since the 10 s
  patch went on top (31 Dec 2026, about 11:08), new runs record `9af414803`.

## Left out

* The GIF step can say that primary-beam correction failed when the PNGs
  have different sizes, even though the corrected FITS files were written.
  No patch.
* Calculon's `sinfo` wrapper is a site script, not P-AIRCARS.

With these patches, a 4 s image of the type III burst at 143.4 MHz
(2022-09-30 04:28:44) had peak/rms 312, against 70 with the calibrator
solutions only.
