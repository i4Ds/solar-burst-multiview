# Noise-storm days: which test failures are solar, which are instrumental

Started 30 December 2026. Days: 18 Dec 2024 (1418529616), 26 Mar 2015 (1111376776),
26 Nov 2024 (1416628816). Last update: 30 December 2026 (tile order excluded as a cause for 2024 to January 2025).

The check of 18 December 2024 and 26 March 2015 is still in progress. This first part
answers one question from the active-Sun deep dive of the first frame
([deepdive-bursts-first-frame-20241126.md](deepdive-bursts-first-frame-20241126.md)).

## Part 1. 26 November 2024: |V/I| above 1 at 202–239 MHz

**Question.** On 26 Nov 2024 the median |V/I| over the 10 s frames is above 1 at
202–239 MHz, in the quiet pipeline's own maps. That cannot happen: circular
polarisation can never be larger than the total intensity. Did our tests catch it? Is it
the noise storm, or an instrumental or calibration fault?

**Answer.**
- **The tests caught it.** I04 failed in all 13 frames of all four channels.
- **The I04 value means nothing, though.** I04 reports the disk median of |V|/I. Here
  the quiet disk is below the image noise, so that median is noise divided by almost
  zero: values from 0.5 up to 357.
- **The real fault is elsewhere.** At the storm source itself, 80 to 230 times above
  the noise, V/I is −1.1 to −2.4 at 202–239 MHz.
- **Instrumental, not solar.** The same appears on 10 of the 11 days from 2024–2026
  at 180 MHz and up, and on none of the 8 days from 2014–2015.
- **Cause not confirmed.**

### Step 1. Every day: |V/I| at the brightest point

![](../figures/quiet2024/nov26_vi/01_peak_vi_alldays.svg)

`01_peak_vi_alldays.svg`: for every finished quiet-Sun day and channel, the median over
the 10 s frames of V/I at the brightest point of the map (from each day's
`activity.json`).

| Days | Channels with median \|V/I\| > 1 at the brightest point |
|---|---|
| 2014–2015 (8 days) | none |
| 2024–2026 (11 days) | 10 days. Mostly at 180–289 MHz; 154 MHz on 14 Dec 2024. Up to 1222 (18 Dec 2024, 289 MHz) |

- **Seven days from 2024 to January 2025** show the fault: 21 Nov, 26 Nov, 5 Dec, 14 Dec,
  18 Dec 2024, and 2 Jan and 10 Jan 2025. 7 Jan 2025 does not.
- On all of these days, the Sun and the calibrator have the same tiles in the same
  order, so tile numbering is excluded there (see the candidate causes below).
- **The other two days with the fault,** 7 Oct 2025 and 13 Jun 2026, do have the tile
  mismatch.

- At 74–150 MHz the 2024 storm points sit at 0.9–1.0. This storm is almost fully
  circularly polarised, which is normal for a noise storm.
- Above 180 MHz, |V/I| over 1 appears only in 2024–2026.
- So the fault depends on the period of the data, not on the Sun.
- The data from 2024 on come from the newer MWA correlator. The older days came from the
  legacy correlator. That is one difference, not a confirmed cause.

### Step 2. The maps

![](../figures/quiet2024/nov26_vi/02_maps_IV.svg)

`02_maps_IV.svg`: Stokes I (top) and V (bottom) of the 10 s frame at 04:01:05.5, each
divided by the peak of I.

| MHz | V/I at the brightest point | V map |
|---|---|---|
| 153.52 | +0.17 | clean, source only |
| 181.68 | −0.75 | clean, source only |
| 202.16 | −2.04 | stripes across the whole field, plus the source |
| 239.28 | −1.27 | source only, brighter in V than in I |

- At 202 MHz, V has stripes over the whole field, on and off the Sun. That is a pattern
  from a few baselines, not emission from the Sun.
- In this frame, the storm source is at the same place in every channel.

### Step 3. What I04 measured

![](../figures/quiet2024/nov26_vi/03_test_vs_frequency.svg)

`03_test_vs_frequency.svg`. Top: disk median of I divided by the off-disk noise (2.5 to
3.5 R☉), and the share of disk pixels with negative I. Bottom: the I04 disk median of
|V|/I, and |V/I| at the brightest point. Both are medians over the 13 frames.

| MHz | disk / noise | disk pixels with I < 0 | I04 disk median of \|V\|/I | \|V/I\| at the brightest point |
|---|---|---|---|---|
| 153.52 | 0.86 | 27 % | 0.15 | 0.17 |
| 181.68 | 2.58 | 2 % | 0.32 | 0.75 |
| 202.16 | 0.22 | 41 % | 11.2 | 2.00 |
| 213.68 | 0.20 | 41 % | 2.9 | 1.87 |
| 226.48 | 0.09 | 46 % | 1.9 | 1.84 |
| 239.28 | 0.09 | 46 % | 1.1 | 1.17 |

- In every channel the storm is about 400–3900 times brighter than the disk median.
- No 10 s map here has a dynamic range that large (I03: 17–75 at 202–239 MHz).
- So the quiet disk is hidden in the noise. P-AIRCARS says so in its own log: "Quiet
  sun disk is not detected in any of the measurement set. Phase alignment and
  polarisation calibration may not be reliable."
- I04 then divides noise by a value near zero. It fails, but its number says nothing
  about leakage.

### Step 4. Calibration on this day

| Step | 202–239 MHz on 26 Nov 2024 | Test |
|---|---|---|
| Calibrator 3C444, own image | dynamic range 403–441 at 202 and 214 MHz; at 226 MHz the peak is 36 000″ from 3C444 | C07 pass; fail at 226 MHz |
| Cross-hand phase from the calibrator | smooth, −28 to −69 degrees | C06 pass |
| Cross-hand phase checked on the Sun (F25) | applied. Deviations of 30–38 degrees from the fit | — |
| Polarisation self-calibration on the Sun | **not done**: "Polarisation self-calibration is not done", no leakage table | S01, S04 fail |

