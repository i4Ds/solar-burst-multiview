# 1 December 2015: another machine's P-AIRCARS maps against ours

Written 30 Dec 2026. All figures made 30 Dec 2026.

## Summary

We received 672 P-AIRCARS maps of the 1 Dec 2015 Sun observation (1132976944), made on
another machine: 24 frequencies × 28 frames of 10 s, full Stokes, primary-beam corrected.
Both runs are calibrated on Cen A (confirmed by the other machine's user, 30 Dec 2026).
We compared every frame with the same frame of our own run.

- **Stokes I agrees.** From 88 to 241 MHz the two differ by about 3 % or less. The maps look the same.
- **The lowest pair differs most:** −10 % at 79.36 MHz, +11 % at 80.64 MHz.
- **Their Q, U and V are cleaner.** Their noise is 0.6–0.9 of ours.
- **Their storm polarisation at 216–241 MHz has the wrong sign.** Their maps show the same
  phase error that our own run had before we fixed it on 25 Dec.

![Summary](../figures/quiet2015/dec1_pbcor10_cmp/summary.png)

*All 24 frequencies, 659 matched frames. Red: their maps. Blue: ours. Line: median over the
frames. Band: range over the frames. Second panel: their value divided by ours.*

## Part A. What is compared

| | Their maps | Our maps |
|---|---|---|
| Observation | 1132976944, 1 Dec 2015, 03:48:56–03:53:36 UT | same |
| Frequencies | 24, 79.36–240.63 MHz, 1.28 MHz wide | same |
| Frames | 28 of 10 s per frequency, 672 in all | 28 of 10 s (21–22 at 239–241 MHz), 659 in all |
| First frame starts | 03:48:56.0 | 03:48:54.5 |
| Imaging | wsclean 3.3, 240 × 240 pixels of 81″, Briggs 0 | same, plus a Tukey taper of 128 |
| Calibrator | Cen A (confirmed by its user; not written in the headers) | Cen A (1132966928, 01:02 UT) |
| P-AIRCARS version | not written in the file headers | upstream ddd88cb plus our patches |
| Where | two zip files from a shared Drive folder | calculon, run `qs2_1132976944_ch*` (the gallery run) |

Our maps for 196–241 MHz come from the rerun of 25 Dec, which fixed a phase error in the Cen A
calibration (see B4). That rerun is the official result. To show the error, B4 also uses our
maps from before the rerun.

**How frames are matched.** Same frequency, and the start time of our frame closest to theirs,
within 6 s. Because our frames start 1.5 s earlier, the two never cover exactly the same 10 s.

**What is measured in each frame.**
- Stokes I peak.
- Stokes I summed over the Sun, within 2200″ of the image centre.
- The rms of each Stokes map more than 2200″ from the centre, away from the Sun. This is the noise.
- Dynamic range: I peak divided by the I noise.

On 25 Dec we had compared one of these files by hand (79.36 MHz, first frame). It gave the
same picture as below: I within 10 %, their Q/U/V noise about half of ours.

## Part B. Step by step

### B1. Stokes I maps

![Stokes I](../figures/quiet2015/dec1_pbcor10_cmp/mean_I.png)

*Mean of all matched frames per frequency. Rows: theirs, ours, theirs minus ours. All in % of
our I peak at that frequency. The difference row runs from −5 % to +5 %.*

- The disk, its bright patch and, from 160 MHz up, the noise storm at the upper right are the
  same in both.
- At 79.36 MHz theirs is fainter over the whole disk; at 80.64 MHz it is brighter. The
  differences there exceed ±5 %.
- At 88–180 MHz the difference is 1–3 % and evenly spread over the disk: theirs is slightly fainter.
- At 196–218 MHz the difference has red-blue pairs at the storm and edges around the disk. The
  storm changes within seconds, and the frames do not cover the same 10 s (B5).

### B2. Brightness and dynamic range

In the summary figure (top):

| MHz | I peak, theirs / ours | I over the Sun, theirs / ours |
|---|---|---|
| 79.36 | 0.89 | 0.91 |
| 80.64 | 1.11 | 1.11 |
| 88–99 | 0.95–1.00 | 0.95–1.01 |
| 107–133 | 0.96–0.98 | 0.96–0.99 |
| 144–180 | 0.93–0.99 | 0.94–1.00 |
| 196–241 | 0.92–1.02 | 0.98–1.00 |

- Above 196 MHz the peak ratio scatters, but the summed flux agrees within 2 %.
- The dynamic range of their maps is higher at 140–180 MHz: about 800–1100 against 500–600 in
  ours. There their I noise is about half of ours (0.7–1.1 against 1.3–2.3 Jy/beam).
- At 196–241 MHz it is the other way: our I noise is lower (1.4–1.8 against 1.9–2.7 Jy/beam).

### B3. Q, U and V away from the storm

![Stokes Q](../figures/quiet2015/dec1_pbcor10_cmp/mean_Q.png)

*Stokes Q, same layout, ±5 % of our I peak.*

![Stokes U](../figures/quiet2015/dec1_pbcor10_cmp/mean_U.png)

*Stokes U, same layout.*

- Q is noise in both. Ours has more stripes, worst at 80–90 MHz and 108 MHz.
- The Q, U, V noise in the summary figure (right): theirs is 0.6–0.9 of ours below 180 MHz, and
  about the same above.
- U is close to zero on the disk in both, except at the storm (B4).

### B4. The storm polarisation

![Stokes V](../figures/quiet2015/dec1_pbcor10_cmp/mean_V.png)

*Stokes V, same layout. Our row is the official run, with the 25 Dec rerun at 196–241 MHz.*

![Storm polarisation](../figures/quiet2015/dec1_pbcor10_cmp/storm_pol.png)

*V/I and U/I at the Stokes I peak. Red: theirs. Grey: ours before the 25 Dec rerun. Blue: ours
after it. In the shaded range the I peak is the noise storm; below it, the disk centre.*

| MHz | V/I theirs | V/I ours before | V/I ours after | U/I theirs | U/I ours before | U/I ours after |
|---|---|---|---|---|---|---|
| 177.91 | +7.6 % | +6.4 % | (not rerun) | −0.4 % | −1.3 % | (not rerun) |
| 195.84 | +10.9 % | +11.3 % | +13.1 % | −6.6 % | −7.1 % | −0.4 % |
| 216.31 | −15.1 % | −12.8 % | +14.8 % | −1.5 % | −7.4 % | −0.7 % |
| 239.35 | −11.8 % | −13.6 % | +14.3 % | −9.1 % | −7.5 % | −1.1 % |

- A noise storm keeps the same sense of circular polarisation across frequency. In our fixed
  run V/I rises smoothly from +8 % at 178 MHz to +14 % at 241 MHz.
- In their maps, as in our run before the fix, V flips to negative at 216–241 MHz, and U at the
  storm is −6 to −9 % at 196 and 239 MHz. In our run this came from a wrong cross-hand (X–Y)
  phase in the Cen A calibration; the rerun with the phase set to −11.3° removed it. Details:
  [1 December 2015: cross-hand phase at 196–241 MHz](deepdive-dec1-2015-crossphase.md).
- One difference: at 216 MHz their U is −1.5 %, ours before the fix −7.4 %. Their V there is
  still negative.

### B5. Frame by frame

![Ratio against time](../figures/quiet2015/dec1_pbcor10_cmp/ratio_time.png)

*Their I peak divided by ours, in every frame. Colour: frequency.*

- Below 180 MHz the ratio stays flat over the 4.5 minutes, so the difference is a fixed scale
  per frequency, not something that changes in time.
- At 196–241 MHz it jumps between 0.7 and 1.3. The largest jumps (03:49:30–03:49:45) are at the
  storm flare at 03:49:44, seen in the movie of 25 Dec. A burst lasting a few seconds falls into
  their frame and ours by different amounts, because the frames are shifted by 1.5 s.

## What we take from this

- Their run and ours give the same Stokes I map of the quiet Sun, within about 3 % at 88–241 MHz.
- Their polarisation maps are less noisy than ours below 180 MHz.
- Their run has the same storm polarisation error at 216–241 MHz that our run had before 25 Dec.
  Both runs use the same Cen A scan, so the same fix applies: set the cross-hand phase to −11.3°
  and rerun 196–241 MHz. Until then their 196–241 MHz polarisation should not be used.

## Not confirmed

- **Why their Q, U, V noise is lower.** Possible reasons: different flagging, a different
  P-AIRCARS version, or our Tukey taper. None is tested.
- **Why 79–81 MHz differs by ±10 %.** Probably the bandpass at the band edge. Not tested.

## Open questions

- Which P-AIRCARS version and options did their run use? With the P-AIRCARS log or input file
  we could check the points above.
- Why does our rerun have only 21–22 frames at 239–241 MHz instead of 28?

## Where it is in the code

| Step | File |
|---|---|
| Frame matching, summary, ratio against time, mean maps | [scripts/dec1_compare_pbcor10.py](../scripts/dec1_compare_pbcor10.py) |
| Storm polarisation figure | [scripts/dec1_compare_pbcor10_storm.py](../scripts/dec1_compare_pbcor10_storm.py) |
| Their maps (local, not in git) | `data/quiet2015/pbcor10/theirs/` |
| Our maps (local, not in git) | `data/quiet2015/pbcor10/ours/` (gallery run), `ours_rerun/` (25 Dec rerun, 196–241 MHz) |
| Our maps on calculon | `/scratch/andre_csillaghy/paircars/out/qs2_1132976944_ch*/20151201/1132976944_target/imagedir_f_1.28_t_10.0_pol_IQUV_w_briggs_0.0_qs/pbcor_images/` |
| Numbers per frame | `figures/quiet2015/dec1_pbcor10_cmp/rows.json` |

Commands:

```bash
D=data/quiet2015/pbcor10
python scripts/dec1_compare_pbcor10.py $D/theirs figures/quiet2015/dec1_pbcor10_cmp $D/ours $D/ours_rerun
python scripts/dec1_compare_pbcor10_storm.py $D/theirs $D/ours $D/ours_rerun figures/quiet2015/dec1_pbcor10_cmp
```
