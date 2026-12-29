# Deep dive: 12 July 2014 (1089174016) and 17 September 2014 (1094959208)

Follows [deep-dive-template.md](deep-dive-template.md). Started 23 December 2026, last updated 29 December 2026.
Working files on calculon: `/scratch/andre_csillaghy/qs/deepdive/<obsid>/`.

## 1. The oddity

Both days are marked `poor` on all 12 channel pairs. Two different pictures:

| | 12 July 2014 | 17 September 2014 |
|---|---|---|
| Sun scan | 04:20–04:24 UT, 2 s / 40 kHz | 03:20–03:25 UT, 0.5 s / 40 kHz |
| calibrator | Vir A 1089193288, 09:41 UT (5.4 h later) | Hyd A 1094949488, 00:37 UT (2.7 h earlier) |
| calibrator interference test (C03) | fails on every pair, 600–3,500 σ (limit 6) | fails on every pair, 16–720 σ, rising with frequency |
| image tests | most pass; peak 0.20 MK at 131.84 MHz (I01); source off centre at 161–239 MHz (I07) | peak 0.65–44 MK (I01 fails from 107 MHz); Stokes V up to 0.9 of I (I04) |

The tracked numbers: C03 on both days, and the peak brightness on 17 September.

## 2. The calibrator interference test (C03)

C03 takes the median Stokes I amplitude of the calibrator in each 40 kHz channel and
compares it with its neighbours. It ignores flagged channels. The channels it reports are
the same on both days, in every coarse channel (1.28 MHz):

- the first two and the last channel;
- the centre channel (channel 16 of 32), for example 107.535 and 108.815 MHz.

Calibrator spectrum in coarse channel 84 (107.52 MHz), amplitude over the median:

| channel | 0 | 1 | 15 | 16 | 30 | 31 |
|---|---|---|---|---|---|---|
| 12 Jul, Vir A | 0.91 | 0.94 | flagged | **4.79** | 0.98 | 0.93 |
| 17 Sep, Hyd A | 0.93 | 0.96 | 0.98 | 1.03 | 0.98 | 0.95 |
| 15 Oct, Her A (passes) | 1.11 | 0.99 | 0.93 | 1.21 | 1.15 | 1.00 |

Two causes, both found in the code and the flags:

1. **Edge channels are not flagged where C03 looks.** The ASVO conversion flagged 80 kHz at
   each coarse-channel edge. P-AIRCARS clears all flags of its input at the start
   (`reset_weights_and_flags`), and C03 reads that same input after the run. The edges fall
   5–9 % below their neighbours. On a calibrator spectrum as smooth as Hyd A's this is
   many sigma, and more at higher frequency, where the noise is lower. On 15 October the
   spectrum ripples from channel to channel, so the same edges do not stand out and C03
   passes. This part is a test artefact.
2. **The centre channel is flagged one channel too low.** On 12 July channel 15 is flagged
   in every row, and channel 16, the real centre channel, is 4.8 times its neighbours and
   unflagged. P-AIRCARS computes the centre as `int((0 + 31) / 2) = 15`
   (`do_target_split.py`; `get_bad_chans` in `mwa_utils.py` does the same). For 32
   channels the centre channel is 16. On 17 September and 15 October channel 16 is only
   3 % and 21 % high and channel 15 is not flagged. Why only 12 July is flagged is not
   known.

What this means for the images is not measured: one channel in 32 of the calibrator.

**Proposed changes** (not done):

- C03: also ignore the channels the pipeline does not trust anyway (160 kHz at each
  edge and the centre channel), so that it reports real interference only.
- P-AIRCARS: centre channel 16, not 15. This is an upstream change; it needs your review
  before it goes to the developers.

## 3. What the maps show

Figures: the pipeline's own (`scripts/quiet_paircars_aia.py <obsid> --quv`): Stokes I of four
bands with AIA 193 Å, then Stokes Q, U and V of the same bands. Numbers:
`scripts/calculon/deepdive/srcpol.py` (Stokes at the brightest point of every 10 s map) and
`iquv_mean.py` (scan mean). NOAA regions from the SRS of the day, rotated to the scan time.

