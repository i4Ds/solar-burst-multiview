# Deep dive: 27 August 2014, 04:16–04:21 UT (MWA 1093148224)

Quiet-Sun observation, calibrated on Cen A (1093159024, observed 3.0 h after the Sun)
and then self-calibrated by P-AIRCARS (quiet-Sun pipeline, recipe v2). This report
follows [deep-dive-template.md](deep-dive-template.md).

**The oddity.** In the final maps, coarse channel 170 (217.59 MHz) is 12 % fainter
than coarse channel 169 (216.31 MHz), which is only 1.28 MHz away. The quiet-Sun test
I05 expects a ratio of 1.00–1.02. Measured: 0.86–0.89 in every 10 s map.

**Tracked quantity:** the flux ratio 217.59 / 216.31 MHz.

Status (29 Dec 2026): Part A (the pipeline's results, from the products it kept) is
complete. Part B (the step-by-step notebook on a reference run with all
intermediate files) is running on calculon; its sections are added when it finishes.

## A. The results of the pipeline

All maps use the quiet-Sun colour table (jet, 0–1.6 MK); brighter sources saturate.
Figures are made by `scripts/calculon/deepdive/aug27_results.py` from the kept
products (map cubes, QA results, metafits).

### A1. Which channel pairs were imaged

The observation has 24 coarse channels, processed as 12 pairs. Nine were imaged.

![](../figures/quiet2014/aug27_dd/results/R01_state.svg)

The three lowest pairs (79–99 MHz) stop in P-AIRCARS's imaging step with
`IndexError: index 0 is out of bounds` in `calc_uvtaper` (`paircars/utils/imaging.py:155`).
That function sorts the baselines by length into bins of 1.22 / (Sun diameter)
wavelengths and takes the first bin with fewer than 1 % of the fullest bin. Below
about 100 MHz the bins are so wide (5–6 bins over the array) that no bin is that empty,
so there is nothing to take. Rebuilding the baselines from the tile positions gives
exactly the three failing pairs:

![](../figures/quiet2014/aug27_dd/results/R11_uvtaper.svg)

This is a P-AIRCARS bug, not a data problem. The self-calibration tables of these
pairs were made; only the imaging failed.

### A2. Activity during the scan

![](../figures/quiet2014/aug27_dd/pipeline/01_goes_dynspec.svg)

GOES is at C level and falling after a C5 event at 03:50. The MWA light curves show
short bursts at 04:18:30 (below 100 MHz) and 04:19:55–04:20:05 (150–250 MHz).

### A3. Calibration on Cen A

![](../figures/quiet2014/aug27_dd/pipeline/20_pc_bcal.svg)

The Cen A bandpass is smooth across the fine channels in all pairs except
132.5 MHz, where the last fine channel jumps to about twice the others on many tiles.

![](../figures/quiet2014/aug27_dd/pipeline/21_pc_selfcheck.svg)

Cen A imaged with its own solutions is clean in all nine bands (peak/noise 668–1505).

### A4. Self-calibration on the Sun

![](../figures/quiet2014/aug27_dd/pipeline/22_pc_gcal.svg)

Below 150 MHz the self-calibration gains stay near 1. From 160 MHz up their
amplitudes scatter between 0.4 and 1.1, and at 196 and 217 MHz whole groups of
solutions sit low. Whether these low groups belong to particular times (the burst)
or particular tiles is checked in Part B.

### A5. The maps

![](../figures/quiet2014/aug27_dd/results/R02_maps24.svg)

- A quiet disk is present in every imaged channel, at 0.7–1.2 MK.
- A compact source sits just outside the west limb at about (+1150″, +80″), in every
  channel.
- From 216 MHz up a brighter patch (about 1.4 MK) shows north of the disk centre.

![](../figures/quiet2014/aug27_dd/results/R03_cuts.svg)

![](../figures/quiet2014/aug27_dd/results/R04_disk_source.svg)

- The disk's median brightness is 0.7–1.0 MK in every channel, inside the quiet-Sun
  range of the tests.
- The compact source rises from 3.5 MK at 108 MHz to 17 MK at 217 MHz.
- The disk is 1.6 optical diameters across at 108 MHz and 1.3 at 240 MHz (measured at
  half the disk level along the equator).

### A6. Changes over the scan

![](../figures/quiet2014/aug27_dd/results/R05_time_series.svg)

The compact source varies from map to map, with a spike at 04:19:55 in 160–217 MHz.
The disk is steady. A noise storm over the west-limb active region would fit this;
not confirmed.

![](../figures/quiet2014/aug27_dd/results/R06b_frames_216.svg)

![](../figures/quiet2014/aug27_dd/results/R06_frames_217.svg)

![](../figures/quiet2014/aug27_dd/results/R06c_sharpness.svg)

In both channels of the 216/217 MHz pair:

- the burst map (04:19:55) is noisy, with emission scattered over the disk;
- from 04:20:15 on, the disk has about half the fine structure it had before.

Why the maps become smoother after the burst is not known. The time agrees with the
change in the channel ratio (A7).

### A7. The channel ratio (the oddity)

![](../figures/quiet2014/aug27_dd/results/R07_channel_ratio.svg)

- **216/217 MHz:** the disk ratio is 0.92–0.95 until 04:19:45 and 0.87–0.90 after.
  The compact source gives the same values.
- **The ratio map** is below 1 over the whole disk (median 0.90), so this is a scale
  on the whole channel, not a feature on the Sun.
- **Other pairs:** 178/179 MHz is 1.05–1.17 (higher channel brighter), the others stay
  within 0.95–1.07.
- **The disk flux spectrum** (lower right) is smooth except at these two pairs.

![](../figures/quiet2014/aug27_dd/results/R10_digital_gains.svg)

**Ruled out:** the receiver's digital gains per coarse channel. They are the same for
the Sun and Cen A in every channel, so the calibration transfer is not affected by
them.

### A8. Quality tests

The tests ran again on 29 December with the fixed checks (code debbb6e: peak
brightness measured on the disk, centre found after clipping the compact source,
circular polarisation as the disk median). Tests that need the work folder deleted at
the clean-up are skipped.

![](../figures/quiet2014/aug27_dd/results/R08_qa_grid.svg)

![](../figures/quiet2014/aug27_dd/results/R09_qa_values.svg)

| Band (MHz) | Verdict | What still fails |
|---|---|---|
| 108, 120, 145, 161, 179, 240 | ok | (warnings only) |
| 132 | poor | C06 cross-hand phase not smooth; I04 circular polarisation turned into linear on the compact source (26–43 %); I03 one map |
| 196 | poor | I05 one map (the burst) |
| 217 | poor | I05 pair ratio 0.86–0.89 (28 maps); I04 circular turned into linear (21–51 %) |

At 132 MHz the failing cross-hand phase (C06), the jump in the bandpass's last fine
channel (A3) and the polarisation conversion point to the same calibration step. Not
confirmed.

## B. Step-by-step calibration (reference run)

Reference run `wt_1093148224_ch169-170` (`scripts/calculon/deepdive/aug27_wt_ref.sbatch`):
the pipeline's settings on the same data, with every intermediate file kept. The
notebook `walkthrough/paircars_walkthrough_aug27.py` (job `aug27_wt_nb.sbatch`)
repeats each step and gives the tracked ratio after each one. Pending.

## Open

- Where in the calibration the 217.59 / 216.31 MHz ratio drops below 1 (Part B).
- Why the maps of both channels become smoother after the burst at 04:19:55.
- 132 MHz: the bandpass's last fine channel, the cross-hand phase and the polarisation
  conversion.
- 178/179 MHz: ratio 1.05–1.17.
- Image the 79–99 MHz pairs with a fixed `calc_uvtaper` (needs a P-AIRCARS patch;
  André's decision).
