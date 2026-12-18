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
| D04 broken tiles flagged | the 10 tiles the metafits marks as broken are flagged in only 14–87 % of the calibrated Sun data | Broken tiles go into the Sun images. This supports the walkthrough's B2.5 suspicion; the code line responsible is not confirmed. |
| I09 image size | 97.28 MHz map is 290 × 290 pixels; the log asks for 294 × 294 | Known from the walkthrough; cause not confirmed. |
| I10 beam-corrected map shifted | the Sun moves by 1.0–2.2 pixels (about 1–2′) between a map and its beam-corrected version, with the same grid header | Known from the walkthrough (one pixel); now measured. Cause not confirmed. |

## Passed in both runs

D01 (no AOFlagger), D03 (time range inside the data), C01 (Cen A found as `CenA`), C03 (no unflagged interference), C04, S01, S04 (leakage after the last round ≤ 0.2 %), I03 (dynamic range 277–386), I04 (Q, U, V ≤ 2.1 % of I), I06 (the two maps correlate at 0.995), I07 (centroid 0.20–0.26 R☉ from the centre), I08 (header time inside the range), I11 (solar radius 973.2″ as the ephemeris).

C07 (calibrator self-image) was skipped: these runs have no self-check images.

## How to run it again

On calculon, from a compute node:

```bash
srun -M calc-cpu -n 1 -c 4 --mem 32G -t 01:00:00 ~/qa-test/run_ref.sh
```

The reports are in `~/qa-test/out/<TAG>/qa.md` and `qa.json`.
