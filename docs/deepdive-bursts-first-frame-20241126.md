# Deep dive: bursts in the first frame of 26 Nov 2024 (30 Dec 2026)

Question (quiet-Sun session, 30 Dec 2026): the first burst list of 26 Nov 2024
(1416628816) had 21 of 67 entries in the first frame, 04:00:03.4, about 4000 MK in
every channel, V/I near 0, all marked "solar". Is that the Sun or the known
first-frame problem (fix F12, 4 Dec 2015)? And are the entries at 04:01:17.5 and
04:02:33.4 at frame boundaries?

**Answer.** The first frame is instrumental (cause not confirmed). Evidence below:
it is twice as bright as the next frame in every channel at once, and its
polarisation is lost where the storm is about 100 % circular. 04:01:17.5 is the
frame before the second 14 s gap between frames, and 04:02:33.4 is the last
frame. With the corrected burst step, no burst is left at either time. A measured
first-frame test labels 13 of the 14 first-frame bursts "instrumental (first frame,
F12)"; they stay in the list. The 14th (268.72 MHz) passes and stays "unclassified",
noted "scan start".

Data: the quiet run's full-Stokes maps of 26 Nov 2024 (folder name "t_10.0", but 13
frames over 167 s, about 12.8 s each; called "10 s maps" in the figure titles) (`qs2_1416628816_ch*`, final helioprojective maps, P-AIRCARS). The time stamps are uneven:
11.9–14 s apart, mean 12.5 s, median 12.0 s (2015: 10.0–10.1 s). The burst step does
not assume one step: each frame reaches halfway to its neighbours, and a burst's
duration and its dt_s (the peak frame's length) come from those edges.

![](../figures/active/deepdive_first_frame/10_frame_lengths.png)

`10_frame_lengths.png`: the frame lengths the burst step uses on 26 Nov 2024. The
edge frames are mirrored, so frame 1 is counted as 12.1 s; its data actually start at
04:00:02.

**What frame 1 covers** (from the quiet-Sun session, `docs/deepdive-storm-days.md`
part 2 step 4): the data start at 03:59:58.25, and the instrument settles by
04:00:01.25. P-AIRCARS drops the first 4 s and images from 04:00:02, so frame 1 is
04:00:02 to about 04:00:15. The settling seconds are therefore not in frame 1. The
2× jump in frame 1 has another cause, not confirmed. The label "instrumental (first
frame, F12)" rests on the measured test, not on that cause. The burst step (`scripts/calculon/qs/bursts.py`)
was run on them read-only, output in `/scratch/andre_csillaghy/active-test`. The
native 0.25 s run comes later (ASVO job 1158666).

## Step 1: the first burst list

![](../figures/active/deepdive_first_frame/00_bursts_before.png)

`figures/active/deepdive_first_frame/00_bursts_before.png`. Threshold: 5 × the
off-Sun noise. 67 bursts, 24 of 24 channels, all "solar"; white bars on almost every
rise. The storm varies far more than the off-Sun noise, so that threshold marks
nearly every frame.

## Step 2: the maps of the frames in question

![](../figures/active/deepdive_first_frame/01_frames.png)

`01_frames.png`: 74.2, 122.8 and 181.7 MHz; frames 1, 2, 3, the frame before the
second 14 s gap (04:01:17.5), the frame after it, and the last frame; same colour
scale per row. Numbers on each map: brightest point, off-disk rms, their ratio,
position, V/I there.

| | 74.2 MHz | 122.8 MHz | 181.7 MHz |
|---|---|---|---|
| frame 1 peak / frame 2 peak | 4061 / 2071 MK (2.0×) | 1982 / 764 MK (2.6×) | 772 / 393 MK (2.0×) |
| V/I frame 1 | −0.00 | −0.09 | −0.76 |
| V/I frames 2–13 | 0.98 to 1.01 | 0.92 to 0.96 | −0.74 to −0.76 |
| peak position frame 1 → 2 | (−197″, −180″) → (132″, 195″) | (277″, −535″) → (533″, −251″) | (724″, −343″) → (705″, −343″) |

- All channels are 2× brighter in frame 1 at the same time.
- At 74 and 123 MHz the source is fully circular in every other frame, but not in
  frame 1. A storm source does not lose its polarisation for one frame.
- At 182 MHz the polarisation stays, but the brightness still doubles.
- Instrumental, with evidence. The cause (calibration of the first time chunk,
  amplitude scale at the scan start) is not confirmed.

## Step 3: quality per frame

![](../figures/active/deepdive_first_frame/02_per_frame.png)

`02_per_frame.png`: brightest point, off-disk rms and their ratio per frame; dotted
lines are the two 14 s gaps between frames.

