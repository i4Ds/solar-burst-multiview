# Deep dive: 1 December 2015, cross-hand phase at 196–241 MHz (1132976944)

Follows [deep-dive-template.md](deep-dive-template.md). Started 24 December 2026,
result official 28 December 2026.

## 1. The oddity

The pipeline's P-AIRCARS run of 1 December 2015 (calibrator Cen A 1132966928,
2.8 h earlier) failed test I04 at 196–241 MHz (pairs 153-154, 169-170, 187-188).
At the noise storm on the north-west limb, Stokes V leaked into U by 25–45°
(fail above 20°). At 216–241 MHz the storm's V was also negative, while it was
positive at 160–197 MHz.

## 2. Check 1: the Cen A cross-hand phase

![](../figures/quiet2015/dec1_xphase/dec1_xsun.svg)

Top panel, black: the cross-hand phase solved on Cen A, per fine channel. It is
−16° to −5° from 79 to 180 MHz and jumps to +21°, +137° and +130° at 196, 216
and 239 MHz. The blue line is the fit over the band (fix F23) that the run used.

Why the Cen A phase jumps is not confirmed. One idea, not tested: the Sun shines
into the Cen A scan through the tile sidelobes, and it is not in the sky model
(rough tile beam: 0.06–2 % of the Cen A response at these frequencies).

## 3. Check 2: what the Sun says

At these frequencies the Sun's linear polarisation is washed out, so where V is
strong U should be about zero. The angle between U and V, where Stokes I is
above half its peak, is then the phase error.

Middle panel: before (red) the angle is −34°, +28° and +34° at 196, 216 and
239 MHz. The angle is known up to 180°, so +28° also means −152°: V comes out
with the wrong sign. Bottom panel: the polarisation is above 2 % of I only from
178 MHz up, where the storm is. Below, the Sun cannot tell.

## 4. The fix

The three pairs were run again with the cross-hand phase set to −11.3° on every
fine channel: the median Cen A phase at 130–180 MHz. Everything else as in the
pipeline run.

![](../figures/quiet2015/dec1_xphase/dec1_paircars_quv.svg)

| MHz | U/I before → after | V/I before → after |
|---|---|---|
| 196 | −5.5 → −0.3 % | +8.6 → +10.1 % |
| 216 | −6.2 → −0.5 % | −10.8 → +12.5 % |
| 239 | −6.5 → −0.9 % | −11.8 → +13.2 % |

Values at the storm, scan mean, in % of the Stokes I peak. Stokes I did not
change (peaks 1387/1387, 1447/1446, 1244/1245 Jy/beam). The storm now has one
sense of circular polarisation at all frequencies, rising from +8 % at 178 MHz
to +14.6 % at 241 MHz.

![](../figures/quiet2015/dec1_xphase/dec1_i04.svg)

Test I04: before, 167 frames fail; now all frames are below 7°. The three pairs
went from poor to good; 11 of 12 pairs of the day pass (131 MHz fails on
interference in the Cen A data). These runs are the official 1 December results
(André, 28 December 2026).

## 5. Can the calibrator alone tell?

![](../figures/quiet2015/dec1_xphase/cal_xphase_alldays.svg)

The calibrator phase of every day the pipeline has fitted. A rule that rejects
pairs far from the day's median phase picks the right three pairs on 1 December.
On other days it fails: there the phase drifts smoothly by up to 180° across the
band, so a constant would be wrong. The calibrator alone cannot tell a bad value.

## 6. Into the pipeline (fix F25)

The check on the Sun is now a pipeline step for every day still in processing
(`pc_xsun`, then `pc_xs`). Where the polarisation is at least 2 % of I and the
angle is above 10°, the pair is run again with the phase corrected by the angle.
The sign is taken from the pairs the Sun confirms, or else from the pairs where
it cannot tell. Without a storm nothing changes.

Run on the 1 December maps from before the rerun (orange in the first figure),
the step picks the same three pairs and gives −13.5°, −15.1° and −14.9°. On the
official runs it now finds 2–4° there. It also picks 178–179 MHz (−10.8°, U/I
about −1.5 %), not run again yet. Days already cleaned up are not checked; they
need their visibilities extracted again.

| What | Where |
|---|---|
| Pipeline step | `scripts/calculon/qs/steps.py` (`pc_xsun`, `pc_xs`), `qs/columns/paircars.py` |
| Fix library entry | `configs/quiet/fixes.yaml` F25; recipe `paircars.xsun` |
| Figures | `scripts/deepdive/dec1_xphase/` |
| Runs before the fix | `/scratch/andre_csillaghy/paircars/out/pass2/qs2_1132976944_ch*` |