### 12 July 2014

![](../figures/quiet2014/jul12_deepdive/jul12_2014_qs_paircars_aia.svg)

![](../figures/quiet2014/jul12_deepdive/jul12_2014_qs_paircars_quv.svg)

- Below 162 MHz: a broad disk, brightest on the east side (x −380″ to −530″,
  y −100″ to −260″), where AIA shows no active region. The brightest point changes by
  4–12 % over the scan below 121 MHz, and by a factor 1.4–2 at 133–161 MHz. Stokes V
  below 2 % of I.
- 131.84 MHz: the brightest point varies by a factor of 21 over the scan, and V/I reaches
  +0.42 in one frame. Its pair partner (133.12 MHz) varies by 1.5. A short event in one
  channel only: interference at 132.015 MHz (shown below).
- 177–241 MHz: the brightest point is a compact source at x +1150″ to +1215″,
  y −420″ to −480″: 1.3 solar radii, off the west limb. Nearest regions: NOAA 12107
  (S19W80, x +885″, y −315″) and 12104 (at the limb). The source is 280″ further out
  than 12107 and unpolarised (V/I −0.02 to +0.07). This is why I07 fails above 160 MHz.
  It could be the corona above these regions or an artefact. Not confirmed.

NOAA events: many small flares in AR 12108 (S07W66) all morning, the nearest at
04:36–04:48 UT, 12 minutes after the scan. No radio event reported near the scan.

### 17 September 2014

![](../figures/quiet2014/sep17_deepdive/sep17_2014_qs_paircars_aia.svg)

![](../figures/quiet2014/sep17_deepdive/sep17_2014_qs_paircars_quv.svg)

- 79–98 MHz: a broad disk, unpolarised; the brightest point changes by 5–60 % over the scan.
- 107–109 MHz: a compact source at x −10″ to −75″, y +200″ to +270″, near NOAA 12166;
  brightness changes by a factor 6–13 within the scan.
- 119–161 MHz: one compact source, circularly polarised (V/I median +0.2 to +0.56, up to
  +0.97), whose brightness changes by a factor 6–47 within the scan. Position x +135″ to
  +305″, y −170″ to −520″, between NOAA 12165 (S08W03) and 12164 (S13W40).
- 177–179 MHz: U/I reaches ±0.5–0.7 and V/I changes sign between the two channels of
  the pair. This looks like polarisation leakage (I04). Not confirmed.
- 196–241 MHz: a compact source at x −40″ to −120″, y +110″ to +175″, V/I +0.7 to
  +0.8, next to NOAA 12166 (N12E13, x −181″, y +83″).

Compact, strongly circularly polarised sources that flicker, above active regions:
this is a noise storm. NOAA reports no radio event near the scan, but a C2.6 flare in
AR 12164 at 03:29–03:44 UT, 5 minutes after it.

### GOES and the MWA dynamic spectrum

Pipeline figure (`figs/01_goes_dynspec`): GOES-15 X-rays around and during the scan,
and the dynamic spectrum P-AIRCARS makes from the three shortest baselines, all 24
channels.

![](../figures/quiet2014/jul12_deepdive/jul12_goes_dynspec.svg)

12 July: GOES at C1, no flare near the scan. No solar bursts; the flux at 70–150 MHz rises
by up to 17 % in the last 40 s. The short bright dashes near 132 MHz are one 160 kHz
channel, 132.075 MHz, at up to 11 × its median, while the five channels next to it stay
within 9 %. Solar bursts are megahertz wide, so this is narrowband interference. The
21-fold variation at 131.84 MHz in the maps comes from this channel (test below).

### 12 July: 131.84 MHz remade without the interference (29 December)

Test: the same pair (131.84 / 133.12 MHz) run three times with the production recipe.
Once as it is, and once with the two fine channels that `sun_rfi_flag.py` finds flagged
in the Sun data: 132.015 MHz (45 × the other channels, the dashes in the dynamic
spectrum above) and 131.535 MHz (4.7 ×). The dynamic spectrum calls the first one
132.075 MHz because it averages 160 kHz. Scripts: `scripts/calculon/deepdive/jul12_rfi.sbatch`,
`jul12_rfi_compare.py`.

