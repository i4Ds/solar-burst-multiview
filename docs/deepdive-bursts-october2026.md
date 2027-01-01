# Deep dive: the 36 bursts imaged in October 2026 (1 Jan 2027)

Question (bursts pipeline, 1 Jan 2027): before the bursts pipeline redoes them, are the 36
products of the October 2026 "MWA Image Board" (Perth) right? For each: what was it made
with, did calibration work, is the map believable, what is odd, and what should the redo
watch for?

**Answer.** 17 can stay as they are, 15 stay with a caveat, 4 need a redo.

- **Redo, instrumental.** 30 Sep 2022 ch 116 (2 s burst series): its calibrator was converted
  with AOFlagger on (ASVO job 929914). 21 Dec 2023: stripes over the whole field; its
  calibrator's bandpass is broken. 29 Dec 2024: no image, P-AIRCARS stopped in the uv-taper
  step. 12 Dec 2025 ch 138: the source sits near disk centre in all 50 frames, while the
  channels on either side put it at the west limb.
- **Every product** was made with the October P-AIRCARS (3.0.7, commit `fa4aa91` plus our 4
  patches of 8 Oct). That version removes the calibrator's flags after the first bandpass
  round (fixed 17 Dec, `bb30cde`). The logs show the drop in 27 of 34 runs. So the brightness
  scale of the October maps is uncertain; in the 4 Dec 2015 deep dive this bug made one channel
  27 % too bright. Its effect on positions was not tested.
