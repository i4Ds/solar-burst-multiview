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

## Open

- Is there a noise storm in other data at 03:46–03:50 UT (Learmonth spectrograph,
  other MWA observations of that morning)?
- Why is the cross-hand phase from 3C444 wrong? Next: look at the 3C444 cross-hand
  phase solutions per fine channel against those of Cen A on 8 December, and the
  polarisation of 3C444 itself (the model assumes it unpolarised).
- 88 MHz (pair 69–70): why is it empty?
- The flat top and bottom edges of the disk (also on 12 July 2014).
- Test I04 needs a way to tell real circular polarisation from leakage (for example:
  V on a compact source with one sign at all frequencies), before it can judge days
  with active regions.
