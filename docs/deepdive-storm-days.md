# Noise-storm days: which test failures are solar, which are instrumental

Started 30 December 2026. Days: 18 Dec 2024 (1418529616), 26 Mar 2015 (1111376776),
26 Nov 2024 (1416628816). Last update: 31 December 2026 (the four test fixes installed, with a
new frame-step test I13; part 4: why the 2024–2026 frames are 12–14 s, and the 10 s fix tested).

**Question (André, "Yes, check it").** On the noise-storm days, which test failures
come from the Sun and which from the instrument or the software? A test that fails
because of the storm is a fault in the test.

**Answer, in short.**
- **From the Sun:** fewer failures than it looked.
  - On 18 Dec 2024 at 192–226 MHz, the storm hides the quiet disk in the noise.
    I01, I02 and I07 then measure the storm or the noise and fail. That is a fault in
    those tests.
  - On 26 Mar 2015, bursts and a growing storm make I01, I05 and I06 fail at
    133–161 MHz, in some frames only.
- **From the instrument or the software:** most failures.
  - 18 Dec 2024: maps broken at 239–289 MHz; low dynamic range at 74–123 MHz with no
    storm; Q and U following V; |V| larger than I (part 1). The image times 0.6 s
    before the requested start are not a fault (part 2, step 4).
  - 26 Mar 2015: pairs out of scale by up to 3.5 times; Q and U following V in most
    channels; interference at 132.075 MHz.
