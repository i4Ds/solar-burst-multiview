# Does P-AIRCARS work on Phase III data? A step-by-step test

Test run 30 December 2026. Two Phase III noon scans, one 10 s frame each, four channels.
Step 7 (P-AIRCARS rerun with one change) added 31 December 2026.

- **21 November 2024** (1416196816): P-AIRCARS gives a normal quiet disk.
- **7 October 2025** (1443844816): P-AIRCARS puts the flux into one small spot.

The question: does the same data give a disk if we calibrate it ourselves,
using only the calibrator and no self-calibration?

**Answer, in short.** Yes. On 7 October 2025 the data calibrated with the calibrator alone
show the quiet disk and one bright source at the west limb. Two things then go wrong in P-AIRCARS:

1. **Wrong calibrator solutions for 56 tiles.** The Sun scan has 184 tiles, the
   calibrator scan 256, and the tiles are numbered differently. P-AIRCARS applies the
   calibrator solutions by antenna number, not by tile name. 56 of the 184 tiles get
   the solution of another tile (step 2 and 3).
2. **Self-calibration keeps only the bright source.** Applying P-AIRCARS's own
   self-calibration gains turns the disk into one or two spots. At 153.5 MHz
   58 % of the flux ends up within 3′ of the peak, against 13 % before (step 5 and 6).

**Problem 1 causes problem 2** (step 7). A P-AIRCARS run with one change, the calibrator
tables matched by tile name, gives the disk back at 88, 154 and 226 MHz. The same run without
the change gives the spots again.

On 21 November 2024 every tile matches, and all methods give the same disk.
268.72 MHz is bad on both days even before self-calibration, so that channel has a
problem of its own (not confirmed what it is).

---

## Step 0. The problem

![](../figures/quiet2015/p3test/s0_problem.png)

The same P-AIRCARS recipe on all days with maps. Phase I days (left) change smoothly with
frequency, even the active ones. Phase III days (middle) jump by 10–100× between
neighbouring channels. One channel on 2 January 2025 reaches 8×10¹⁰ MK. Failed runs
(right) happen only in Phase III. The peak shown is the brightest single 10 s frame.

![](../figures/quiet2015/p3test/s0_paircars_oct7.png)

The P-AIRCARS maps of 7 October 2025: no disk in any channel. A single spot jumps between
disk centre and the west limb from one channel to the next; 268–289 MHz is noise.

---

## Step 1. The array

![](../figures/quiet2015/p3test/s1_array.png)

**What we look at.** The positions of the tiles that took part (1a), the lengths of
all tile pairs, called baselines (1b), and how much of a uniform quiet disk one baseline
can see (1c).

**Why it matters.** A baseline only sees structure larger than about one wavelength
divided by its length. The quiet disk is about 40′ across. Above roughly 100 wavelengths
(200 m at 150 MHz) a baseline sees almost none of it. Short baselines carry the disk;
long ones carry compact sources.

**What we find.**

- Phase III solar scans use the extended array (tiles out to 5 km).
- My first guess was that the extended array hides the disk. The data say no: the good day
  (21 Nov 2024) has the **fewest** short baselines, 3 % below 200 m. The bad day has 10 %.
- On 7 October 2025 the Sun was observed with 184 tiles, the calibrator with 256
  (a different set). On 21 November 2024 both used the same 144 tiles.

---

## Step 2. Which calibrator solution does each tile get?

![](../figures/quiet2015/p3test/s2_antennas.png)

**What we look at.** For each tile of the Sun data (x axis), the row of the calibrator
table that belongs to the same tile, found by its name (dots). The dotted line is what
P-AIRCARS uses: the row with the same number.

**What we find.**

- 21 Nov 2024: all 144 tiles lie on the line. Every tile gets its own solution.
- 7 Oct 2025: tiles 0–127 are right. Tiles 128–183 of the Sun data are rows 200–255
  in the calibrator table, but P-AIRCARS gives them rows 128–183, which are other tiles.
  **56 of 184 tiles (30 %) are calibrated with another tile's solution.**

**Why.** CASA's `applycal` matches antennas by their number in the antenna table.
P-AIRCARS passes the calibrator table to `applycal` directly, without checking that
the two antenna tables are the same. This is in the code, and step 3 shows its effect
on the data.

---

## Step 3. The gain each tile gets

![](../figures/quiet2015/p3test/s3_gains.png)

**What we look at.** The calibrator bandpass amplitude (XX, mean over the channel) of
the right tile (x) against the one actually applied (y), at 153.5 MHz.

**What we find.** On 7 October 2025 the 56 wrong tiles get an amplitude of about 0.15,
while their own solutions are 0.2–0.7. So these tiles are scaled by factors of up to 5.
On 21 November 2024 all points lie on the line.

