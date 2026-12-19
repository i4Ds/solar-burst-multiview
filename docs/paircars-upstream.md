# P-AIRCARS pull requests (draft)

Not sent. Five local branches in `~/Projects/P-AIRCARS`, each based on
his current master, `cb89ca6` (17 Dec 2026). Nothing has been pushed.

The Slurm branch `upstream/slurm-fixes` was removed on 17 Dec 2026. His master
of that day (`cb89ca6`) already reads the Prefect file from the data directory
and registers the CPU-time plugin on Slurm workers.

Copy one title and one body into GitHub when you open that pull request.

A leftover file from our 3.0.6 install, `~/.paircarspipe/prefect_slurm`,
sent one job to an old machine. Deleting that file fixed that. It is not
part of these pull requests.

Found on calculon (FHNW): Slurm cluster `calc-cpu`, partition `cpu-daily`,
login node Ubuntu 24.04, compute nodes Rocky 9. Data: MWA solar observation
1348547272 (G0002, 2022-09-30), calibrator 3C444 (1348574416), one coarse
channel.

## 1. Calibration

Branch `upstream/calibration-fixes`, based on `cb89ca6`. Commits `fafc1a9`, `6c54c82`.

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

Branch `upstream/cli-docs`, based on `cb89ca6`. Commits `ccc08e7`, `72d6840`, `aa956ef`.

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

## 3. Calibrator flags

Branch `upstream/keep-calibrator-flags`, based on `cb89ca6`. Commit `1d8a407`.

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

Branch `upstream/timeranges-once`, based on `cb89ca6`. Commit `177d002`.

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

## 5. Broken tiles flagged on every baseline

Branch `upstream/badants-both-antennas`, based on `cb89ca6`. Commit `63d5883`.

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

## Left out

* The GIF step can say that primary-beam correction failed when the PNGs
  have different sizes, even though the corrected FITS files were written.
  No patch.
* Calculon's `sinfo` wrapper is a site script, not P-AIRCARS.

With these patches, a 4 s image of the type III burst at 143.4 MHz
(2022-09-30 04:28:44) had peak/rms 312, against 70 with the calibrator
solutions only.