- **Tests fixed:** the four fixes are installed (31 December 2026, André: "install the
  four test fixes"; tests 1822160). A new test, I13, fails when frames are not 10 s.
  See the end of part 3.
- **Frames of 12–14 s on 2024–2026 days:** a P-AIRCARS software effect, found in part 4.

Part 1 answers a question from the active-Sun deep dive of the first frame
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

## Part 2. 18 December 2024 (1418529616)

The tests were run again with the current code (0a758a4) on all 24 channels, in their
own folder (`qs-cmp/stormqa/out2`, calculon job 444225). The work folders had been
deleted at the clean-up, so the tests that need them (C02, D04, I09, S01) do not run.

### Step 1. The maps

![](../figures/quiet2024/storm_days/dec18_maps.svg)

`dec18_maps.svg`: the pipeline's own figure, the mean of the 13 frames per channel, with
AIA 193 Å top left.
- **74–137 MHz:** the quiet disk is there, with no compact source.
- **144–226 MHz:** two compact storm sources, one at the west limb and one near disk
  centre, up to 21 MK. The quiet disk is not visible next to them.
- **239 MHz:** no Sun; only a patch at the edge of the field.
- **269 MHz:** stripes over the whole field.
- **289 MHz:** a wedge at the edge of the field, 149 MK.

### Step 2. The test values against frequency

![](../figures/quiet2024/storm_days/dec18_tests.svg)

`dec18_tests.svg`: each point is one 10 s frame, coloured by its verdict. Blue bands:
the channels the activity step calls noise storm. Dotted lines: the channels with a
burst. Top panel: the quiet disk over the off-disk noise, where I04 found it below 3.

### Step 3. Test by test

| Test | Fails at | Sun or instrument | Evidence |
|---|---|---|---|
| I01 quiet-Sun T_B | 202–289 MHz, some frames (8–60 MK) | Sun at 202–226; instrument at 239–289 | At 202–226 the quiet disk is below the noise (0.05 to 2.9 times it). The 95th percentile on the disk is then the storm. At 239–289 the maps have no Sun (step 1). |
| I02 total flux | 192–289 MHz, down to −21 700 kJy | Instrument | A negative flux is not solar. The disk median is negative at 214, 239 and 289 MHz. Cause not confirmed: a negative bowl in the maps is one candidate. |
| I07 disk centroid | 192–289 MHz, 0.7–1.5 R☉ | Sun at 192–226; instrument at 239–289 | Same as I01: with the disk below the noise, the centroid follows the noise and the storm. |
| I03 dynamic range | 74–123 MHz (10–98); 239–289 MHz (4–27) | Instrument | No storm at 74–123 MHz (no compact source in step 1). 26 Mar 2015 reaches 86–201 at the same frequencies. |
| I04 "V to Q/U" | 74–123 MHz, 20–50 degrees | Instrument (calibration) | Q or U follows V (\|Q\| up to 1.1 V) where there is no storm. The cross-hand phase fit (F23) was applied. |
| I04 "I to V" | 171–226 MHz, disk median \|V\|/I 3 to 4800 | Instrument | \|V\| larger than I on the disk; same fault as part 1. |
| I12 \|V/I\| at the brightest point | 171–239 MHz, up to 10 000 | Instrument | Part 1: impossible for the Sun; only on 2024–2026 days. |
| I08 image time | first frame of every channel: 04:00:03.4 for a start of 04:00:04 | Software or test | The same 0.6 s on every 2024–2026 day starting at 04:00:04. In 2015 it is 0.5 s (03:46:07.5 for 03:46:08), just inside the limit. P-AIRCARS starts the frame at the data integration before the requested start. The integration grid differs in 2024. Not solar. |
| S04 leakage table | 19 of 24 runs: "no leakage table" | Software (P-AIRCARS) | No polarisation self-calibration. S05: P-AIRCARS did not see the quiet disk in 12 runs (74–88, 123, 171, 192–226, 269, 289 MHz). |
| C03, C04, C05, C07 calibrator | 269 and 289 MHz only | Instrument | Hydra A: interference at 288.7 and 289.8 MHz; its image peak 18 000″ from Hydra A at 269 MHz. |

### Step 4. Does frame 1 contain the first seconds of the scan?

Question from the "MWA imaging pipelines" session: the first frame is stamped 0.6 s before
the requested start. Does it hold data from the first seconds, while the instrument
settles? If so, that could explain the first frame being twice as bright (fix F12).

![](../figures/quiet2024/storm_days/frame1_start.svg)

`frame1_start.svg`: median amplitude over all baselines in each 0.5 s integration, for the
first 30 s of two Sun data sets. They are copies kept on calculon: 18 Dec 2024 at
88.24 MHz and 8 Dec 2015 at 107.52 MHz. No Sun data set of 26 Nov 2024 is left on
calculon.

| | 18 Dec 2024 (same times as 26 Nov 2024) | 8 Dec 2015 |
|---|---|---|
| First data (integration centre) | 03:59:58.25 | 03:36:41.25 |
| Requested start (TRANGE, from F1: data start + 4 s + 1.5 s) | 04:00:04 | 03:36:47 |
| Data P-AIRCARS cuts for imaging | 04:00:02 – 04:02:49 | 03:36:45 – 03:41:29 |
| Frames | 13 over 167 s: **12.8 s each** | 28 over 284 s: 10.1 s each |
| Frame 1 data | 04:00:02 – about 04:00:15 | 03:36:45 – 03:36:55 |
| Frame 1 time stamp | 04:00:03.4 | 03:36:46.5 |
| Instrument settled | from 04:00:01.25 (amplitudes 10 times too high at first, then steady after 3 s) | from 03:36:41.75 (first integration 2 times too high) |

- **TRANGE is right.** The scan starts at 03:59:58, not at 04:00:04. TRANGE is the data
  start plus 4 s quack plus 1.5 s margin, as F1 says.
- **P-AIRCARS cuts 2 s earlier.** It cuts the data for imaging from 2 s before TRANGE
  and to 1 s after it, on both days. So frame 1 starts at 04:00:02, exactly where the 4 s
  quack ends.
- **No settling data in frame 1.** The settling data are inside the quack on both days
  (grey band), so frame 1 does not contain them.
- **F12 stays open.** The first-frame jump on 26 Nov 2024 does not come from the first
  seconds of the scan. Its cause is not confirmed.
- **The flags of these copies** are all zero. P-AIRCARS resets the flags of every input
  data set, so they do not show the original ones.
- **New: frames are 12.8 s on 2024–2026 days.** P-AIRCARS makes 13 frames over the
  167 s, not 16. In 2015 they are 10.1 s. The pages and movies call them "10 s frames".
  Why P-AIRCARS picks 13 is not confirmed.

## Part 4. Why the 2024–2026 frames are 12–14 s, not 10 s

André (31 Dec): "do 10s images only. why do you want to do 12.5s images?" The recipe asks
P-AIRCARS for 10 s images. It made 13 frames of 12–14 s over the 167 s of 18 Dec 2024.

### Step 1. What P-AIRCARS does

- **It averages the Sun data to 2 s first.** The run log says "time averaging: 2.0s"
  (master_flow.py, at most 2 s), on 2015 and 2024 days alike.
- **It takes the shortest time step as the time resolution.** do_imaging.py line 188:
  `timeres = np.nanmin(np.diff(times))`. Lines 344–347 then put
  `int(10 / timeres)` time steps into each frame.
- **The logged imaging commands:** 18 Dec 2024 `-interval 0 82 -intervals-out 13`;
  26 Mar 2015 `-interval 0 141 -intervals-out 28`.

### Step 2. The time steps after the averaging

The 2 s averaging repeated on the kept Sun data (calculon `qs-cmp/frames10`, job 446969):

| | 18 Dec 2024, 88 MHz | 8 Dec 2015, 107 MHz |
|---|---|---|
| Integrations of 0.5 s left after the quack | 334 (352 − 2 × 9) | 568 (586 − 2 × 9) |
| Steps of 2.0 s | 82 | 141 |
| Shorter steps | 1 of 1.5 s, the last one | none |
| Time steps per frame, int(10 / shortest) | int(10 / 1.5) = 6 | int(10 / 2.0) = 5 |
| Frames | 13 of 12–14 s | 28 of 10 s |

- **The cause:** 334 integrations do not fill whole 2 s bins of 4. The last bin holds 2,
  and its centre is 1.5 s after the bin before. That single short step, at the very end
  and not even imaged, sets the frame length of the whole run.
- **Not the cause:** the new correlator's integration time (0.5 s on both days), and how
  the requested time range is split.
- **No option of ours sets this.** The averaging step and the frame count are
  computed inside P-AIRCARS.

### Step 3. The fix, tested on one pair

A P-AIRCARS change, off by default (switch `PAIRCARS_EXACT_FRAMES=1`; calculon clone,
branch exact-frames, 38ae5f83f on top of 9c7890c5c; not pushed). With the switch on, the
time steps per frame come from the typical (median) step, and the imaged interval is cut
to a whole number of frames. Test: 18 Dec 2024, 88.24 MHz, same Sun data, calibrator and
time range as the production run (tag f10c).

![](../figures/quiet2024/frames10/dec18_88MHz_frames.svg)

`dec18_88MHz_frames.svg`: top, the frame times and the steps between frames; below, every
frame, production run and patch, jet 0–1.6 MK.

- **The log:** "Exact frames: 16 of 5 time steps of 2.0 s"; wsclean `-interval 0 80
  -intervals-out 16`.
- **16 frames, steps 9.9–10.1 s**, against 13 frames of 11.9–14.0 s. Test I13 passes
  (16 frames, 9.9–10.1 s); I08 passes.
- **The maps agree:** the same Sun and the same brightening from 04:00:43 to 04:01:13 UT,
  now in 10 s steps.
- **The other test results** are those of the production run at this frequency
  (I03 low dynamic range, I04 Q and U following V, S04 no leakage table; part 2).
- **How the test reached the patched code:** P-AIRCARS clears PYTHONPATH in the job
  scripts it writes, so the test used a Python environment that loads the patched copy
  first. The switches were checked in the running worker processes (/proc): both set.

### Step 4. What happens next

- The change needs André's review before it goes into the production clone.
- Then the five 2024 days (21 Nov, 26 Nov, 5 Dec, 14 Dec, 18 Dec) and the Phase III days
  27 Dec 2025 and 13 Jun 2026 are run again with 10 s frames (André: "rerun the 2024 days
  at 10 s once fixed"). Until then their pages keep the label "12.5 s frames".

## Part 3. 26 March 2015 (1111376776)

Run again with the current tests as in part 2 (12 pairs, 24 channels).

### Step 1. The maps

![](../figures/quiet2024/storm_days/mar26_maps.svg)

`mar26_maps.svg`: the pipeline's figure, mean of the 28 frames.
- **The quiet disk** is visible in every channel.
- **A compact source** sits east of disk centre from 98 MHz up.
- **108.80 MHz** is 4.6 MK, against 2.0 MK at 107.52 MHz, 1.28 MHz below.
- **98.56 MHz** is 1.6 MK, against 0.8 MK at 97.28 MHz.

### Step 2. The test values against frequency

![](../figures/quiet2024/storm_days/mar26_tests.svg)

`mar26_tests.svg`: same layout as for 18 December.

### Step 3. Test by test

| Test | Fails at | Sun or instrument | Evidence |
|---|---|---|---|
| I05 pair flux ratio | 7 of 12 pairs in every frame; 84-85 at 3.5, 76-77 at 2.2, 187-188 at 1.7 | Instrument (calibration) | Constant over all 28 frames, and the same without clipping. The Sun cannot change by 3.5 times over 1.28 MHz. |
| I05 at 160–161 MHz | 0.80, then down to 0.30 from 03:48:17 | Instrument and Sun | 0.80 from the start (instrument). The fall to 0.30 follows the storm and the bursts at 161.28 MHz (bursts at 03:48:57, 03:49:57, 03:50:07, 03:50:17). A storm changing over 1.28 MHz is solar. |
| I06 pair correlation | 160–161 MHz, 9 frames (0.75–0.87) | Sun | Lowest at the burst frames 03:48:57 and 03:49:57; the bursts differ between the two channels. |
| I01 quiet-Sun T_B | 108.80 MHz in every frame (3.8 MK); 79 MHz (0.30 MK) | Instrument | Same as the pair ratio: 108.80 MHz is 2.8 times 107.52 MHz. |
| I01 at 131–161 MHz | 1–3 frames per channel (3–7 MK) | Sun, and interference at 131.84 MHz | 160.00 and 161.28 MHz fail at burst frames. 131.84 MHz fails at frames with no burst (03:46:37, 03:46:47, 03:49:47). The calibrator test C05 finds interference at 132.075 MHz there, the same line as on 12 July 2014. Interference flagging is on in production since 29 Dec 2026; this day ran before. |
| I04 "V to Q/U" | 20 of 24 channels, 20–80 degrees, storm and quiet channels alike | Instrument (calibration) | Q and U follow V (U = −0.4 to −1.2 V) also with no storm. The cross-hand phase fit (F23) was applied; the angle stays. Cause not confirmed. |
| I04 "I to V" | 97.28 and 108.80 MHz in every frame (17 %, 58 %); 131–196 MHz, 1–6 frames | Instrument at 97 and 109 MHz; Sun in the storm channels | At 97.28 and 108.80 MHz there is no storm, and the same channels fail I05. In the storm channels, the frames with a large polarised storm raise the disk median. |
| C05, C07 calibrator | 76-77 and 103-104 (C05); 62-63 and 69-70 (C07: dynamic range 36–44) | Instrument | Interference at 98.315 and 132.075 MHz in the calibrator data. Low calibrator dynamic range at 79–89 MHz. |

### Test fixes (installed 31 December 2026, tests 1822160)

André (31 Dec): "install the four test fixes". Checked first on the existing products of
four days, with the old and the new tests side by side (calculon `qs-cmp/fix31`).

![](../figures/quiet2024/storm_days/test_fixes_31dec.svg)

`test_fixes_31dec.svg`: share of frames that pass (green), warn (orange), are not
measurable (grey) or fail (red), before and after. 8 Dec 2015 is the quiet reference.

| Fix | What changed | Effect |
|---|---|---|
| 1. I01, I02, I07 | "Not measurable" when the disk is lost behind a bright source: disk median of I below 3 times the off-disk noise, brightest point at least 10 times the noise. A map with neither disk nor source still fails ("no Sun in the map"). | 18 Dec 2024: the storm frames at 192–226 MHz are not measurable; the broken maps at 239–289 MHz (brightest point 3–5 times the noise) still fail. 26 Nov 2024: the storm is 100–4000 times the noise at every frequency, so 283 of 312 frames are not measurable; 268 and 289 MHz, with no Sun, fail. |
| 2. I01 | A burst frame (peak at least 1.2 times the channel's median frame) gives a warning, not a fail. | 26 Mar 2015: fails 52 → 38. Left: 79.36 and 108.80 MHz (instrumental). |
| 3. I05, I06 | The same warning when either channel of the pair has a burst. The other frames are judged as before. | 26 Mar 2015: I05 fails 196 → 155, the constant 0.80 at 160–161 MHz still fails; I06 fails 7 → 0. |
| 4. I08 | An image passes when it starts after the data start plus the 4 s quack. The header time is the centre of the first 2 s bin, so the image starts at most 1 s earlier. Judged against the data, not the requested range. | 18 Dec and 26 Nov 2024: 24 fails → 0. 2015 days unchanged (all pass). |
| New: I13 | Every step between frames is 10 s plus or minus one integration (0.5 s). | 2015 days pass (9.9–10.1 s). 18 Dec and 26 Nov 2024 fail in every channel (12–14 s, part 4). |

- **A limit of fix 2:** at 131.84 MHz on 26 Mar 2015 the three interference frames
  (132.075 MHz, see above) are also 1.2 times brighter than the median frame, so they
  now warn as "burst frames". Interference flagging, on in production since 29 Dec 2026,
  removes that line on new days.
- **8 Dec 2015, I05:** the "before" column there is the test run of 23 Dec, before the
  clipping change of 29 Dec. The pair 187-188 (0.90) warns now in all 28 frames; that
  change is not from these fixes.
- **Finished days** keep their old test results (André, 30 Dec: "Not now").

What stays a failure (instrumental, no test change):
- the broken maps at 239–289 MHz on 18 Dec 2024;
- low dynamic range at 74–123 MHz on 18 Dec 2024;
- Q and U following V on both days, after the cross-hand phase fit;
- the pair scale errors on 26 Mar 2015 (up to 3.5 times);
- |V| larger than I (part 1).

| Item | Where |
|---|---|
| Test runs | calculon `qs-cmp/stormqa/out2/<tag>/qa.json` (job 444225, tests 0a758a4) |
| Fixed tests, before/after | calculon `qs-cmp/fix31/out/<tag>/qa.json` (tests 1822160), counts `figures/quiet2024/storm_days/test_fixes_counts.json`, figure `scripts/test_fixes_fig.py` |
| Figures | `scripts/storm_days_figs.py`; maps from the pipeline (`25_pc_aia24_maps`) |
| Activity (storm and burst channels) | `data/qs/<obsid>/activity.json` |