- **All other targets and calibrators had AOFlagger off** (Birli `--no-rfi`, read from each
  MS's HISTORY table).
- **Believable maps.** Where STIX saw the flare, the radio source lies 0.1–0.5 R☉ from it in 18
  of 21 products. It sits at the same west-limb place in 10 of 11 channels of 12 Dec 2025. The
  peaks are 40 MK to 6500 MK. That is 50 to 8000 times the quiet Sun of 7 Jan 2025 (0.8 MK)
  and comparable to the noise-storm days (400–900 MK).

![](../figures/active/october_review/01_contact.png)

All 36 at their imaged peak; frame colour is the verdict (green keep, yellow caveat, red redo).

Data: everything was read as it was left in October; nothing was rerun. A read-only job on
calculon (`scripts/calculon/october_review/collect.py`, sbatch, 1 Jan 2027) collected for
each product: the P-AIRCARS command and logs, the flag summaries, the Birli command line from
the HISTORY table of the Sun and calibrator MSs, the calibration plots, and the final
helioprojective maps (`pbcor_hpcs`). `scripts/october_review.py` measures the maps,
`scripts/october_review_figs.py` makes the figures, and
`configs/active/october_review_verdicts.json` holds the verdicts. The maps of all 33 imaged
products are still on calculon under `/scratch/andre_csillaghy/paircars/out/`. The two
composites (12 Dec all channels, 12 Dec ch 161→158) have no maps of their own. 29 Dec 2024
never had one.

This review follows the deep-dive form, but it has no reference run with intermediate files.
A rerun needs André's go, and the bursts pipeline will redo all of them anyway.

## Part A: terms

- **Product**: one board entry: one coarse channel (1.28 MHz), Stokes I, one 4 s window at
  the burst peak, or a series of 2 s maps (12 Dec 2025, 30 Sep 2022).
- **AOFlagger**: the automatic interference flagger in Birli, the program that converts raw MWA
  data to measurement sets (MS). It flagged 95–98 % of the 30 Sep 2022 burst, so our rule is
  AOFlagger off (`--no-rfi`) everywhere. Nothing made from AOFlagger-on data goes on the gallery.
- **S/N**: brightest point on the Sun divided by the noise (robust rms) 3–7 R☉ from Sun centre.
- **Self-cal DR**: the dynamic range (peak / rms) P-AIRCARS reaches in its last
  self-calibration round, from `selfcal_*_int.log`.
- **T_B**: brightness temperature from the peak in Jy/beam and the restoring beam
  (Rayleigh–Jeans). The quiet-Sun pipeline's `peak_mk` uses the same conversion, so the two
  can be compared.
- **Instrumental / solar**: every oddity is labelled by the evidence. A cause that was not tested
  is written "not confirmed".

## Part B: step by step

### B1. The products

![](../figures/active/october_review/01_contact.png)

`01_contact.png`: all 36 products at their imaged peak, ±2200″, linear from 0 to the peak.
Frame colour: green keep, yellow caveat, red redo. The two grey panels are composites, and
29 Dec 2024 has no map. The runs were made 10–26 Oct 2026. 26 products needed one P-AIRCARS run and
8 needed two to four; the only run of 29 Dec 2024 failed. A failed first attempt was rerun in the same work folder, which reused the
calibrator and self-calibration tables of the first attempt.

### B2. Data conversion: was AOFlagger off?

![](../figures/active/october_review/02_provenance.svg)

`02_provenance.svg`: for each product, the Birli command line stored in the HISTORY table of
the Sun MS and of the calibrator MS. The Sun MSs were all made on calculon with
`birli --no-rfi --flag-edge-width 80 --avg-freq-res 160` at 0.25 s. The calibrators came from
ASVO conversions at 2 s / 160 kHz with `--no-rfi`, with one exception.

![](../figures/active/october_review/11_sep30_aoflagger.png)

`11_sep30_aoflagger.png`: the exception. The 2 s burst series of 30 Sep 2022 (ch 116, runs of
10–13 Oct) used calibrator 1348574416 from ASVO job 929914. That job is an older conversion at
4 s with no `--no-rfi`, so AOFlagger was on. P-AIRCARS was run with
`--do_forcereset_weightflag`, which resets flags and weights. But Birli had already averaged
the calibrator with the AOFlagger flags, so the data are not the same as a no-AOFlagger
conversion. The 4 s product of the same burst (ch 125, 26 Oct) used the new conversion, job
1115925, without AOFlagger. The two maps agree in position. The rule still applies: **ch 116 is
a redo and should not be on the gallery**. On André's go (1 Jan 2027) it is off the October page,
the gallery's copy of the image board and the 30 Sep 2022 observation page. The board itself
(`~/mwa-board`) is unchanged. The map itself is clean
(S/N 1478), so this is a rule matter, not a visible defect.

### B3. P-AIRCARS version and options

![](../figures/active/october_review/02_provenance.svg)

Third column of `02_provenance.svg`: every product ran on the same P-AIRCARS.

All runs used the clone `~/paircars/P-AIRCARS` ("old"): the imaging traceback of 29 Dec 2024
names `/home2/andre_csillaghy/paircars/P-AIRCARS/paircars/...`. The clone's reflog shows
`fa4aa91` (1 Oct, 3.0.7) plus the patches `1dd4535`, `9cb1f67`, `6877129`, `395cdff` of
7–8 Oct, and no change after that until December. The options were the same in every run, except that the 2 s runs used 2 s maps
(and 4 runs `--mem_frac 0.05 --walltime 06:00:00`):

    run-mwa-paircars ... --do_forcereset_weightflag --timerange <window> --image_timeres 4 (or 2)
        --pol I --no_polcal --cpu_frac 0.05 --mem_frac 0.10 --cluster --partition cpu-daily
        --max_worker 1 --walltime 12:00:00

That means Stokes I only, no polarisation calibration, and P-AIRCARS's own flagging
(`flag_badants`, uv-domain flagging in self-cal) on. The fixes that came later are all
missing: calibrator flags kept (`bb30cde`, 17 Dec), broken tiles flagged on every baseline
(`8315e5a`, 19 Dec), and the upstream updates of 6 Nov.

### B4. Calibrator: flagging and bandpass

![](../figures/active/october_review/03_calibration.svg)

`03_calibration.svg`: calibrator to target time (2.9–7.5 h; P-AIRCARS accepts up to 24 h),
data flagged at each step, Sun tiles flagged completely, and the final self-cal dynamic range.

**Flag drop after bandpass round 1.** In 27 of 34 runs, the calibrator's flagged fraction falls
after the first bandpass round. Examples: 17 Jun 2022 22 % → 4 %; 28 Jul 2024 25 % → 1.5 %;
6 Oct 2026 72 % → 4 %. The second round then flags again (to 43 %, 41 %, 19 %). This is the
behaviour of `restore_flag=True` in the October code, found in the 4 Dec 2015 deep dive
(walkthrough B3.4): the first round removes every earlier flag, broken tiles included.
**Instrumental (software), found in the code and seen in these logs.** How much it changed
each October map was not tested.

**Old data are heavily flagged.** 2022–2024 (128-tile array, Phase II extended): 26–58 % of the
Sun data flagged and 8–27 % of tiles dead. Phase III (2025–2026, 256 tiles): 20–38 % flagged.

![](../figures/active/october_review/12_bandpass.png)

`12_bandpass.png`: the first two tiles of every calibrator bandpass, as P-AIRCARS plotted them.
20 are flat, with gains of about 0.1–2. One is not:

![](../figures/active/october_review/13_bandpass_hyda.png)

`13_bandpass_hyda.png`: HydA 1387139416, the calibrator of 21 Dec 2023. The gains are 10–20
instead of about 0.8, X and Y differ by a factor of 2, and every tile drops to about 4 at
162.72 and 162.88 MHz. **Instrumental, in the calibrator data.** The cause was not confirmed; a
different attenuation or a partly missing band in that scan are possible. It explains why that
map is unusable (B6). The 12 Dec 2025 ch 138 calibrator (1449573384) looks like the one of
ch 143, 146 and 152, whose maps are fine. So the ch 138 problem is not in the bandpass.

### B5. Self-calibration

![](../figures/active/october_review/04_selfcal_rounds.svg)

`04_selfcal_rounds.svg`: dynamic range per self-calibration round (P-AIRCARS starts from a
Gaussian model, phase-only until the range converges, then amplitude and phase). No run reports
a failed self-calibration. Final ranges: 90 (21 Dec 2023), 120–140 (12 Dec ch 97 and 132,
29 Jul 2026), up to 13 600 (16 Sep 2022). Low ranges go with the weak maps in B6. 12 Dec ch 138
reached 1275, as high as its neighbours, yet its source is in the wrong place (B7). A high
self-cal range does not prove a right position.

### B6. The maps: noise, sidelobes, beam

![](../figures/active/october_review/08_artefacts.svg)

`08_artefacts.svg`: S/N, deepest negative within 3 R☉, brightest point 2–7 R☉ (both as % of
the peak), and the restoring beam.

![](../figures/active/october_review/10_odd_maps.png)

`10_odd_maps.png`: the full 12 000″ field, scaled to show the negatives, for the odd maps and
one clean one.

- **21 Dec 2023 (1387165944): stripes over the whole field**, beam 8504″ × 575″, S/N 15.
  **Instrumental**, consistent with the broken calibrator bandpass (B4); not confirmed by a
  test. Redo.
- **12 Dec 2025 ch 97 and ch 132, 29 Jul 2026, 25 Dec 2024 (1419137056), 30 Mar 2026:**
  S/N 53–136, negatives −6 to −17 %, blotches far from the Sun. **Instrumental** (low
  dynamic range). The burst sources in them are still real (they match the flares and the
  other channels). Caveat.
- **30 Mar 2026 (X1.4 flare):** several extended sources on the disk. A type IV continuum
  is extended, so the **extent is likely solar**. The blotches outside it are instrumental.
- **11 Nov 2025 04:31 (1446870616):** two sources of similar size, one at the NW limb
  0.32 R☉ from the STIX C3.6 flare and one on the disk. The image is clean (S/N 503), so both
  are kept. Solar or instrumental: not confirmed.

### B7. Position against AIA 193 Å, STIX and the other channels

![](../figures/active/october_review/05_aia193.png)

`05_aia193.png`: one overlay per observation, as the image board made them in October
(AIA 193 Å synoptic images, NOAA regions, PFSS lines where available). Distance from the radio
peak to the STIX flare position (`configs/active/active_joint.json`):

| product | STIX flare | radio peak | distance |
|---|---|---|---|
| 29 Nov 2024 1416884416 | C5.4, (−216″, 187″) | (41″, 136″) | 0.27 R☉ |
| 25 Dec 2024 1419137056 / 296 | M5.0, (−88″, −297″) | (−300″, −497″) / (−192″, −562″) | 0.30 / 0.29 R☉ |
| 11 Nov 2025 1446865216 | C4.3, (439″, 280″), 02:18–03:10 | (110″, −508″) | **0.88 R☉** |
| 11 Nov 2025 1446870616 | C3.6, (374″, 291″) | (451″, 587″) | 0.32 R☉ |
| 12 Dec 2025, 10 channels | M2.0, (899″, −337″) | west limb, r = 1.25–1.37 R☉ | 0.27–0.47 R☉ |
| 12 Dec 2025 ch 138 | M2.0, (899″, −337″) | (98″, −18″) | **0.88 R☉** |
| 27 Dec 2025 1450835520 | M5.2, (−919″, −172″) | (48″, −162″) | **0.99 R☉** |
| 6–7 Jan 2026, 3 products | C4.5 / C7.4 | near disk centre | 0.11–0.41 R☉ |

A type III source at 160 MHz lies at about 1.1–1.5 R☉ from Sun centre, above the flare. So
offsets of 0.1–0.4 R☉, outward, are what we expect. Three are far from the flare:

![](../figures/active/october_review/09_dec12_channels.png)

`09_dec12_channels.png`: 12 Dec 2025, every channel at its own 2 s peak (AIA panel from the
board). From 124 to 221 MHz the source is at the west limb, 0.27–0.47 R☉ above the STIX flare.
**Only ch 138 (177 MHz) has it near disk centre**, in all 50 of its frames, while ch 132
(169 MHz) and ch 143 (183 MHz) put it at the limb in all 50. A broadband burst cannot jump
1150″ inside 6 MHz and back. **Instrumental**, a position error in that channel. The cause is
not confirmed; a self-calibration that locked onto its starting model is possible (B5). Redo.
Ch 97 has diffuse disk emission in 14 of 50 frames besides the limb source (caveat).

27 Dec 2025 (clean map at disk centre, 0.99 R☉ from the flare at the east limb) and
11 Nov 2025 03:01 (0.88 R☉ from the STIX flare of that hour): these may be another source on
the Sun or a position error. **Not confirmed**; caveat. The redo in all channels will show
whether the position holds across frequency.

### B8. Brightness against the quiet Sun

![](../figures/active/october_review/06_brightness.svg)

`06_brightness.svg`: peak T_B of each product and the quiet-Sun pipeline's peak on nearby
days (`metrics.json` of the quiet days on calculon: 7 Jan 2025 0.8 MK, 2 Jan 2025 10 MK,
10 Jan 2025 22 MK, 7 Oct 2025 407 MK, 26 Nov 2024 879 MK at ch 120). The bursts are
120–6500 MK; the type IV of 30 Mar 2026 is 42 MK. That is what metre-wave bursts reach, and
well above the quiet days. No product is suspiciously faint or bright. Two limits: the October
calibrator-flag bug (B4) makes each value uncertain, in the 4 Dec 2015 case by up to 27 %; and
no quiet day was processed near the 2022–2023 events.

### B9. Timing against the light curve and e-Callisto

![](../figures/active/october_review/07_timing.svg)

`07_timing.svg`: the MWA light curve of the imaged channel (from the board, 0.25 s), the
imaged window, the e-Callisto peak, and the light-curve maximum.

- **From late 2024 on, every light curve starts with a spike** in its first seconds, 10–2000×
  the median, in all channels at once. This is the first-frame problem of the 26 Nov 2024
  deep dive: **instrumental**. The October windows avoided it; the redo must too.
- The windows sit on the burst in most products. Exceptions: 30 Mar 2026 (flat continuum, so
  there is no peak to take), 11 Nov 2025 03:01 and 6 Oct 2026 (small bumps, light curve ×2),
  and 25 Dec 2024 04:51 (the last 4 s of the observation).
- 28 Jul 2024 (type II): the window is on the rise, 17 s before the e-Callisto peak.
  19 Sep 2022 and 10 Aug 2024: e-Callisto peaks 25 and 35 s after the MWA maximum (type V, RSP).
  The MWA light curve is the better guide at the MWA frequency; solar.

## Summary: all 36 products

| # | product | date, type | MHz, window (UTC) | calibrator | AOFlagger off | S/N | self-cal DR | peak T_B (MK) | verdict | why | the redo should watch |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1339475176_ch127_peak4s | 2022-06-17, III | 162.6, 04:27:51–04:27:55 (4 s) | 3C444 1339452016 | yes | 120 | 504 | 240 | **caveat** | Limb source SW, at the right time. 47 % of the Sun data flagged, 28 of 136 tiles dead (Phase II extended); 26 % of the flux lies beyond 2 R☉. | heavy flagging; check the outer halo against the beam |
| 2 | 1347335176_ch140_peak4s | 2022-09-16, III | 179.2, 03:47:01–03:47:05 (4 s) | HerA 1347359296 | yes | 2613 | 13558 | 1279 | **keep** | S/N 2613, self-cal DR 13 600, one clean source over the AR at the burst peak. Channel 140 (179 MHz), not 127. | nothing special |
| 3 | 1347594008_ch127_peak4s | 2022-09-19, III/V | 162.6, 03:40:55–03:40:59 (4 s) | PKS0408-65 1347571816 | yes | 454 | 1308 | 413 | **keep** | S/N 454, one clean source at the MWA light-curve maximum (e-Callisto peak 25 s later). | type V after the III: follow the later peak too |
| 4 | 1348547272_ch116_s2burst | 2022-09-30, III/VI | 148.5, 04:28:19–04:29:07 (2 s) | 3C444 1348574416 | target yes, **calibrator NO** | 1478 | 3695 | 6527 | **redo** | Calibrator 1348574416 is ASVO job 929914, converted with AOFlagger ON (MS HISTORY). The map itself is clean (S/N 1478). | use the no-AOFlagger calibrator conversion (job 1115925, as ch 125 did) |
| 5 | 1348547272_ch125_peak4s | 2022-09-30, III/VI | 160.0, 04:28:37–04:28:41 (4 s) | 3C444 1348574416 | yes | 890 | 727 | 487 | **keep** | S/N 890, one source at the burst peak; calibrator reconverted without AOFlagger (job 1115925). | nothing special |
| 6 | 1387165944_ch127_peak4s | 2023-12-21, III | 162.5, 03:53:22–03:53:26 (4 s) | HydA 1387139416 | yes | 15 | 52 | 792 | **redo** | Stripes across the whole field, restoring beam 8504″ × 575″, S/N 15, self-cal DR 90. Instrumental; cause not confirmed (58 % flagged, 26 of 145 tiles dead, 4 s). | check uv coverage after flagging and the restoring-beam fit before imaging |
| 7 | 1406167216_ch127_peak4s | 2024-07-28, II | 162.5, 02:01:27–02:01:31 (4 s) | PicA 1406154616 | yes | 1049 | 1762 | 1018 | **keep** | S/N 1049, source north of disk centre over the AR. Window on the rise, 17 s before the e-Callisto type II peak. | image the whole type II, not 4 s |
| 8 | 1407292216_ch127_peak4s | 2024-08-10, RSP | 162.5, 02:30:31–02:30:35 (4 s) | PicA 1407276200 | yes | 646 | 3403 | 1099 | **keep** | S/N 646, two lobes over the AR at the flare; broad RSP hump peaks 35 s later. | follow the 40 s hump |
| 9 | 1416884416_ch127_peak4s | 2024-11-29, III | 162.5, 03:00:15–03:00:19 (4 s) | J0636-2042 1416862472 | yes | 239 | 265 | 422 | **caveat** | Burst at the right time, 0.27 R☉ from the STIX C5.4 flare. 58 % flagged, 39 of 144 tiles dead; only 2.8 min of data. | heavy flagging |
| 10 | 1419137056_ch127_peak4s | 2024-12-25, III | 162.5, 04:47:45–04:47:49 (4 s) | PKS2356-61 1419161128 | yes | 117 | 194 | 122 | **caveat** | Source 0.30 R☉ from the STIX M5.0 flare, but S/N 117, self-cal DR 194, blotchy background to 6000″. | low dynamic range; check the calibrator (PKS2356-61, 6.7 h) |
| 11 | 1419137296_ch127_peak4s | 2024-12-25, II | 162.5, 04:51:45–04:51:49 (4 s) | PKS2356-61 1419161128 | yes | 136 | 246 | 1255 | **caveat** | Type II. Source 0.29 R☉ from the STIX flare; S/N 136, DR 246. Window in the last 4 s of the observation. | window at the observation end; the first run gave no result |
| 12 | 1419477136_ch127_peak4s | 2024-12-29, VI | –, 03:12:24–03:12:28 (4 s) | J1218-1018 1419455048 | yes | – | 615 | – | **redo** | No image: imaging stopped in calc_uvtaper (IndexError, the uv histogram never falls below 1 % of its maximum). Calibration and self-cal (DR 615) finished. | pipeline error, not the data (not confirmed); check the uv-taper step |
| 13 | 1446861616_ch127_peak4s | 2025-11-11, untyped | 162.5, 02:00:11–02:00:15 (4 s) | HydA 1446843296 | yes | 117 | 1690 | 1983 | **caveat** | Bright burst (light curve ×50) but S/N only 117 and a diffuse source; DR 1690 from the reused self-cal of the first run. | compare with neighbouring frames; self-cal was reused from the first run |
| 14 | 1446865216_ch127_peak4s | 2025-11-11, untyped | 162.5, 03:01:32–03:01:36 (4 s) | HydA 1446843296 | yes | 512 | 2428 | 1980 | **caveat** | Weak event (light curve ×2), untyped, tier C. Source 0.88 R☉ from the STIX flare of that hour. | is this a burst at all? check the dynamic spectrum first |
| 15 | 1446870616_ch127_peak4s | 2025-11-11, untyped | 162.5, 04:31:45–04:31:49 (4 s) | 3C444 1446893720 | yes | 503 | 7697 | 1598 | **caveat** | Two sources: NW limb (0.32 R☉ from the STIX C3.6 flare) and one on the disk of similar size. Both kept (solar or instrumental not confirmed). | two sources: follow both in time |
| 16 | 1449551392_allch_s2 | 2025-12-12, untyped | –, 05:09:40–05:11:28 (2 s) |  3C444 | – | – | – | – | **caveat** | Composite of the 11 channel series; contains ch 138 (wrong position) and the weak ch 97 and 132. | rebuild from the redone channels |
| 17 | 1449551392_ch120_s2_full | 2025-12-12, untyped | 153.5, 05:09:40–05:11:28 (2 s) | 3C444 1449573328 | yes | 394 | 1711 | 1591 | **keep** | West-limb source 0.37 R☉ above the STIX M2 flare, same place as the neighbours; S/N 394, DR 1711. | nothing special |
| 18 | 1449551392_ch132_peak4s | 2025-12-12, untyped | 168.9, 05:11:15–05:11:19 (4 s) | 3C444 1449573328 | yes | 89 | 136 | 1105 | **caveat** | Limb source present, but a diffuse disk source of similar size, negatives −11 %, self-cal DR 136. | low self-cal DR in this channel |
| 19 | 1449551392_ch132_s2_full | 2025-12-12, untyped | 168.9, 05:09:40–05:11:28 (2 s) | 3C444 1449573328 | yes | 89 | 136 | 1139 | **caveat** | Same as the 4 s product (same self-cal): limb source plus diffuse disk source, DR 136. | low self-cal DR in this channel |
| 20 | 1449551392_ch138_s2_full | 2025-12-12, untyped | 176.6, 05:09:40–05:11:28 (2 s) | 3C444 1449573384 | yes | 548 | 1275 | 1941 | **redo** | Source near disk centre in all 50 frames, while ch 132 (169 MHz) and ch 143 (183 MHz) put it at the west limb in all 50. Instrumental: a position error in this channel (cause not confirmed). | check the position against the neighbouring channels frame by frame |
| 21 | 1449551392_ch143_s2_full | 2025-12-12, untyped | 183.0, 05:09:40–05:11:28 (2 s) | 3C444 1449573384 | yes | 565 | 917 | 1940 | **keep** | West limb, consistent with the other channels; S/N 565. | nothing special |
| 22 | 1449551392_ch146_s2_full | 2025-12-12, untyped | 186.8, 05:09:40–05:11:28 (2 s) | 3C444 1449573384 | yes | 555 | 928 | 2098 | **keep** | West limb, consistent; S/N 555. | nothing special |
| 23 | 1449551392_ch152_s2_full | 2025-12-12, untyped | 194.5, 05:09:40–05:11:28 (2 s) | 3C444 1449573384 | yes | 565 | 994 | 2132 | **keep** | West limb, consistent; S/N 565. | nothing special |
| 24 | 1449551392_ch158_s2_full | 2025-12-12, untyped | 202.2, 05:09:40–05:11:28 (2 s) | 3C444 1449573440 | yes | 587 | 1477 | 1923 | **keep** | West limb, consistent; S/N 587. | nothing special |
| 25 | 1449551392_ch161-158_drift_h | 2025-12-12, untyped | –, 05:09:40–05:11:28 (2 s) | 3C444 1449573440 | – | – | – | – | **keep** | Composite of ch 161 and 158, both kept. | rebuild from the redone channels |
| 26 | 1449551392_ch161_s2_full | 2025-12-12, untyped | 206.0, 05:09:40–05:11:28 (2 s) | 3C444 1449573440 | yes | 533 | 1418 | 1750 | **keep** | West limb, consistent; S/N 533. | nothing special |
| 27 | 1449551392_ch167_s2_full | 2025-12-12, untyped | 213.7, 05:09:40–05:11:28 (2 s) | 3C444 1449573440 | yes | 855 | 1611 | 1488 | **keep** | West limb, consistent; S/N 855. | nothing special |
| 28 | 1449551392_ch173_s2_full | 2025-12-12, untyped | 221.4, 05:09:40–05:11:28 (2 s) | 3C444 1449573440 | yes | 803 | 1755 | 1155 | **keep** | West limb, consistent; S/N 803. | nothing special |
| 29 | 1449551392_ch97_s2_full | 2025-12-12, untyped | 124.1, 05:09:40–05:11:28 (2 s) | 3C444 1449573272 | yes | 76 | 123 | 230 | **caveat** | Limb source present in 36 of 50 frames, diffuse disk emission in 14; S/N 76, DR 123, three components. | lowest channel: weak self-cal |
| 30 | 1450835520_ch127_peak4s | 2025-12-27, untyped | 162.5, 01:51:55–01:51:59 (4 s) | HydA 1450817864 | yes | 620 | 2208 | 698 | **caveat** | Clean source (S/N 620) but at disk centre, 0.99 R☉ from the STIX M5.2 flare at the east limb. Solar or instrumental not confirmed. | position against other channels and against the flare |
| 31 | 1451778960_ch128_peak4s | 2026-01-06, IIIG/3 | 163.8, 23:56:42–23:56:46 (4 s) | CenA 1451768544 | yes | 394 | 1610 | 2511 | **keep** | S/N 394, one source 0.30 R☉ from the STIX C4.5 flare. Channel 128. | nothing special |
| 32 | 1451779192_ch127_peak4s | 2026-01-06, IIIGG/3 | 162.5, 23:59:49–23:59:53 (4 s) | CenA 1451768712 | yes | 167 | 623 | 800 | **keep** | S/N 167, source 0.11 R☉ from the STIX flare. | nothing special |
| 33 | 1451801392_ch129_peak4s | 2026-01-07, IIIGG/3 | 165.0, 06:11:11–06:11:15 (4 s) | PicA 1451820360 | yes | 187 | 1920 | 1537 | **keep** | S/N 187, DR 1920, source 0.41 R☉ from the STIX C7.4 flare. Channel 129. | nothing special |
| 34 | 1458877312_ch127_peak4s | 2026-03-30, IV | 162.5, 03:42:04–03:42:08 (4 s) | PicA 1458901872 | yes | 53 | 518 | 42 | **caveat** | Type IV continuum during an X1.4 flare: extended emission is expected. S/N 53, negatives −17 %, calibrator with 41 of 256 tiles dead; the light curve is flat, so the 4 s are not a peak. | image the continuum over minutes, not a peak |
| 35 | 1469325616_ch127_peak4s | 2026-07-29, III/2 | 162.5, 02:00:36–02:00:40 (4 s) | PicA 1469313488 | yes | 86 | 130 | 1661 | **caveat** | East-limb source at the burst peak; S/N 86, self-cal DR 130, 39 % of the flux beyond 2 R☉. | low dynamic range |
| 36 | 1475301616_ch127_peak4s | 2026-10-06, II/3 | 162.5, 06:01:28–06:01:32 (4 s) | 3C444 1475317992 | yes | 320 | 574 | 2174 | **caveat** | Source over the AR, S/N 320; the calibrator started with 72 % flagged (48 dead tiles). Window on a small bump (light curve ×2). | calibrator quality; the type II needs the whole observation |

Counts: 17 keep, 15 caveat, 4 redo. "Keep" means position and shape are believable. The
brightness scale carries the B4 caveat for all 36.

## Oddities: instrumental or solar

| oddity | products | label | evidence |
|---|---|---|---|
| calibrator converted with AOFlagger on | 30 Sep 2022 ch 116 | instrumental (processing) | MS HISTORY: job 929914, no `--no-rfi` |
| calibrator flags removed after bandpass round 1 | 27 of 34 runs | instrumental (software) | flag summaries; same as 4 Dec 2015 (`bb30cde`) |
| stripes, 8504″ beam | 21 Dec 2023 | instrumental | calibrator bandpass 10–20 with a drop at 162.7 MHz |
| no image, uv-taper error | 29 Dec 2024 | instrumental (software) | `calc_uvtaper` IndexError; cause of the uv histogram not confirmed |
| source at disk centre in one channel | 12 Dec 2025 ch 138 | instrumental | ch 132 and 143 at the limb in all 50 frames |
| spike in the first seconds | all 2024–2026 light curves | instrumental | all channels at once; 26 Nov 2024 deep dive |
| low dynamic range, −6 to −17 % negatives | 12 Dec ch 97, 132; 25 Dec 2024; 29 Jul 2026; 30 Mar 2026 | instrumental | self-cal DR 120–250 |
| extended sources during X1.4 | 30 Mar 2026 | likely solar (type IV) | e-Callisto type IV 03:03–04:00 |
| second source on the disk | 11 Nov 2025 04:31 | not confirmed | clean map, S/N 503 |
| source far from the STIX flare | 27 Dec 2025; 11 Nov 2025 03:01 | not confirmed | 0.99 and 0.88 R☉ |
| diffuse disk emission in 14 of 50 frames | 12 Dec ch 97 | not confirmed | lowest channel, DR 123 |

## Found, not confirmed by a test

- How much the calibrator-flag bug changed each October brightness.
- Why the HydA 1387139416 bandpass is 20× high with a step inside the channel.
- Why 12 Dec ch 138 self-calibrated to a position near disk centre.
- Why the uv histogram of 29 Dec 2024 never fell below 1 % of its maximum.

## What the bursts pipeline's redo should watch

1. AOFlagger off for the calibrators too. Check the MS HISTORY, not the job list. Never use ASVO
   job 929914 (1348574416); use job 1115925.
2. Use today's P-AIRCARS (`new`, with `bb30cde` and `8315e5a`). Compare the brightness with
   the October value for a few products; the difference measures the flag bug.
3. Check each calibrator's bandpass before using it. Replace HydA 1387139416 (21 Dec 2023) with
   another calibrator.
4. Compare positions channel by channel and frame by frame. A channel whose source jumps away
   from its neighbours (12 Dec ch 138) is a calibration failure, not a second source.
5. Leave out the first seconds of each 2024–2026 observation (the first-frame spike).
6. Image whole events, not 4 s: the type II of 28 Jul 2024 and 6 Oct 2026, the RSP of
   10 Aug 2024, the type IV of 30 Mar 2026.
7. Catch the uv-taper error (29 Dec 2024) and report it instead of stopping.
8. Rebuild the two 12 Dec 2025 composites from the redone channels.

## Questions for André

- 30 Sep 2022 ch 116 (2 s burst series) used AOFlagger-on calibrator data. Take it off the
  October page and the image board? **Answered 1 Jan 2027: yes.** It is off the gallery
  (`WITHDRAWN` in `scripts/bursts_site.py`); `~/mwa-board` is unchanged.
- `~/mwa-board/judgements.json` has one verdict (12 Dec 2025 ch 132, 4 s: "ok"). This review
  says "caveat" for it (self-cal DR 136, a second diffuse source). Change it?

## Where it is in the code

| what | where |
|---|---|
| collection on calculon (read only) | `scripts/calculon/october_review/collect.py`, `collect.sbatch`; output `/scratch/andre_csillaghy/october_review/` |
| measurements | `scripts/october_review.py` → `figures/active/october_review/review.json` |
| figures | `scripts/october_review_figs.py` → `figures/active/october_review/*.png` |
| verdicts | `configs/active/october_review_verdicts.json` |
| the board | `~/mwa-board/board.json`, `judgements.json` (unchanged) |
