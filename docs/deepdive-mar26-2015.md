# Deep dive: 26 March 2015 (1111376776)

Follows [deep-dive-template.md](deep-dive-template.md). Started 21 December 2026.

## 1. The oddity

The pipeline's P-AIRCARS run of 26 March 2015 (calibrator 3C444 1111367952, 2.5 h earlier)
failed the tests on all 12 channel pairs:

- Stokes V and U at 23–93 % of Stokes I (test I04, limit 3 %);
- peak brightness 1.5–5 million K at 97–241 MHz (test I01; quiet Sun is about 1 million K);
- 88 MHz almost empty (0.02 million K);
- the two channels of several pairs disagree (I05, I06).

The maps of all 24 channels show one compact source at x ≈ −450″, y ≈ 0
(gallery, `o/1111376776.html`). The disk around it has flat top and bottom edges,
as on 12 July 2014.

Data set: the 28 frames of 10 s of every channel, full Stokes, from the pipeline
(`/scratch/andre_csillaghy/paircars/out/qs2_1111376776_ch*/`).

## 2. Check 1: is the compact source real?

Script: `scripts/calculon/deepdive/srcpol.py` (Stokes at the brightest point of every
map), figure `scripts/deepdive/mar26_source_pol.py`.

![](../figures/quiet2015/mar26_deepdive/mar26_source_pol.svg)

| | 26 March 2015 | 8 December 2015 |
|---|---|---|
| position of the brightest point, 97–241 MHz | x −300″ to −570″, y −100″ to +110″ | x −480″ to −590″, y −370″ to −520″ (no compact source) |
| V/I at the brightest point | +0.1 to +0.64, one sign | −0.03 to +0.01 |
| V/I on the rest of the disk | 0 to 0.05 | about 0 |
| variation over the 28 frames (std / mean), 108–180 MHz | 36–86 % | 0.5–4 % |

- The source stays at one place from 97 to 241 MHz, about 100″ east of NOAA region 2305
  (S07E21, x −344″, y −10″). NOAA lists small flares from 2305 that day
  (C2.8 at 00:06–00:38 UT, B9.0 at 04:37 UT), none during the scan (03:46–03:50 UT).
- Its circular polarisation is strong and has one sign at all frequencies; the rest of
  the disk has almost none.
- It varies strongly from one 10 s frame to the next.

These are the properties of a noise storm (type I emission above an active region).
NOAA lists no noise storm that day. **Not confirmed** by an independent instrument.

If it is a noise storm, the day is not a quiet Sun, and test I04 (leakage) reads the
real circular polarisation as leakage.

The pipeline's GOES and dynamic-spectrum figure: GOES just below C1, no flare during
the scan (a C3 ended 3 hours before, a small C1 follows 50 minutes after). Storm bursts
at 107–197 MHz throughout the scan, visible in single channel pairs (band medians up to
1.16 ×), so the Sun is not quiet in the radio here either.

![](../figures/quiet2015/mar26_deepdive/mar26_goes_dynspec.svg)

## 3. Check 2: the polarisation calibration

A noise storm has circular polarisation only: Faraday rotation in the corona removes
linear polarisation. U and Q at the source should then be near zero. They are not:
in several channels part of V appears as U.

| channel (MHz) | V/I | U/I | atan2(U, V) |
|---|---|---|---|
| 195.84 | −0.01 | +0.45 | 91° |
| 197.12 (pair partner) | +0.55 | +0.20 | 20° |
| 240.63 | −0.02 | −0.25 | −94° |
| 239.35 (pair partner) | +0.30 | −0.19 | −32° |
| 107.52 / 108.80 | +0.11 / +0.25 | −0.38 / −0.40 | −74° / −58° |
| 144.63 | +0.61 | +0.00 | 0° |

A rotation of V into U is what a wrong cross-hand phase does. The angle is the
cross-hand phase error, assuming the source has no linear polarisation. It changes from
channel to channel and between the two channels of a pair (195.84: 91°, 197.12: 20°).
Test C06 (cross-hand phase smooth across fine channels) fails on 6 of the 12 pairs of
this day. So the polarisation calibration from 3C444 is wrong in several channels.
**Found in the data, cause not confirmed.**

## 4. Check 3: the cross-hand phase solved on 3C444

![](../figures/quiet2015/mar26_deepdive/mar26_crossphase.svg)

![](../figures/quiet2015/mar26_deepdive/mar26_iquv_maps.svg)

Maps: at 144.63 MHz (cross-hand phase smooth) the source has V = +0.64 of I and no U.
At 195.84 MHz (phase scattered) the same source has no V and U = +0.47. At 108.80 MHz
(phase smooth) it has V +0.29 and U −0.49.

Script: `scripts/calculon/deepdive/crossphase.py` (reads
`calibrator_<cal>_ch_<n>.kcrosscal`, one value per fine channel of 160 kHz, 6 per
coarse channel). Tables in `data/quiet2015/deepdive/<obsid>_xphase.tsv`.

How P-AIRCARS solves it (`utils/crossphasecal.py`): one phase per fine channel, from
the XY and YX visibilities of the calibrator against its model's XY and YX. The
calibrator is taken as unpolarised, so the model's XY and YX come only from the MWA
beam. A smooth polynomial fit across frequency is applied only when the calibrator
data have channels of 40 kHz or less. The 26 March and 8 December calibrators are
4 s / 160 kHz, so their per-channel values are used as solved, without smoothing.

Spread of the 6 fine-channel values inside each coarse channel (circular std):