**Which days are affected.** The Sun and calibrator tile counts differ on 7 Oct 2025,
27 Dec 2025 and 13 Jun 2026 (184 against 256), and on the July 2025 days (152 against 224).
The 2024 days and January–March 2025 days have the same count. Whether their tile order
matches too was checked here only for 21 Nov 2024.

---

## Step 4. The visibilities

![](../figures/quiet2015/p3test/s4_vis.png)

**What we look at.** The measured signal of each baseline (Stokes I amplitude, 10 s mean)
against its length in wavelengths, for three calibrations: the calibrator tables as
P-AIRCARS applies them (orange), the same tables matched by tile name (green), and with
P-AIRCARS's self-calibration tables on top (purple). The black line is a uniform 1 MK disk
40′ across.

**What we find.**

- 21 Nov 2024 (top): all three agree and follow the disk curve. The short baselines give
  70–80 % of a 1 MK disk.
- 7 Oct 2025 (bottom), matched by name (green): short baselines follow the disk curve too.
  Beyond 100 wavelengths there is a flat level of a few thousand Jy. That is what one
  compact source looks like: the bright limb source of step 5.
- As P-AIRCARS applies them (orange): extra scattered signal at 300–1000 wavelengths,
  from the 56 tiles with the wrong gains.
- With self-calibration (purple): at 153.5 MHz the long baselines are raised by about
  10×, to the level of the short ones. All the flux now looks compact.
- 268.72 MHz is scattered on both days, whatever the calibration.

---

## Step 5. The images

Each row is one channel. The columns, left to right:

1. raw data, no calibration (dirty image, uncalibrated units);
2. calibrator tables as P-AIRCARS applies them, cleaned with WSClean;
3. calibrator tables matched by tile name;
4. the same, short baselines only (below 300 wavelengths): what the disk looks like
   at low resolution;
5. calibrator tables as P-AIRCARS applies them, plus P-AIRCARS's self-calibration tables;
6. the P-AIRCARS final map of the same frame.

All panels are in the standard colour table (jet), in brightness temperature (MK),
each with its own scale. The axes are offsets from the Sun centre in right ascension and
declination (not rotated to solar north). The circles are 1 and 2 solar radii. Each panel
gives the peak, the total flux within 2 solar radii, and the share of that flux within 3′
of the peak.

### 7 October 2025

![](../figures/quiet2015/p3test/s5_images_1443844816.png)

- **Calibrator only** (columns 2–4): a disk of about 0.8 of a 1 MK disk's flux, and a bright
  source at the west limb, at the same place in all four channels. At 226 MHz the disk is
  clear. Matching by name (column 3) gives a cleaner disk than P-AIRCARS's numbering
  (column 2), most of all at 268.72 MHz (peak 30 → 5.8 MK).
- **With P-AIRCARS self-calibration** (column 5): the disk is gone. At 88 MHz the source
  moves from the west limb to near disk centre. At 153.5 MHz 58 % of the flux is within
  3′ of the peak; at 226 MHz 70 %.
- **P-AIRCARS final map** (column 6) looks like column 5. So the self-calibration gains,
  not the final imaging, make the spot.

### 21 November 2024

![](../figures/quiet2015/p3test/s5_images_1416196816.png)

All five calibrated columns show the same disk at 88–226 MHz, 0.7–0.8 MK, with 2–3 % of
the flux within 3′ of the peak. P-AIRCARS works here. At 268.72 MHz every column is noise
with stripes, including the calibrator-only ones: the channel itself is bad on this day.

---

## Step 6. The two tracked numbers

![](../figures/quiet2015/p3test/s6_tracked.png)

Left: total flux within 2 solar radii, divided by the flux of a 1 MK disk 40′ across.
Right: share of that flux within 3′ of the brightest pixel. A quiet disk gives a few
per cent; one compact source gives most of it.

| Day | MHz | Calibrator, by tile name: flux / 1 MK disk | in 3′ | P-AIRCARS self-cal tables: in 3′ | P-AIRCARS final: in 3′ |
|---|---|---|---|---|---|
| 21 Nov 2024 | 88.2 | 0.76 | 2 % | 2 % | 2 % |
| 21 Nov 2024 | 153.5 | 0.70 | 2 % | 2 % | 2 % |
| 21 Nov 2024 | 226.5 | 0.60 | 3 % | 3 % | 3 % |
| 7 Oct 2025 | 88.2 | 0.75 | 11 % | 23 % | 25 % |
| 7 Oct 2025 | 153.5 | 0.78 | 13 % | 58 % | 49 % |
| 7 Oct 2025 | 226.5 | 0.41 | 5 % | 70 % | 22 % |

The total flux is about right in every method. Only self-calibration on 7 October moves it
into a spot.

---

## Step 7. P-AIRCARS rerun with the calibrator matched by tile name

