# Tests checked on 4 December 2015

The tests in [qa-tests.md](qa-tests.md) were run on two finished P-AIRCARS runs of 4 December 2015, channels 76 and 77 (97.28 and 98.56 MHz), Cen A calibrator, 10 s image at 03:52:26. Nothing was rerun; the tests only read the products. Run on 18 December 2026 on a calculon compute node.

- **As released**: `1133236216_ch76-77_keep`, P-AIRCARS before the patch that keeps the calibrator flags.
- **Fixed**: `1133236216_ch76-77_cenaflag`, P-AIRCARS with that patch (`bb30cde`).

## The 98.56 MHz problem is found, and gone with the fix

| Test | As released | Fixed |
|---|---|---|
| C02 calibrator flags kept, round 2 | ✗ lost at 98.795 and 98.955 MHz | ✓ all 3 kept |
| C05 bandpass smooth | ✗ 31 % step at 98.955 MHz | ✓ 0.6 % |
| C06 cross-hand phase smooth | ✗ 140° jump | ✓ 1.6° |
| S02 pair ratio through self-calibration | ✗ 1.06 → 1.27 | ✓ 1.02 → 0.99 |
| S03 flux change in polarisation self-cal, 98.56 MHz | ✗ +37 % (25.2 → 34.6 kJy) | ✓ +5 % |
| I05 pair flux ratio, final map | ✗ 1.267 | ✓ 0.990 |
| I01 peak T_B 97.28 / 98.56 MHz | 1.05 / 1.30 MK | 1.06 / 1.01 MK |
| I02 flux 97.28 / 98.56 MHz | 28.13 / 35.63 kJy | 28.06 / 27.78 kJy |

The fluxes are those of the walkthrough (B9): 28.14 / 35.63 and 28.07 / 27.78 kJy.

C02 finds the bug from the calibrator tables alone, before any Sun image is made.

## Failures in both runs

These do not depend on the patch.

| Test | Result | What it means |
|---|---|---|
| D02 resolution | Sun data 0.5 s / 160 kHz | These test runs used data averaged to 160 kHz; the archive recipe asks for 40 kHz. Not a bug. |
| D04 broken tiles flagged | the 10 tiles the metafits marks as broken are flagged in only 14–87 % of the calibrated Sun data | A P-AIRCARS bug, confirmed: see below. |
| I09 image size | 97.28 MHz map is 290 × 290 pixels; the log asks for 294 × 294 | Known from the walkthrough; cause not confirmed. |
| I10 beam-corrected map shifted | the Sun moves by 1.0–2.2 pixels (about 1–2′) between a map and its beam-corrected version, with the same grid header | Known from the walkthrough (one pixel); now measured. Cause not confirmed. |

## D04: why broken tiles are only partly flagged

P-AIRCARS reads the broken tiles from the metafits correctly (the log lists all 10, and 11 for the calibrator observation). It then flags them with `flag_badants` (`paircars/utils/flagging.py:156-158`), which sets the flag only in rows where the tile is the first antenna of the baseline (`ANTENNA1 == tile`). In rows where it is the second antenna, it stays unflagged.

A baseline is stored once, with the lower tile index first. A tile with index i out of 128 is the first antenna in 128 − i of its rows. So tiles early in the list are almost fully flagged, tiles late in the list hardly at all. The calibrated Sun data, 98.56 MHz:

| Tile | Index | Flagged where first antenna | Flagged where second antenna | All its data (predicted by (128 − i)/128) |
|---|---|---|---|---|
| Tile034 | 19 | 100 % | 9 % | 87 % (85 %) |
| Tile075 | 52 | 100 % | 8 % | 63 % (59 %) |
| Tile121 | 88 | 100 % | 10 % | 38 % (31 %) |
| Tile166 | 125 | 100 % | 12 % | 14 % (2 %) |

The ~10 % flagged as second antenna comes from the other flagging (interference search, quack). The same function runs on the calibrator: its bandpass has solutions for all broken tiles (none flagged); the self-calibration gains flag 40 % of them.

Before P-AIRCARS, the input data have no flags on these tiles (Sun and calibrator, as converted with Birli and AOFlagger off), so P-AIRCARS is the only place they are flagged.

What it does to the maps is not measured: that needs a rerun with the tiles fully flagged, and 4 December is not rerun. The gains of the broken tiles look ordinary (bandpass 0.75 against 0.72, self-cal 0.94 against 1.00), so the effect may be small. Not confirmed.

The fix is one line: flag rows where `ANTENNA1 == tile` or `ANTENNA2 == tile`. It is ready as a 6th patch, not installed: commit `8315e5adf` on branch `calculon-badants` (from `f49ba16`), in its own worktree `~/paircars/P-AIRCARS-badants` on calculon. The installed P-AIRCARS (`~/paircars/P-AIRCARS-upstream`) is unchanged. Upstream changes go through André.

Tested on two copies of the Cen A calibrator data (11 broken tiles): the broken tiles were 10–85 % flagged with the installed function and are 100 % flagged with the patch; no other row changed and no flag was removed.

## Passed in both runs

D01 (no AOFlagger), D03 (time range inside the data), C01 (Cen A found as `CenA`), C03 (no unflagged interference), C04, S01, S04 (leakage after the last round ≤ 0.2 %), I03 (dynamic range 277–386), I04 (Q, U, V ≤ 2.1 % of I), I06 (the two maps correlate at 0.995), I07 (centroid 0.20–0.26 R☉ from the centre), I08 (header time inside the range), I11 (solar radius 973.2″ as the ephemeris).

C07 (calibrator self-image) was skipped: these runs have no self-check images.

## How to run it again

On calculon, from a compute node:

```bash
srun -M calc-cpu -n 1 -c 4 --mem 32G -t 01:00:00 ~/qa-test/run_ref.sh
```

The reports are in `~/qa-test/out/<TAG>/qa.md` and `qa.json`.