| | 26 Mar, 3C444 | 8 Dec, Cen A |
|---|---|---|
| channels with spread below 10° | 14 of 24 | 20 of 24 |
| worst channels | 195.8 MHz: −159° to +170° (60°); 177.9 MHz: +23° to −164° (54°); 239–241 MHz: 42–43°; 131.8 MHz: one value at −101° (33°) | 195.8 MHz (50° to 92°), 197.1 MHz (−19° to 37°) |

- The channels where the phase is scattered on 26 March are those where V at the
  source turned most into U: 195.84 MHz (91°) and 240.63 MHz (−94°).
- But the link does not hold everywhere: at 98.6–108.8 MHz the phase is smooth
  (spread 2–4°) and U/I at the source is still −0.28 to −0.40. Over all channels
  above 95 MHz, the correlation between phase spread and the linear share of the
  polarisation is only 0.33.
- The phase itself differs a lot between days: at 97 MHz 58° (26 Mar), 17° (8 Dec),
  −8° (12 Jul); at 216 MHz 8°, 150°, 139°. If the MWA cross-hand phase were the same
  from day to day, at least one of these would be wrong. Whether it should be the same
  is **not confirmed**.

So: scattered solutions from 3C444 explain the worst channels. The smooth low channels
with strong U are not explained yet (a wrong overall phase in those channels, or real
linear polarisation: both **not confirmed**). Possible causes of the scatter, **not
tested**: 3C444 is much fainter than Cen A, so the beam-made XY signal it gives is
weak; and no smoothing across frequency at 160 kHz.

## 5. Test: 195–197 MHz again with a replaced cross-hand phase

Job `scripts/calculon/deepdive/xp_test.sbatch`, same data and options as the pipeline,
only the cross-hand phase table replaced (`xp_tables.py`):

- `xpsmooth`: the 3C444 phase smoothed across all 24 channels with P-AIRCARS's own fit
  (−31° and −32° in this pair, black line above);
- `xpcena`: the Cen A phase of 8 December for the same sub-channels.

Both runs finished Successful (21 December 2026).

![](../figures/quiet2015/mar26_deepdive/mar26_iquv_maps_test.svg)

At the brightest point (fraction of Stokes I, mean of 28 frames):

| | 195.84 MHz V | 195.84 MHz U | 197.12 MHz V | 197.12 MHz U |
|---|---|---|---|---|
| pipeline run (3C444 phase as solved) | −0.01 | +0.47 | +0.56 | +0.21 |
| 3C444 phase smoothed | **+0.61** | +0.20 | +0.58 | +0.23 |
| Cen A phase of 8 December | +0.08 | −0.62 | +0.55 | −0.24 |

- With the smoothed phase, 195.84 MHz looks like its pair partner and like 144.63 MHz:
  V +0.61 at the source. The scattered 3C444 solution caused the V-to-U swap in this
  channel. **Confirmed by this test.**
- U of about +0.2 stays in both channels with the smoothed phase. That is what a phase
  about 20° off would leave (atan(0.2/0.6) ≈ 18°), or real linear polarisation. **Not
  confirmed.**
- The Cen A phase of 8 December does not fit 26 March (U −0.62 at 195.84 MHz). The
  cross-hand phase cannot be carried from one day to another.

Side finding: when P-AIRCARS finds existing calibrator tables and reuses them, it does
not apply the attenuator correction (26 March: Sun 14 dB, calibrator 1 dB). The test maps
are 20.8 times fainter than the pipeline's (195.84 MHz peak 171 against 3552 Jy/beam;
13 dB is a factor 19.95), and no `.att14.0` table was written. Fractions of Stokes I are not
affected. All pipeline runs have their `.att` tables. To report to the P-AIRCARS developers
(André).

What this means for the pipeline: with 160 kHz calibrator data, P-AIRCARS uses the
cross-hand phase unsmoothed. A fix to test next: smooth it across frequency as P-AIRCARS
does at 40 kHz, for every day (a fix library entry), and check with test C06.

## Open

- Is there a noise storm in other data at 03:46–03:50 UT (Learmonth spectrograph,
  other MWA observations of that morning)?
- Signal for the cross-hand solve: the ratio of the model's XY to XX for 3C444 and
  Cen A. The calibrator measurement sets are deleted after the run, so this needs
  a rerun of the calibrator step of one pair (for example 195–197 MHz).
- Test: apply the 8 December Cen A cross-hand phase to 26 March, or smooth the 3C444
  phase across frequency, and image again one pair; see whether U at the source drops.
- 88 MHz (pair 69–70): why is it empty?
- The flat top and bottom edges of the disk (also on 12 July 2014).
- Test I04 needs a way to tell real circular polarisation from leakage (for example:
  V on a compact source with one sign at all frequencies), before it can judge days
  with active regions.

## 6. In the pipeline (22 Dec 2026)

The smoothing is now a pipeline step for every day whose calibrator channels are
wider than 40 kHz (fix F23, `docs/qs-pipeline.md`). It uses the same fit as the
test, over all 144 sub-channels of 3C444; the pipeline's values agree with the
test's to 0.02°. All 12 pairs of 26 March run again with it; the first runs are
kept for comparison.

![Cross-hand phase per sub-channel and the fit used in the second run](../figures/quiet2015/mar26_deepdive/mar26_xfit_pipeline.svg)

Seven of the 12 pairs have a sub-channel more than 30° from the fit: 93-94,
103-104, 113-114, 139-140, 153-154, 169-170 and 187-188. The largest
differences are at 195.8 MHz (153-154) and 177.9 MHz (139-140), both about 158°.
