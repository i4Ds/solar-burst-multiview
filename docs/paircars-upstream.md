# P-AIRCARS pull requests (draft)

Not sent. Five local branches in `~/Projects/P-AIRCARS`. Branches 1–3 are based on
upstream `fa4aa91` (master, 1 Oct 2026). Nothing has been pushed.

Copy one title and one body into GitHub when you open that pull request.

A leftover file from our 3.0.6 install, `~/.paircarspipe/prefect_slurm`,
sent one job to an old machine. Deleting that file fixed that. It is not
part of these pull requests.

Found on calculon (FHNW): Slurm cluster `calc-cpu`, partition `cpu-daily`,
login node Ubuntu 24.04, compute nodes Rocky 9. Data: MWA solar observation
1348547272 (G0002, 2022-09-30), calibrator 3C444 (1348574416), one coarse
channel.

## 1. Slurm

Branch `upstream/slurm-fixes`. Commits `7f0b575`, `2a137eb`.

**Title:** Fix Slurm submission and worker CPU accounting

**Body:**

On a Slurm cluster, two things fail on a clean install.

The setup step writes the Prefect settings under the data directory. The
submission step still looks for that file in the home directory
(`~/.paircarspipe`). `run-mwa-paircars --cluster` then stops because the
file is not there.

Every processing step asks each worker how much CPU time it used. That
bookkeeping is switched on for a run on one machine, and left off for a
Slurm run. The first Slurm task then crashes. In the log this shows up as
a failure while splitting the measurement sets.

## 2. Calibration

Branch `upstream/calibration-fixes`. Commits `1cfb717`, `c17da8e`.

**Title:** Keep self-cal and calibrator tables when polarisation is off

**Body:**

With `--no_polcal`, two failures throw away a calibration that has already
succeeded.

Self-calibration can finish and then crash while returning its result,
because a polarisation variable was never created. The pipeline treats
self-cal as failed and does not apply the solutions.

On a second run, existing calibrator tables are ignored unless a
polarisation table is also present. With polarisation off, that table is
never there. The pipeline reports that calibration failed and continues
without the calibrator tables.

## 3. Commands and the manual

Branch `upstream/cli-docs`. Commits `fa072ad`, `c22e50d`, `97d3d42`.

**Title:** Make the commands match the manual

**Body:**

The manual and the installed commands disagree. The manual is the one
users follow.

`init-paircars-setup` is documented as `--datadir`. The program only
accepts `--configdir` (commit `a53635e`, 13 Sep 2026). This branch accepts
`--datadir` again and keeps `--configdir` as a second name for the same
option.

The manual says to run `init-paircars-prefect status`. That command is not
installed. This branch installs it, next to `setup-paircars-prefect`.

The Slurm example passes the metafits file as a second positional argument.
The program and the other manual page use `--target_metafits`. The example
is corrected. It also notes that a worker asks for 80% of a whole node
unless `--cpu_frac` and `--mem_frac` are set lower.

## 4. Calibrator flags

Branch `upstream/keep-calibrator-flags`, based on upstream `ddd88cb` (master,
6 Nov 2026). Commit `e71c4c8`. Not sent; it waits for André's review.

**Title:** Keep existing calibrator flags in post-calibration flagging

**Body:**

After the first bandpass solution on the calibrator, `run_postcal_flag`
(`pipeline/basic_cal.py`) flags outliers in the residual. It calls
`single_ms_flag` without `restore_flag`. Since commit `75c518e2a`
(29 Jul 2026, "Flagging stuck is solved") that option defaults to `True`, so
the call first removes every flag in the calibrator measurement set. The bad
tiles from the metafits, the bad channels, and any flags set before the run
are all lost. Only the outliers that rflag finds are flagged again.

The calibrator and target flagging in `flows.py` already pass
`restore_flag=False`. This call was not changed with them. The patch passes
`restore_flag=False` here too.

How we found it: MWA, 4 Dec 2015, Sun 1133236216 with Cen A 1133236576,
coarse channels 76–77. Four fine channels of Cen A carry FM interference
(98.00, 98.16, 98.80, 98.96 MHz); we flagged them before the run. After the
first bandpass round they were unflagged again. The bandpass at 98.80 and
98.96 MHz was then solved from interference, the Sun came out too faint in
those channels, and the polarisation self-calibration made them far too
bright. The final image at 98.56 MHz was 27 % brighter than at 97.28 MHz,
where the quiet Sun should be equally bright.

With this patch, and nothing else changed, the hand-set flags survive: the
calibrator bandpass has no solution at 98.80 and 98.96 MHz (before: 127 and
13 tiles, solved from interference). The ratio of the two final images is
then 0.99 (27.78 / 28.07 kJy, flux within 2 solar radii), instead of 1.27.

## 5. Time ranges built once

Branch `upstream/timeranges-once`, based on upstream `cb89ca6` (master,
17 Dec 2026). Commit `177d002`. Not sent; it waits for André's review.

**Title:** Build the snapshot time ranges once, not once per time step

**Body:**

`get_timeranges` (`utils/ms_metadata.py`) builds the list of snapshot time
ranges inside a second loop, `for j in range(len(all_times))`. `j` is never
used, so the same list is built once for every time step of the scan.

For an MWA scan of 580 time steps with 5 snapshots (Sun 1133236216,
4 Dec 2015) the function returns 2900 ranges instead of 5. The data
selected are the same, so results do not change. The cost is about 6000
extra time conversions: seconds on a normal Linux machine, but about 40
minutes on a Mac running the x86 container under emulation.

The change removes the unused loop. On that scan the function now returns
the 5 ranges in 2.3 s in the Mac container. A test with a simulated
580-step scan and five sets of arguments gives the same distinct ranges as
before, in the same order.

## Left out

* The GIF step can say that primary-beam correction failed when the PNGs
  have different sizes, even though the corrected FITS files were written.
  No patch.
* Calculon's `sinfo` wrapper is a site script, not P-AIRCARS.

With these patches, a 4 s image of the type III burst at 143.4 MHz
(2022-09-30 04:28:44) had peak/rms 312, against 70 with the calibrator
solutions only.
