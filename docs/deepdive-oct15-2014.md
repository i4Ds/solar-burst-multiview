# Deep dive: 15 October 2014 (1097380880)

Follows [deep-dive-template.md](deep-dive-template.md). Started 23 December 2026.
Working files on calculon: `/scratch/andre_csillaghy/qs/deepdive/1097380880/`.

## 1. The oddity

The pipeline's P-AIRCARS run of 15 October 2014 (calibrator Her A 1097391680, 3 h later;
both 0.5 s / 40 kHz from ASVO, AOFlagger off) failed the tests on all 12 channel pairs:

- peak brightness 15–145 million K (test I01; quiet Sun is about 1 million K);
- total flux 2–13 times a quiet-Sun disk (I02);
- the centre of the emission 0.6–1.4 solar radii from disk centre (I07, limit 0.35);
- Stokes V up to 90 % of Stokes I below 110 MHz (I04);
- 120.31 MHz empty; in the two pairs looked at (62-63, 125-126) one channel did not
  finish self-calibration (S01).

The tracked number: peak brightness, 15–145 million K instead of about 1 million K.

## 2. Check 1: the data and the calibrator

| | Sun 1097380880 | Her A 1097391680 |
|---|---|---|
| time | 04:01–04:05 UT | 07:01 UT |
| resolution | 0.5 s / 40 kHz | 0.5 s / 40 kHz |
| attenuation | 14 dB | 1 dB (same pair as 26 Mar 2015, scaled correctly there) |

The calibrator tests pass on every pair: Her A imaged with its own solutions has
peak/noise 354–515 and is at its catalogue position (C07); flags, interference,
bandpass and cross-hand phase are within limits (C02–C06; C06 is a warning at 79 MHz).
The data tests pass (D01–D04). Nothing found on the calibrator side.

## 3. Check 2: what the maps show

Script: `scripts/calculon/deepdive/srcpol.py` (Stokes at the brightest point of every
10 s map) and `iquv_mean.py` (scan mean); figures: the pipeline's own (`scripts/quiet_paircars_aia.py 1097380880 --quv`), Stokes I with AIA 193 Å, then Q, U and V.

![](../figures/quiet2014/oct15_deepdive/oct15_2014_qs_paircars_aia.svg)

![](../figures/quiet2014/oct15_deepdive/oct15_2014_qs_paircars_quv.svg)

The maps are not a quiet-Sun disk. Two compact sources outshine the disk by a factor
of 15–100, so the disk (about 1 million K) is below the lowest contour.

| | 79–109 MHz | 144–241 MHz |
|---|---|---|
| position of the brightest point | x −390″ to −640″, y +85″ to +155″ (on the disk) | x −980″ to −1160″, y −540″ to −700″ (1.3 R☉, above the south-east limb) |
| V/I at the brightest point | −0.20 to −0.76, one sign | exactly 0.00 (Q and U too) |
| brightness, highest over lowest frame | 3 to 13 | 1.8 to 5.7 |

At 119–133 MHz there are two sources at other places, and the brightest point moves
from channel to channel (x +440″ to −360″, y +350″ to −550″).

- Both sources change their brightness by a factor 2–13 within the 4.7 min scan. A
  sky source in a side lobe would not; this points to the Sun.
- The low-frequency source has strong circular polarisation of one sign, as a noise
  storm has.
- At 145.91 MHz the weaker source on the disk (x ≈ −650″, y ≈ +100″) still has negative V,
  like the low-frequency source. Only the bright source above the limb has none.
- **Exactly zero** Q, U and V at the brightest point above 144 MHz is not physical:
  noise alone gives ±0.01. P-AIRCARS's polarisation self-calibration probably makes
  the brightest source unpolarised. Not confirmed.

## 4. Check 3: was the Sun active?

NOAA event list for 15 October 2014 (SWPC, from NGDC):

- Learmonth: radio continuum (CTM) 00:00–08:48 UT, 74–180 MHz;
- Learmonth: series of bursts (VI) 00:00–07:57 UT, 29–180 MHz;
- 14 October: M1.1 and M2.2 flares without a position on the disk.

The scan (04:01–04:05 UT) lies inside both radio events. NOAA regions (SRS), rotated to
04:03 UT:

| region | where | in the map |
|---|---|---|
| 12187 | S09E44, on the disk: x −635″, y −223″ | 330″ south of the low-frequency source |
| 12192 (the large region of late October 2014) | about 20° behind the east limb at S13; 0.3 R☉ above it: x −1173″, y −246″ | 400″ north of the high-frequency source |

So the Sun was active during the scan, and both sources are near an active region.
That the two sources are these regions is **not confirmed**: their offsets (330″, 400″)
are in opposite directions, so they are not one position error of the whole map.

The pipeline's GOES and dynamic-spectrum figure shows the same: the scan is in the
long decay of an M2 flare from before midnight (GOES C8 at the scan), and there are
bursts in every band throughout, up to 2.5 × the median at 70–100 MHz.

![](../figures/quiet2014/oct15_deepdive/oct15_goes_dynspec.svg)

**Finding so far:** on 15 October 2014 the pipeline imaged an active Sun. The tests
I01, I02 and I07 assume a quiet Sun, so they fail as they should. The day is not
quiet and should not be in the quiet-Sun catalogue as it is.

## 5. The other test days

NOAA radio events near the scans:

| day | scan (UT) | reported radio events near the scan |
|---|---|---|
| 12 Jul 2014 | 04:20–04:24 | none |
| 27 Aug 2014 | 04:17–04:22 | bursts 04:04–04:07, continuum 03:15–03:29 (both before the scan) |
| 17 Sep 2014 | 03:20–03:25 | none |
| 15 Oct 2014 | 04:01–04:05 | continuum and bursts over the whole scan |
| 26 Mar 2015 | 03:46–03:51 | none |
| 1 Dec 2015 | 03:49–03:54 | none |
| 8 Dec 2015 | 03:37–03:42 | none |

Activity explains 15 October, not the failures of 12 July and 17 September.

## Open

- The exactly unpolarised bright source above 144 MHz (polarisation self-calibration?).
- 120.31 MHz empty; one channel did not finish self-calibration in 62-63 and 125-126 (S01).
- Source positions 330–400″ from the regions.
- 12 July and 17 September 2014: see [deepdive-jul12-sep17-2014.md](deepdive-jul12-sep17-2014.md) (17 September is a noise storm NOAA does not list).
- The catalogue: check the NOAA radio events for every day before it counts as quiet.