- Frames are 12 s apart, with two gaps of 14 s (04:00:39.5 → 04:00:53.5 and
  04:01:17.5 → 04:01:31.5). 04:01:17.5 is the frame before the second gap;
  04:02:33.4 is the last frame.
- The first five frames (about 60 s) have 3–10× the off-disk rms of the middle
  frames. Their peak/rms is 100–500, against about 2000 later, in all three
  channels. This matches F12 (4 Dec 2015: first frames with 1/6 the usual
  peak/noise). The last frame's rms rises again at 74 and 123 MHz.
- The bright frame 1 at 181.7 MHz has the same position as later frames. So
  position alone does not tell; brightness in every channel at once and lost
  polarisation do.

## Step 4: changes to the burst step

1. Threshold: 5 × the larger of the off-Sun noise and the channel's own scatter
   about its 15 s background (1.4826 × MAD), and at least 20 % above the
   background.
2. First-frame test (stands in for the frame test K7 of F12, not written yet; the
   quiet-Sun session asked for a measured test rather than a time window). Each
   frame in the first 12 s is measured. It fails when:
   - the median over all channels of its T_B divided by the median of the next
     frames is at least 1.5 (the channels jump together); and
   - in the burst's own channel, either |V/I| drops below 0.3 × the channel's median
     (only where that median is at least 0.3), or the off-disk rms is at least 3 × the
     channel's median.

   A burst in a failing frame gets origin "instrumental" and origin_test "first frame
   (F12)", and stays in the list. An early burst whose frame passes keeps its origin
   and is noted "scan start".
3. Frames with peak/off-disk rms below 0.2 × the channel median are noted "low
   dynamic range". Their origin is unchanged.
4. |V/I| > 1 is noted "polarisation not trusted" (one burst, 289.2 MHz at
   04:01:05.5, has V/I = 12.4).

Tests (`qs/test_bursts.py`):
- **5a:** a polarised burst at the scan start with normal noise stays solar, noted
  "scan start".
- **5b:** every channel jumps together and V/I collapses: instrumental, kept.

![](../figures/active/deepdive_first_frame/04_first_frame_test.png)

`04_first_frame_test.png`: the test on 26 Nov 2024, per channel.
- **Jump:** the median ratio is 2.01; 17 of 24 channels are above 1.5.
- **V/I:** it collapses at 74–145 MHz, where the storm is 65–99 % circular.
- **Noise:** the rms is 3–10× the channel median at 88–123 and 171–192 MHz.
- **Result:** 13 of the 14 channels with a first-frame burst fail. 268.72 MHz
  passes: its median |V/I| is 0.19, so V/I cannot tell, and its rms is 1.8×.
- **Caveat:** at 202–239 MHz the median |V/I| is above 1, so polarisation is not
  trusted there (not confirmed why).

## Step 5: the list after the changes

![](../figures/active/deepdive_first_frame/03_bursts_after.png)

`03_bursts_after.png`: 18 bursts.

- **First frame:** 13 bursts, origin instrumental (magenta). The burst at
  268.72 MHz passes the test and is unclassified, noted "scan start".
- **Remaining:** 4 bursts in one channel each, origin unclassified:
  - 171.44 MHz at 04:00:27.4 and 04:01:55.5;
  - 144.56 MHz at 04:00:53.5;
  - 289.20 MHz at 04:01:05.5.
- None is left at 04:01:17.5 or 04:02:33.4.
- At 12.8 s the storm has few frames, so this is a test of the method. The burst list
  that counts is the native 0.25 s one.

![](../figures/active/deepdive_first_frame/05_counts_per_frame.png)

`05_counts_per_frame.png`: channels with a burst frame at each time step, before
(80 frames) and after (18) the threshold change.
- **Before:** the old threshold marked 1 to 11 channels in nearly every frame of the
  storm.
- **After:** at most one channel per frame after the first frame.
- **Why so few is expected:** at 12.8 s, type I bursts (about a second long) are
  averaged away, so few should remain. Whether the threshold hides the storm's bursts
  can only be judged at 0.25 s. The same counts will be shown for the native run.

## Step 6: the many-channel steps at 74 s and 150 s

The quiet-Sun session asked: the first threshold marked 11 channels at 74 s
(04:01:17.5) and 10 at 150 s (04:02:33.4, the last frame), and the second kept almost
none. Are these real bursts that the scatter term absorbed, or noise?

![](../figures/active/deepdive_first_frame/06_lightcurves_74s.png)

`06_lightcurves_74s.png`: the channels marked at 74 s. Black: brightest point; dashed:
background; grey: first threshold; red: second threshold; blue: total flux of the
source (pixels at least 50 % of the peak), scaled. Orange: the frame.