![](../figures/quiet2014/jul12_deepdive/jul12_rfi_flag_compare.svg)

| Run | 131.84 MHz: brightest point per frame | max / min | largest \|V/I\| | 133.12 MHz max / min |
|---|---|---|---|---|
| production (20 Dec) | 0.07 – 1.70 MK | 23.8 | 0.31 | 1.54 |
| rerun, as it is | 0.07 – 1.70 MK | 23.8 | 0.31 | 1.54 |
| rerun, interference flagged | 0.77 – 1.03 MK | 1.33 | 0.015 | 1.56 |

- With the two channels flagged, 131.84 MHz is steady. The bright streak south-east of the
  disk in frames 5–6 and the dips in frames 3 and 7 are gone; V/I stays below 2 %.
- 133.12 MHz does not change (frames within 0.5 %). The rise in frame 2, seen in both
  channels and in both runs, is on the Sun.
- In the frames where production was quiet (11–21), the flagged run is 16 % fainter
  at 131.84 MHz (0.81 against 0.96 MK). Why is not known.
- The first try came out identical to production. Our recipe passes
  `--do_forcereset_weightflag`, which makes P-AIRCARS clear every flag of its input,
  ours included (its log: "Restoring flags of measurement set"; calibrated data
  identical, value for value). The test was run again without that option. The same
  option clears input flags in every production run.

![](../figures/quiet2014/sep17_deepdive/sep17_goes_dynspec.svg)

17 September: GOES at C1 and flat during the scan; the C-class flare peaks about 10
minutes after it. Storm bursts at 118–146 MHz near the end of the scan and single bursts at
160–197 MHz; the band medians rise by up to 15 %. This fits the noise storm above.

### Production with interference flagging on three days (29 December)

Test: every channel pair of 12 July 2014, 27 August 2014 and 8 December 2015 checked with
`sun_rfi_flag.py`. Pairs with interference were run again with the production recipe, the
interference channels flagged and `--do_forcereset_weightflag` dropped, so the flags stay.
Pairs without interference were not rerun. Script: `scripts/calculon/deepdive/rfiflag_test.sbatch`.
Figures made 29 December 2026; grey is production, red the flagged run.

| Day | pairs with interference (of 12) | channel | brightest point, median | max / min | largest \|V/I\| |
|---|---|---|---|---|---|
| 12 Jul 2014 | 76-77, 103-104 | 131.84 MHz | 0.94 → 0.81 MK | 23.8 → 1.33 | 0.31 → 0.015 |
| | | 98.56 MHz | 0.83 → 0.83 MK | 1.11 → 1.09 | 0.027 → 0.018 |
| 27 Aug 2014 | 69-70, 76-77, 103-104 | 97.28 MHz | 3.12 → 3.49 MK | 3.19 → 2.93 | 0.16 → 0.16 |
| | | 88.31, 89.59, 98.56, 131.84, 133.12 MHz | 0.98–1.09 × | about the same | about the same |
| 8 Dec 2015 | 103-104 | 131.84 MHz | 0.79 → 0.84 MK | 1.07 → 1.01 | 0.020 → 0.004 |

![](../figures/quiet2014/jul12_deepdive/rfiflag_prod_1089174016.svg)

12 July: the only large change is 131.84 MHz, as in the pair test above.

![](../figures/quiet2014/jul12_deepdive/rfiflag_prod_1093148224.svg)

27 August (noise storm, solar): the storm's light curve and V/I keep their shape; levels
move by −2 to +12 %.

![](../figures/quiet2014/jul12_deepdive/rfiflag_prod_1133581016.svg)

8 December: a jump at frame 11 of 131.84 MHz is removed; the level rises 6 %.

- Interference (instrumental) sits mostly near 98 and 132 MHz on all three days.
- Dropping the forced flag reset did not spoil the polarisation calibration on these days
  (V/I unchanged or lower). On 3 December 2015 it had changed it.