- A wrong cross-hand phase turns V into U and back. It cannot make |V| larger than I.
- So the cause must change the size of V against I. Two places could do that: the
  cross-hand data themselves, or a Stokes I that is too low at the source.
- Neither is confirmed.
- Polarisation self-calibration did not run, because the quiet disk was not seen.
  Without it, nothing corrects the leakage. But leakage cannot make |V| larger than I
  either.

### Candidate causes (none confirmed)

1. **A difference in the 2024 data at high frequencies.** This could be in the cross-hand
   data from the newer correlator, or in how they are converted. Supported by: only
   2024–2026 days, and the stripes in V at 202 MHz. Not tested.
2. **Beam correction of V at high frequencies for the 2024 pointings.** Not tested.
3. **Stokes I too low at the source.** For example a negative bowl around the storm, so
   that I at the peak is too small. Not tested.

**Excluded for 2024 to January 2025: calibrator solutions given to the wrong tiles.**
- **The fault:** on Phase III days, P-AIRCARS applies the calibrator solutions by antenna
  number. Where the Sun scan and the calibrator have different tile lists, some tiles get
  another tile's solution ([p3test-walkthrough.md](p3test-walkthrough.md)).
- **The check:** the Phase III session compared the tile order in the P-AIRCARS
  calibrator and self-calibration antenna tables (30 Dec 2026).
- **Same tiles:** on 21 Nov, 26 Nov, 5 Dec, 14 Dec and 18 Dec 2024, and on 2 Jan,
  7 Jan and 10 Jan 2025, the Sun and the calibrator have the same 120 tiles in the same
  order. So the tile numbering cannot cause the fault on those days.
- **Different tiles:** only on 7 Oct 2025, 27 Dec 2025 and 13 Jun 2026 (56 tiles,
  indices 128–183). There it remains possible, on top of candidates 1–3.

### Tests: what caught it, what is missing

| Test | On 26 Nov 2024, 202–239 MHz | Gap |
|---|---|---|
| I04 "I to V" | fail in every frame, values 0.48–357 | Gives a number even when the disk is below the noise. It should say "disk not detected, leakage not measurable" instead. |
| I04 "V to Q/U" | mixed pass / fail | Same problem: on a noisy disk the slope is unstable. |
| S01 / S04 | fail: polarisation self-calibration missing | Correct. P-AIRCARS's warning that the disk is not detected is not recorded. |
| none | — | **Missing test:** \|V/I\| > 1 at the brightest point. This is impossible, so it must be a fault in the calibration or the software. No test checks it. |

**Test changes, installed 30 December 2026 (André: "Install them"; commit 0a758a4).**
1. **I04:** where the disk median of I is below 3 times the off-disk noise (2.5–3.5 R☉),
   the frame says "disk not detected, leakage not measurable" (shown as · on the page),
   with no value.
2. **New test I12:** |V/I| at the brightest point, judged where that point is at least
   10 times the noise. Pass up to 1.0, warning up to 1.05, fail above with "polarisation
   broken (|V| > I)". A fail marks the band poor.
3. **New test S05:** a warning when P-AIRCARS logged "Quiet sun disk is not detected". It
   is saved per pair in metrics.json (`disk_not_detected`), and the day page gets a fact
   row "Quiet disk: not detected by P-AIRCARS at … MHz". A warning does not mark the band
   poor.

![](../figures/quiet2024/nov26_vi/04_i12_test.svg)

`04_i12_test.svg`: I12 on eight test runs before installing, run on calculon in their own
folder, not in production (`qs-cmp/newtests`).

| Run | I04 before | I04 now | I12 | S05 |
|---|---|---|---|---|
| 26 Nov 2024, 202.16 MHz | 14 fail, 3 warn, 9 pass | 13 not measurable | 12 of 13 frames fail (V/I −1.2 to −2.3) | warning |
| 26 Nov 2024, 226.48 MHz | 13 fail, 13 pass | 13 not measurable | 11 fail, 1 warn, 1 pass | warning |
| 26 Nov 2024, 74.16 MHz | 12 fail | 12 not measurable, 1 pass, 1 warn | 12 pass, 1 warn at 1.05 (storm fully circular) | warning |
| 18 Dec 2024, 202.16 MHz | 18 fail | 13 not measurable | 11 fail (up to 72) | warning |
| 18 Dec 2024, 129.20 MHz | 26 pass | 26 pass | 13 pass | pass |
| 8 Dec 2015, 107–109 and 216–218 MHz | all pass | all pass | all pass (|V/I| ≤ 0.01) | pass |

- **New days** get these tests from now on.
- **Finished days** keep their old test results until their tests are run again. That has
  not been done.

### Next

- **Rule out the newer-correlator data:** compare V/I at the brightest point on one
  2024 day, before and after calibration, in the cross-hand visibilities. Needs no
  P-AIRCARS run.
- **Walkthrough per the template** (every P-AIRCARS step, a reference run with every
  intermediate file) on one 2024 day at 202 MHz. Not started: it needs a new P-AIRCARS
  run on calculon.

| Item | Where |
|---|---|
| Measurement script (calculon job 444142) | `scripts/calculon/deepdive/nov26_vi.py`; outputs `/scratch/andre_csillaghy/qs-cmp/nov26vi/vi.json`, `peak_vi_alldays.json` |
| Figures | `scripts/nov26_vi_figs.py` |
| Test I04 | `src/solarburst/qa/tests/image.py` (`map_leakage`) |
| Test S01 | `src/solarburst/qa/tests/selfcal.py` |