![](../figures/active/deepdive_first_frame/07_lightcurves_150s.png)

`07_lightcurves_150s.png`: the same for the channels marked at 150 s.

![](../figures/active/deepdive_first_frame/08_maps_74s_150s.png)

`08_maps_74s_150s.png`: 78.0, 110.0 and 122.8 MHz, each frame between its
neighbours, same colour scale per row.

Ratios against the neighbouring frames, per channel (from all 24 channels' maps):

| | brightest point | source flux | rest of the Sun | off-disk rms |
|---|---|---|---|---|
| 74 s, 93–182 MHz | 1.03–1.18 | 0.91–1.13 | 0.94–1.12 | 0.97–1.35 |
| 150 s, 129.2 MHz | 1.22 | 1.96 | 1.01 | 1.17 |
| 150 s, 136.9 MHz | 1.23 | 1.73 | 1.10 | 1.43 |
| 150 s, 122.8 MHz | 1.28 | 2.01 | 1.10 | 3.86 |
| 150 s, 74–78 MHz | 1.25–1.44 | 1.48–2.28 | 1.33–1.65 | 1.66–3.75 |

- **74 s: no burst.**
  - The brightest point changes by 3–18 %, within its usual scatter.
  - The source's total flux, the rest of the Sun and the noise stay the same.
  - The maps look alike.
  - The first threshold marked it because the off-Sun noise (0.3–2 MK) is tiny next
    to a 1000–5000 MK source. Not instrumental either: nothing else changes.
- **150 s: solar, likely.**
  - The source's total flux doubles at 116–137 MHz, while the rest of the Sun stays
    and the brightest point rises only 20–30 %.
  - At 122.8 MHz a second component appears next to the source (map). The source
    grows rather than its brightest pixel.
  - At 129–137 MHz the noise barely rises (1.2–1.4×).
  - Caveat: this is the last frame, and at 74–78 and 116–123 MHz the noise also
    rises 1.7–3.9×. These carry the note "scan end".
- **Why the second threshold missed it:**
  - At the last frame the background window was cut short. Its median was then
    halfway up the rise.
  - The scatter came from all frames. It included the bad first frame, which
    inflated it to 94–136 MK at 116–123 MHz.
  - The brightest point alone misses a source that grows.

## Step 7: the burst step now

1. **Robust background:** background and scatter are measured without the burst
   frames themselves, in up to three passes. At the ends the window keeps its
   length and moves inward. The window has at least 5 frames (at 12.8 s a 15 s
   window held 2).
2. **Two light curves:** a burst is found in the brightest point or in the source's
   total flux. "Found in the source flux only" is noted.
3. **Polarisation:** V/I is not used at 180 MHz and above on any day from 2024 on.
   The quiet-Sun deep dive (`docs/deepdive-storm-days.md`, part 1) found median
   |V/I| above 1 there on 10 of 11 days from 2024–2026 and on none from 2014–2015.
   The cause is not confirmed. V/I is also not used in any channel whose median
   |V/I| is above 1. In these cases V/I is still reported, and the burst is noted
   "polarisation not trusted". The first-frame test then uses only the jump and the
   noise. On 26 Nov 2024, 181.7 and 191.9 MHz still fail the test on noise (3.9–9.5×),
   so the labels do not change.
4. **Undecidable first frames:** where all channels jump but the channel cannot tell
   (V/I not usable, noise normal), the burst is "unclassified", with origin_test
   "first frame (F12) not decidable".
5. **Scan end:** bursts in the last 12 s are noted "scan end".

![](../figures/active/deepdive_first_frame/05_counts_per_frame.png)

`05_counts_per_frame.png`: burst frames per time step for the three versions. Grey:
first threshold (80). Orange: second (18). Red: now (30).
- **74 s:** 11 → 0 → 0. No burst; see step 6.
- **150 s:** 10 → 0 → 6.

![](../figures/active/deepdive_first_frame/09_bursts_now.png)

`09_bursts_now.png`: 23 bursts.
- **First frame:** 9 instrumental (88–192 MHz). 4 not decidable (213–269 MHz).
- **150 s:** 6 solar at 74–137 MHz, noted "scan end".
- **Others:** 4 elsewhere, two of them in one channel only.

These are still 12.8 s maps, where type I bursts are averaged away. The 0.25 s run will
get the same figures.

## Open

- **Cause:** why the first frame is twice as bright and unpolarised is not
  confirmed. The P-AIRCARS logs of the first time chunk would show it.
- **At 0.25 s:** every frame in the first 12 s (48 native frames) gets the measured
  test. Only frames that fail are labelled, so a real burst at the scan start stays.