- The flagged runs used P-AIRCARS with the uv-taper patch of 29 December (48a858694);
  production did not. Part of the level changes may come from that (not confirmed).
- **Decision (André, 29 December 2026): production flags interference** (`recipe.yaml`
  `paircars.rfi_flag`, forced flag reset dropped). Days run before then keep their maps.

### 17 September: the calibration step by step (26 December)

The step-by-step notebook (`walkthrough/paircars_walkthrough_sep17.py`, coarse channels
139 and 140, 177.91 and 179.20 MHz, Hyd A) ran through once on calculon. Its log is
`figures/quiet2014/sep17_wt/nb.log`, its figures are under `figures/quiet2014/sep17_wt/nb/`.
The two channels are 1.3 MHz apart, so the Sun should be almost equally bright in both.
Flux of the Sun at each step (from the log's last table):

| step | 177.91 MHz (Jy) | 179.20 MHz (Jy) | ratio |
|---|---|---|---|
| after Hyd A calibration (short baselines) | 21124 | 20483 | 0.970 |
| after intensity self-calibration (image, 4 min) | 33966 | 33149 | 0.976 |
| final 10 s image, without the D (polarisation) correction | 31266 | 32235 | 1.031 |
| final 10 s image, with it | 62292 | 106009 | 1.702 |

![](../figures/quiet2014/sep17_wt/nb/B9_1.svg)

- The two channels agree until the polarisation self-calibration. Its D correction then
  doubles the Sun's flux at 177.91 MHz and multiplies it by 3.3 at 179.20 MHz.
- In its first round the normalised D table has small gains (at 179.20 MHz a median
  amplitude of 0.28 and 0.25 on the two feeds), so applying it multiplies XX and YY by
  about 14 and 15.
- One possible cause was ruled out: the phases of the D table are coherent over the tiles
  in every round (0.71–0.96, where 1 means the same phase on every tile), so the
  normalisation is not dividing by a small, scattered sum.

![](../figures/quiet2014/sep17_wt/dtable_rounds.svg)

This is a likely origin of the U and V oddities at 177–179 MHz in the maps above. Not
confirmed: the notebook's final image is not the pipeline's, and whether the noise storm
causes the small gains is not known. On 4 December 2015 the same step was first blamed
for a too-bright band and later cleared (the cause was lost calibrator flags); whether the
Hyd A flags of this run are kept is not checked here.

## 4. Finding

- **17 September 2014 is not a quiet day.** The pipeline imaged a noise storm over
  active regions. The quiet-Sun tests (I01, I04) fail as they should. NOAA's event list
  does not show it, so the NOAA screening proposed for 15 October would not catch this
  day.
- **12 July 2014 is mostly quiet.** Below 162 MHz the maps look like a quiet Sun. Above
  it a compact source off the west limb dominates.
- **The 21-fold variation at 131.84 MHz on 12 July is narrowband interference** at
  132.015 MHz (and 131.535 MHz). Flagging these two fine channels makes the channel
  steady (max/min 23.8 → 1.33). Since 29 December 2026 production flags such channels
  (tested on 12 July, 27 August and 8 December, above).
- **C03 fails on both days for reasons that are not interference**: unflagged edge
  channels (test artefact) and, on 12 July, a centre channel flagged one channel too low
  (P-AIRCARS).

## Open

- Why the flagged 131.84 MHz run is 15 % below 133.12 MHz (0.81 against 0.95 MK); the uv-taper patch is one candidate (not confirmed).
- Measure what the unflagged centre channel does to the 12 July calibration (one
  channel in 32).
- Why channel 15 is flagged on 12 July only.
- The compact source off the west limb on 12 July above 177 MHz: real or artefact.
- 17 September: why the D table's normalised gains are small, and whether the same step
  inflates the flux on a quiet day (for example 4 December 2015 at 177–179 MHz). This is
  the question of the deep dive: what does a noise storm do to the calibration?
- The catalogue: NOAA lists miss noise storms. A test on the maps themselves (compact,
  polarised, variable) would catch them.
