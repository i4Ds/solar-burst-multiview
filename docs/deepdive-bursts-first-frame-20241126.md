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
frame. With the corrected burst step, no burst is left at either time. The first-frame
bursts stay in the list as "instrumental (first frame, F12)".

Data: the quiet run's 10 s full-Stokes maps of 26 Nov 2024 (`qs2_1416628816_ch*`,
final helioprojective maps, P-AIRCARS). The burst step (`scripts/calculon/qs/bursts.py`)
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
2. Frame mark (stands in for the frame test K7 of F12, not written yet): frames
   within 12 s of the scan's first frame are marked. A burst with its peak there
   gets origin "instrumental" and origin_test "first frame (F12)", and stays in
   the list.
3. Frames with peak/off-disk rms below 0.2 × the channel median are noted "low
   dynamic range". Their origin is unchanged.
4. |V/I| > 1 is noted "polarisation not trusted" (one burst, 289.2 MHz at
   04:01:05.5, has V/I = 12.4).

Test: `qs/test_bursts.py` scenario 5, a burst in the first frame of every channel,
is instrumental and kept.

## Step 5: the list after the changes

![](../figures/active/deepdive_first_frame/03_bursts_after.png)

`03_bursts_after.png`: 18 bursts.

- **First frame:** 14 bursts, origin instrumental (magenta).
- **Remaining:** 4 bursts in one channel each, origin unclassified:
  - 171.44 MHz at 04:00:27.4 and 04:01:55.5;
  - 144.56 MHz at 04:00:53.5;
  - 289.20 MHz at 04:01:05.5.
- None is left at 04:01:17.5 or 04:02:33.4.
- At 10 s the storm has few frames, so this is a test of the method. The burst list
  that counts is the native 0.25 s one.

## Open

- **Cause:** why the first frame is twice as bright and unpolarised is not
  confirmed. The P-AIRCARS logs of the first time chunk would show it.
- **The rule at 0.25 s:** the mark covers the first 12 s, which is 48 native frames.
  The 0.25 s maps will show how many frames are actually affected; the rule will be
  narrowed then.