![](../figures/quiet2015/p3test/s7_paircars_byname.png)

Two new P-AIRCARS runs of 7 October 2025, same settings, same data. One change between them:

- **Control:** P-AIRCARS as it is.
- **Matched by tile name:** before `applycal`, the calibrator tables are renumbered by
  tile name into the order of the Sun scan. The 72 calibrator tiles not in the Sun scan
  are dropped. 256 rows become 184.

First column: the calibrator-only map of step 5. Second: the original run of 26 December.
All maps show the first 10 s frame, 04:00:03 UT, Stokes I.

| MHz | Run | Peak (MK) | Flux / 1 MK disk | in 3′ | V/I at brightest point |
|---|---|---|---|---|---|
| 88.2 | original | 13.2 | 0.65 | 25 % | −0.78 |
| 88.2 | control | 14.2 | 0.64 | 26 % | −0.79 |
| 88.2 | **matched by name** | 12.2 | 0.90 | **17 %** | −0.81 |
| 153.5 | original | 95.8 | 1.22 | 49 % | −0.97 |
| 153.5 | control | 90.7 | 1.18 | 49 % | −0.96 |
| 153.5 | **matched by name** | 24.3 | 0.80 | **21 %** | −0.98 |
| 226.5 | original | 49.3 | 0.49 | 22 % | +0.02 |
| 226.5 | control | 48.2 | 0.50 | 22 % | +0.04 |
| 226.5 | **matched by name** | 9.4 | 0.64 | **6 %** | −0.00 |

What the figure shows:

- Control repeats the original run: the same spots, the same numbers. The rerun is fair.
- Matched by name, the quiet disk comes back at all three frequencies, with the west-limb
  source in the place where the calibrator-only map has it.
- At 88 MHz the source no longer sits near disk centre. It is back at the west limb.
- The restoring beam is the same in both runs (e.g. 153.5 MHz: 137″×86″ vs 132″×98″).
  The smoother disk comes from the calibration, not from the imaging.
- The limb source is strongly circularly polarised at 88 and 154 MHz (V/I −0.8 and −0.97)
  in every run, and |V/I| stays below 1. That fits a noise-storm source, a solar feature
  (not confirmed). At 226 MHz the brightest point is unpolarised.
- The share within 3′ is still higher than in the calibrator-only map at 88 and 154 MHz
  (17 vs 11 %, 21 vs 13 %). Self-calibration still sharpens the limb source somewhat.

The first try of this run failed on 30 December: my patch crashed before applying anything
(a file-name type error). After the fix, the logs show the renumbered tables in use.

---

## What this means

- P-AIRCARS works on Phase III data when the Sun and calibrator scans use the same tiles
  (21 Nov 2024).
- It fails on 7 Oct 2025, where they do not. Found in the code and seen in the data:
  56 tiles get another tile's calibrator solution.
- Self-calibration then collapses the disk into the bright limb source. With the tiles
  matched by name it does not (step 7). The wrong tiles are the cause.
- 268.72 MHz is bad on both days before any self-calibration (cause not confirmed).

## Next step

- The days where the Sun and calibrator tiles differ need the name matching:
  7 Oct, 27 Dec 2025 and 13 Jun 2026 (order checked), and the July 2025 days
  (152 vs 224 tiles, order not checked). Rerun them with `PAIRCARS_MATCH_ANT_NAMES=1`.
- A P-AIRCARS change for upstream (match by name, or at least stop when names differ):
  draft only after André's review.

## Open questions

- Why do the July 2025 and late-2025 Sun scans use fewer tiles than their calibrators?
- What is wrong with 268.72 MHz on both days?
- Do the 2024 and early-2025 days with equal tile counts also have the same tile order?
  (Checked here only for 21 Nov 2024.)

## Where it is

| What | Where |
|---|---|
| Batch job (extract, calibrate, image) | `scripts/calculon/p3test/p3test.sbatch` |
| Calibration steps (CASA) | `scripts/calculon/p3test/p3test.py` |
| Figures | `scripts/calculon/p3test/p3test_figs.py` |
| Results on calculon | `/scratch/andre_csillaghy/qs-cmp/p3test/<obsid>_ch<ch>/` |
| P-AIRCARS apply step | `paircars/pipeline/do_apply_basiccal.py` (`applycal` with the calibrator table) |
| Step 7 runs | `scripts/calculon/p3fix/` (`p3fix.sbatch`, `p3fix.py`, `p3fix_figs.py`) |
| Name matching in P-AIRCARS | calculon clone, `match_caltable_antennas()` in `do_apply_basiccal.py`, commits `7c6e67db4`, `9c7890c5c`; see `docs/paircars-upstream.md` §7 |
| Images | WSClean, Briggs 0, Stokes I, auto-mask 5, multiscale, phase-shifted to the Sun |
