# Deep dive: 27 August 2014, 04:16–04:21 UT (MWA 1093148224)

Quiet-Sun observation, calibrated on Cen A (1093159024, observed 3.0 h after the Sun)
and then self-calibrated by P-AIRCARS (quiet-Sun pipeline, recipe v2). This report
follows the deep-dive template (docs/deep-dive-template.md). Every finding is marked
**solar** (comes from the Sun, always kept) or **instrumental** (calibration, receiver,
software), with the evidence.

Last update: 31 Dec 2026. Unless they say otherwise, the figures were made on 29 Dec 2026 by
`scripts/calculon/deepdive/aug27_results.py` from the pipeline's kept products.
The step-by-step figures (section 10) come from the walkthrough notebook, same day.
Maps use the quiet-Sun colour table (jet, 0–1.6 MK); brighter sources saturate.

## Summary

Each finding with the figure that shows it. The sections below have all the steps.

**1. Compact source at the west limb (+1150″, +80″), 2.5–17 MK, varying every 10 s. Solar**
(a noise storm over an active region; type not confirmed). Same place in all 24 channels
and at all times; it gets brighter with frequency.

![All 24 channels, mean of the scan](../figures/quiet2014/aug27_dd/results/maps_all_channels.svg)

**2. Bursts at 04:17:55–04:19:05 below 100 MHz and at 04:19:55 at 150–240 MHz. Solar.**
In all bands at once, and short.

![Compact source and disk over time](../figures/quiet2014/aug27_dd/results/brightness_over_time.svg)

**3. 79–99 MHz were missing. Software** (P-AIRCARS `calc_uvtaper` crash), fixed: below
100 MHz no uv bin falls below 1 %, which the code did not expect. Imaged after the patch.

![uv histograms per pair](../figures/quiet2014/aug27_dd/results/uvtaper_low_bands.svg)

**4. 217.60 MHz is 13–18 % fainter than 216.31 MHz on the quiet disk, all scan.
Instrumental: the leakage (polarisation) table of 217.60 MHz makes it.** Every step before
it agrees within 7 %. With one leakage table for both channels the ratio is 0.96, as
without any correction; with each channel's own table it is 0.86. The same table
also removes the noise storm's circular polarisation. With the 216.31 MHz table for both
channels and the brightness restored, both are repaired (test on copies; the archive maps are
unchanged).

![Brightness and polarisation with each leakage table](../figures/quiet2014/aug27_dd/leakscale/shared_table_maps.svg)

![Circular polarisation of the noise storm and channel ratio over time](../figures/quiet2014/aug27_dd/leakscale/shared_table_time.svg)

It is not only this channel and not only this day: 34 of the 169 leakage tables of the eight
processed days are suspicious, nearly all on the four days with a strongly polarised source
(section 10). On this day the noise storm also loses its polarisation at 178, 196 and 197 MHz.

![Brightness and polarisation change of every leakage table](../figures/quiet2014/aug27_dd/leaksurvey/overview.svg)

![Leakage test: ratio per map with each table](../figures/quiet2014/aug27_dd/leaktest/leakage_test.svg)

![Ratio of the two channels after each step](../figures/quiet2014/aug27_dd/nb/pair_ratio_by_step.svg)

![Pair ratio, whole map and quiet disk only](../figures/quiet2014/aug27_dd/results/channel_ratio_quiet_vs_all.svg)

**5. The 79.36 MHz disk dims by 25 % during the low-frequency burst. Probably
instrumental**, triggered by the solar burst; not confirmed. 80.64 MHz, 1.28 MHz away,
does not dim.

![79.36 and 80.64 MHz maps and their ratio around the burst](../figures/quiet2014/aug27_dd/results/burst_80MHz.svg)

**6. Maps at 178–216 MHz smoother after the 04:19:55 burst. Probably instrumental**
(processing after the burst); not confirmed. Only in the 3 bands where the burst was
brightest, from the burst on.

![Fine structure and disk level, every band](../figures/quiet2014/aug27_dd/results/fine_structure_all_bands.svg)

**7. 178/179 MHz ratio 1.05–1.17 over the whole map. Solar** (the noise storm): on the
quiet disk it is 1.00–1.05, inside the range (figure of finding 4, right panel, 178 MHz).

**8. 132 MHz: cross-hand phase not smooth, circular polarisation turned into linear.
Instrumental.** The Cen A bandpass jumps at the last fine channel; Q/U follow V.

![Cen A bandpass per tile and fine channel](../figures/quiet2014/aug27_dd/pipeline/20_pc_bcal.svg)

![Quality checks per band](../figures/quiet2014/aug27_dd/results/qa_verdicts.svg)

**9. 97/99 MHz: circular polarisation turned into linear on the noise storm.
Instrumental.** Q/U follow V at 20–27° (limit 20°), and 98.56 MHz has no leakage table.

![Quality-check values per map](../figures/quiet2014/aug27_dd/results/qa_values.svg)

## 1. Which channel pairs were imaged

The observation has 24 coarse channels, processed as 12 pairs. All 12 are imaged now.

![Pipeline state of the 12 pairs](../figures/quiet2014/aug27_dd/results/bands_imaged.svg)

On 21 Dec the three lowest pairs (79–99 MHz) stopped in P-AIRCARS's imaging set-up with
`IndexError` in `calc_uvtaper` (`paircars/utils/imaging.py`). That function sorts the
baselines by length into bins 1.22 / (Sun diameter) wavelengths wide and sets the taper
at the first bin with fewer than 1 % of the fullest one. Below 100 MHz the Sun is large,
so there are only 5–6 wide bins and none is that empty:

![uv histograms per pair: below 100 MHz no bin falls below 1 %](../figures/quiet2014/aug27_dd/results/uvtaper_low_bands.svg)

**Software.** Patch on our calculon copy of P-AIRCARS (`48a858694`, not sent upstream):
when no bin is below 1 %, the coverage is dense out to the longest baseline, and the taper
edge is the longest baseline (no extra taper). The rerun on 29 Dec reused the 21 Dec
self-calibration tables and imaged all three pairs.

## 2. Activity during the scan (solar)

![GOES and MWA dynamic spectrum](../figures/quiet2014/aug27_dd/pipeline/01_goes_dynspec.svg)

GOES is at C level and falling after a C5 event at 03:50. The MWA light curves show
bursts at 04:18:30 (below 100 MHz) and 04:19:55–04:20:05 (150–250 MHz). **Solar.**

## 3. Calibration on Cen A

![Cen A bandpass per tile and fine channel](../figures/quiet2014/aug27_dd/pipeline/20_pc_bcal.svg)

The Cen A bandpass is smooth across the fine channels in all pairs except 132.5 MHz,
where the last fine channel jumps to about twice the others on many tiles.
**Instrumental.**

![Cen A imaged with its own solutions](../figures/quiet2014/aug27_dd/pipeline/21_pc_selfcheck.svg)

Cen A imaged with its own solutions is clean in all bands.

## 4. Self-calibration on the Sun

![Self-calibration gains per tile](../figures/quiet2014/aug27_dd/pipeline/22_pc_gcal.svg)

Below 150 MHz the gains stay near 1. From 160 MHz up their amplitudes scatter between
0.4 and 1.1; at 196 and 217 MHz whole groups sit low. At 216/217 MHz the step-by-step rerun
(section 10) shows these gains treat both channels alike; they are not the cause of the
217 MHz deficit.

![Self-calibration at 216/217 MHz: flux, gains, bandpass](../figures/quiet2014/aug27_dd/nb/16_selfcal_rounds_flux_gains.svg)

## 5. The maps

![All 24 channels, mean of the scan](../figures/quiet2014/aug27_dd/results/maps_all_channels.svg)

- A quiet disk in every channel, 0.6–1.1 MK.
- The compact source at the west limb in every channel (**solar**).
- From 216 MHz up a brighter patch (about 1.4 MK) north of the disk centre.

![East-west cuts](../figures/quiet2014/aug27_dd/results/equator_cuts.svg)

![Disk and compact source per channel](../figures/quiet2014/aug27_dd/results/disk_and_source_brightness.svg)

- The disk median is 0.6–1.0 MK in every channel, inside the quiet-Sun range.
- The compact source rises from 2.5 MK at 79 MHz to 17 MK at 217 MHz.
- The disk is wider than the optical Sun, most at the lowest frequencies.

## 6. Changes over the scan

![Compact source and disk over time](../figures/quiet2014/aug27_dd/results/brightness_over_time.svg)

- The compact source changes from map to map in every band, with the burst spikes
  (**solar**).
- The disk is steady except at 79 MHz, where it dips from 0.8 to 0.6 MK at
  04:18:30–04:19:20, while the compact source flares (section 8):

![79.36 and 80.64 MHz around the burst](../figures/quiet2014/aug27_dd/results/burst_80MHz.svg)

![Fine structure and disk level, every band](../figures/quiet2014/aug27_dd/results/fine_structure_all_bands.svg)

At the 04:19:55 burst the fine structure jumps in 160–217 MHz (**solar**). After it, the
maps at 178, 196 and 216 MHz keep only about 60 % of their earlier fine structure until
the end; the other bands do not change. The quiet corona does not smooth its whole disk
within 20 s in three bands only, so this is probably the processing reacting to the
burst. Not confirmed; the self-calibration per time is not checked yet.

![The 28 maps at 216.31 MHz](../figures/quiet2014/aug27_dd/results/frames_216MHz.svg)

![The 28 maps at 217.59 MHz](../figures/quiet2014/aug27_dd/results/frames_217MHz.svg)

![Fine structure, 216/217 MHz](../figures/quiet2014/aug27_dd/results/fine_structure_over_time.svg)

## 7. The ratio of the two channels of each pair

The two channels of a pair are 1.28 MHz apart. The quiet Sun cannot change much over
that, so the ratio is known from the frequencies (0.95–1.07, green band). A burst or
noise storm can.

![Pair ratio: whole map and quiet disk only](../figures/quiet2014/aug27_dd/results/channel_ratio_quiet_vs_all.svg)

- **Whole map (left):** the noise-storm source moves the ratio: 178/179 MHz up to 1.08,
  196/197 MHz down to 0.89 in the burst map. **Solar.**
- **Quiet disk only (right):** each map is cut at its disk level first, so the compact
  source adds almost nothing. All pairs are in range except:
  - **216/217 MHz: 0.82–0.87 in all 28 maps.** A scale on one channel. **Instrumental**:
    the leakage correction makes it (section 10):

    ![Ratio after each step](../figures/quiet2014/aug27_dd/nb/pair_ratio_by_step.svg)

    It rises slowly over the scan and has no step at the burst. (Before the clipping I
    reported a drop after the burst; that came from the noise storm.)
  - **79/81 MHz: up to 1.27 at 04:17:55–04:19:05**, during the low-frequency burst
    (section 8):

    ![79.36 and 80.64 MHz around the burst](../figures/quiet2014/aug27_dd/results/burst_80MHz.svg)

![Ratio map and spectrum](../figures/quiet2014/aug27_dd/results/channel_ratio.svg)

The ratio map 217.59 / 216.31 MHz is below 1 over the whole disk.

![Receiver gains per coarse channel, Sun and Cen A](../figures/quiet2014/aug27_dd/results/receiver_gains_sun_cenA.svg)

**Ruled out** for 216/217 MHz: the receiver's digital gains per coarse channel. They are
the same for the Sun and Cen A, so they cannot change the calibration transfer.

## 8. 79/81 MHz during the low-frequency burst

![79.36 and 80.64 MHz maps and their ratio around the burst](../figures/quiet2014/aug27_dd/results/burst_80MHz.svg)

From 04:17:55 to 04:19:05 the west-limb source flares (4–5 MK) in both channels. At the
same time the whole disk at 79.36 MHz dims from about 1.0 to 0.7 MK, while at 80.64 MHz it
does not; the ratio map is high over the whole disk. A burst brightens; it does not dim
the quiet disk in one channel only. So the source flare is **solar**, and the disk dimming
is probably the calibration of 79.36 MHz reacting to it. Not confirmed.

## 9. Quality tests

**On 1 January 2027 a test of the leakage table was added** (section 10) and the check ran again.
The pairs 178/179 and 196/197 MHz now fail because of it, and 132/133 and 216/218 MHz have it as
one more reason. Six pairs pass: 88/90, 108/109, 119/120, 145/146, 160/161 and 239/241 MHz. The
maps did not change; the affected ones carry a red label.

![All 24 channels; red label: leakage table suspicious](../figures/quiet2014/aug27_dd/leaksurvey/maps_labelled_aug27.png)

The tests ran again on 29 December with the burst-aware checks:

- peak brightness measured on the disk, the centre found after clipping the compact
  source, circular polarisation judged as the disk median (no failure from a solar
  source);
- the pair flux ratio and the pair correlation judged on maps clipped at the disk level
  (a burst or noise storm cannot fail them; a channel scale still does);
- a rerun that reused earlier self-calibration tables passes the "self-calibration
  finished" check.

Checks that need the work folder, deleted at the clean-up, are skipped (grey).

The result of 29 December, before the leakage table test:

![QA checks per band, before and after](../figures/quiet2014/aug27_dd/results/qa_verdicts.svg)

![QA values per map](../figures/quiet2014/aug27_dd/results/qa_values.svg)

| Band (MHz) | Verdict | What fails | Solar or instrumental |
|---|---|---|---|
| 88, 108, 119, 145, 160, 239 | ok | (warnings only) | |
| 178, 196 | poor | leakage table: the noise storm's circular polarisation is not reliable at 177.92, 195.84 and 197.12 MHz (section 10) | instrumental |
| 79/81 | poor | pair flux ratio 1.15–1.27 in the 7 maps 04:18:15–04:19:15, on the quiet disk (section 8) | probably instrumental, triggered by the solar burst; not confirmed |
| 97/99 | poor | circular polarisation turned into linear on the noise storm (20–27°, 6 maps); no leakage table for 98.56 MHz | instrumental |
| 132 | poor | cross-hand phase not smooth; circular polarisation turned into linear on the noise storm; one map with low dynamic range; leakage solution not converged; leakage table makes 133.12 MHz 16 % brighter | instrumental |
| 216/217 | poor | pair flux ratio 0.82–0.87 (28 maps); circular turned into linear (12 maps); leakage table of 217.60 MHz: circular polarisation not reliable | instrumental |

At 132 MHz the failing cross-hand phase, the jump in the bandpass's last fine channel
(section 3) and the polarisation conversion point to the same calibration step. Not
confirmed.

![Cen A bandpass per tile and fine channel](../figures/quiet2014/aug27_dd/pipeline/20_pc_bcal.svg)

## 10. Step by step through the calibration at 216/217 MHz

To find where 217.59 MHz loses its flux, P-AIRCARS was rerun on this pair alone with
every intermediate file kept, and a notebook redid each step and measured both channels
after it (`walkthrough/paircars_walkthrough_aug27.py`, run on calculon on 29 Dec 2026).
The notebook reproduces the pipeline: same bandpass, same Sun flux after Cen A (within
0.6 %), same final image (within 2 %).

![Ratio of the two channels after each step](../figures/quiet2014/aug27_dd/nb/pair_ratio_by_step.svg)

| Step | 216.31 MHz | 217.60 MHz | Ratio |
|---|---|---|---|
| Sun after Cen A calibration (baselines 10–100 m) | 44.0 kJy | 44.6 kJy | 1.01 |
| after intensity self-calibration (4-min image) | 49.6 kJy | 51.5 kJy | 1.04 |
| after polarisation self-calibration, round 0 (baselines 10–100 m, XX) | 30.7 kJy | 32.8 kJy | 1.07 |
| final image, **without** the leakage correction | 47.3 kJy | 47.0 kJy | **0.99** |
| final image, **with** the leakage correction (as the pipeline) | 42.3 kJy | 38.0 kJy | **0.90** |
| final image, corrected for the primary beam | 112.7 kJy | 101.1 kJy | 0.90 |

(Fluxes within 2 solar radii, noise storm included; the quiet-disk ratio of the scan maps
in section 7 is 0.82–0.87.)

![Pair ratio, whole map and quiet disk only](../figures/quiet2014/aug27_dd/results/channel_ratio_quiet_vs_all.svg)

**Result: the leakage correction makes the deficit. Instrumental.** Up to and including
both self-calibrations, the two channels agree within ±5 %. The leakage correction (the
polarisation table that removes I leaking into Q, U and V) takes 10 % at 216.31 MHz
and 19 % at 217.60 MHz. Without it the channels agree to 0.6 %.

![Final image with and without the leakage correction](../figures/quiet2014/aug27_dd/nb/20_final_image_with_without_leakage.svg)

The images look the same with and without it: noise-storm source at the west limb, the
same disk. Only the level changes.

![The leakage table](../figures/quiet2014/aug27_dd/nb/18_leakage_table_gains.svg)

The leakage table at 217.60 MHz is not like the one at 216.31 MHz. Its cross terms are
four times larger (median 0.127 against 0.033), and applying it scales YY by 0.90
against 0.95. The fit is weak: the leakage of I into Q is 14 ± 35 % at 217.60 MHz,
the uncertainty larger than the value.

![Polarisation self-calibration, round 0](../figures/quiet2014/aug27_dd/nb/17_polarisation_round0_maps.svg)

After the leakage correction, Q at 217.60 MHz still has a ring around the noise-storm
source (peak 182 Jy/beam, 70 at 216.31 MHz). The leakage is not removed cleanly there.
This fits the quality test that finds circular polarisation turned into linear in 12
maps of this pair (section 9):

![Quality-check values per map](../figures/quiet2014/aug27_dd/results/qa_values.svg)

![Polarisation self-calibration, every round](../figures/quiet2014/aug27_dd/nb/19_polarisation_rounds_flux_leakage.svg)

Over the polarisation rounds both channels lose flux (51 → 44 kJy and 50 → 41 kJy);
217.60 MHz falls further in the last two rounds. The leakage into Q found in rounds 1–3
is 10 % at 216.31 MHz and 5 % at 217.60 MHz.

### Test: the same leakage table for both channels

Run on 30 Dec 2026 (`scripts/calculon/deepdive/aug27_leakage_test.py`). The data after
self-calibration, without leakage correction, imaged as the pipeline does (28 maps of
10 s), with each channel's own table, and with one table for both.

![Leakage test: ratio per map, flux per channel, maps of one frame](../figures/quiet2014/aug27_dd/leaktest/leakage_test.svg)

| Leakage correction | 216.31 MHz | 217.60 MHz | Ratio, quiet disk | Ratio, whole Sun |
|---|---|---|---|---|
| none | 42.4 kJy | 40.2 kJy | 0.95 | 0.98 |
| each channel its own table (as the pipeline) | 38.1 kJy | 32.7 kJy | **0.86** | 0.89 |
| both with the table of 216.31 MHz | 38.1 kJy | 36.1 kJy | 0.96 | 0.99 |
| both with the table of 217.60 MHz | 34.6 kJy | 32.7 kJy | 0.96 | 0.98 |

(Quiet-disk flux, median of the 28 maps.)

- **The deficit comes from the 217.60 MHz table itself. Instrumental.** With one table
  for both channels, either one, the ratio is the same as without any correction. The
  217.60 MHz table takes 9–10 % more flux than the 216.31 MHz table from whichever channel
  it is applied to.
- **Both tables lower Stokes I:** by 10 % (216.31 MHz table) and 19 % (217.60 MHz table)
  against no correction. A leakage correction should move flux between Stokes parameters,
  not remove 10–19 % of the quiet Sun. Why it does is not confirmed.
- **The maps keep their shape** in all four cases: the same disk, the same noise storm.
- **The dip of the ratio to 0.87–0.88 at 04:19:55** is in every case, so the leakage
  correction does not make it. The burst at that time is **solar** and kept. The dip itself
  is probably **instrumental**: the disk flux falls in both channels (figure below), while a
  burst adds light. Not confirmed.
- Outside the burst map, the quiet-disk ratio without the correction is 0.92–0.98, at or just below the lower
  edge of the quiet-Sun range. The small remainder is not explained yet.

### Possible fixes

![What each fix would do to the brightness](../figures/quiet2014/aug27_dd/leaktest/fix_options.svg)

- **One table for both channels** (blue) repairs the ratio, but the brightness stays 10 % low.
- **No leakage correction on the brightness** (green) repairs both.
- **Own table, brightness scale restored** (orange): the correction stays, and each channel is
  multiplied by one number for the whole scan (1.11 and 1.22) that gives back the whole-Sun
  flux from before it. Repairs both. Here calculated from the measured fluxes; the trial below ran it.

### Trial: leakage correction with the brightness restored

Run on 31 Dec 2026 on copies of the data of this day and of 17 September 2014
(`scripts/calculon/deepdive/leakage_scale_trial.py`). Each channel's own leakage table,
with one factor in it for the whole scan, then the pipeline's imaging in I, Q, U, V and its
primary-beam correction. The factor is the whole-Sun flux without the table divided by the
flux with it.

![Flux of the quiet disk and ratio of the channels, both days](../figures/quiet2014/aug27_dd/leakscale/flux_ratio.svg)

| Day, channel | Factor | Quiet disk without the table | with it, as now | trial |
|---|---|---|---|---|
| 27 Aug, 216.31 MHz | 1.12 | 42.4 kJy | 38.0 kJy | 42.5 kJy |
| 27 Aug, 217.60 MHz | 1.23 | 40.2 kJy | 32.5 kJy | 40.3 kJy |
| 17 Sep, 177.91 MHz | 0.49 | 38.1 kJy | 78.0 kJy | 38.3 kJy |
| 17 Sep, 179.20 MHz | 0.31 | 35.4 kJy | 115.8 kJy | 35.4 kJy |

**The brightness is repaired on both days.** The channel ratio goes from 0.86 to 0.95
(27 August) and from 1.48 to 0.92 (17 September), the same as without the table. The burst
and the noise storm stay.

![27 August 2014: brightness without the table, as now, and in the trial](../figures/quiet2014/aug27_dd/leakscale/aug27_brightness.svg)

![17 September 2014: brightness without the table, as now, and in the trial](../figures/quiet2014/aug27_dd/leakscale/sep17_brightness.svg)

**The polarisation is not repaired. Instrumental.** The factor leaves Q/I, U/I and V/I as
they are now, and two of the four tables are wrong there:

![27 August 2014: polarisation without the table, as now, and in the trial](../figures/quiet2014/aug27_dd/leakscale/aug27_polarisation.svg)

- **217.60 MHz, 27 August:** the noise storm at the west limb has V/I = +24 % without the
  table and 0 % with it. At 216.31 MHz it is +25 % and +20 %. The table removes a solar signal.
- **179.20 MHz, 17 September:** the table gives the quiet disk V/I = −8 %; at 177.91 MHz
  it is 0 %. Without the table it is +2 % and +5 %.
- The noise storm of 17 September has opposite circular polarisation in the two channels
  (+40 % and −56 %) already without the table, so there an earlier step is wrong too.

![17 September 2014: polarisation without the table, as now, and in the trial](../figures/quiet2014/aug27_dd/leakscale/sep17_polarisation.svg)

(The maps without the table also lack the later correction in the image, so their Q/I of
15–24 % is expected.)

**Limits of the trial.**

- It restores the brightness from before the leakage step. Whether that is the true
  brightness is not tested. On 17 September the disk is then 0.4 MK, against 0.8 MK on 27 August.
- The factor can also be taken from the visibilities, without extra images: 1.10, 1.20,
  0.49 and 0.28. That is up to 7 % off, too much for a comparison of channels.

### Test: the 216.31 MHz table for both channels, brightness restored

Run on 31 Dec 2026 on copies (`leakage_scale_trial.py` with a table channel). Control: the
217.60 MHz table on 216.31 MHz.

![Brightness and polarisation with each leakage table](../figures/quiet2014/aug27_dd/leakscale/shared_table_maps.svg)

![Circular polarisation of the noise storm and channel ratio over time](../figures/quiet2014/aug27_dd/leakscale/shared_table_time.svg)

| Data | Table | Noise storm V/I | Noise storm Q/I | Quiet disk V/I |
|---|---|---|---|---|
| 216.31 MHz | none | +25 % | +10 % | −2 % |
| 216.31 MHz | its own | +20 % | +1 % | −1 % |
| 216.31 MHz | of 217.60 MHz | 0 % | +8 % | −3 % |
| 217.60 MHz | none | +24 % | +1 % | −2 % |
| 217.60 MHz | its own | 0 % | −1 % | −2 % |
| 217.60 MHz | of 216.31 MHz | +18 % | −7 % | −1 % |

(Mean of the 28 maps, corrected for the primary beam. Disk: median inside 0.8 solar radii.)

- **The 217.60 MHz table is the wrong one. Instrumental.** It takes the noise storm's circular
  polarisation away in both channels, at all times. The 216.31 MHz table keeps it in both.
- **With the 216.31 MHz table and the brightness restored, both channels agree:** noise storm
  V/I +20 % and +18 %, disk ratio 0.95, and the same rise of V/I during the scan and at the burst.
  That rise is **solar**: it is in both channels, with and without a table.
- **Not repaired at 217.60 MHz:** the patches in Q/I on the disk are there with every table and
  without one, so they come from an earlier step or from noise (not confirmed). The noise storm
  has Q/I = −7 %.
- The true V/I of the noise storm is not known. Without a table it is 4–6 points higher than with
  the good one.
- The wrong table brings the noise storm's V/I to zero on average. The fit may have treated the
  noise storm as unpolarised; **not confirmed**.

### The same on 17 September 2014

The same happened on 17 September 2014 at 177.91/179.20 MHz, in the other direction
(there the leakage table made one channel 1.5 times brighter). So this is a pattern of
the leakage step, not of this day. The 17 September result, ratio after each step:

![17 September 2014: ratio of the two channels after each step](../figures/quiet2014/sep17_wt/nb/B9_1.svg)

and its final images with and without the leakage correction:

![17 September 2014: final images with and without the leakage correction](../figures/quiet2014/sep17_wt/nb/B8_6_1.svg)

Why the fit goes wrong at 217.60 MHz is **not confirmed**. Possible: the leakage is fitted
on a source that is itself varying and partly polarised (the noise storm), and the fit has
too little signal (uncertainties above the values). 

### All processed days: how often is a leakage table wrong?

Run on 1 Jan 2027 (`scripts/calculon/deepdive/leakage_survey.py`, `leakage_gains_dump.py`,
`leakage_survey_figs.py`; reads only). The 169 leakage tables of the eight quiet-Sun days
processed in channel pairs, with the finished maps. From each table: how much it changes the
brightness, and how much circular polarisation it adds or removes.

![Brightness and polarisation change of every leakage table](../figures/quiet2014/aug27_dd/leaksurvey/overview.svg)

- **34 of 169 tables are suspicious:** 27 change the brightness by more than 15 %, 12 shift V/I by
  10 points or more (5 do both). Ten change the brightness 1.9 to 9 times.
- **They are on the days with a strongly polarised source:** 28 of 80 tables on 27 August,
  17 September, 15 October and 26 March (brightest source up to 20–80 % polarised), 6 of 89 on
  the other four days, and there never more than 1.24 times.
- That fits a fit disturbed by a polarised source, but it is **not confirmed**: on 17 September
  the source is most polarised at 216–241 MHz (78–80 %), and there the brightness is unchanged.

**The tables make most of the brightness difference between the two channels. Instrumental.**

![Channel ratio from the tables against the ratio in the maps](../figures/quiet2014/aug27_dd/leaksurvey/ratio_table_vs_maps.svg)

For the 78 pairs with two tables, the ratio calculated from the tables alone follows the ratio in
the maps (correlation 0.86). Dividing it out halves the typical scatter, from 4 % to 2 %, and
leaves 10 pairs outside 0.95–1.07 instead of 17.

![Brightness over frequency, as now and without the table's factor](../figures/quiet2014/aug27_dd/leaksurvey/spectra.svg)

The maps of the worst pairs, as they are now and divided by the table's factor:

![Maps of the pairs with the largest change](../figures/quiet2014/aug27_dd/leaksurvey/maps_brightness.svg)

Not everything is the table. On 26 March at 97/99 MHz the disk is then far too faint, on
17 September a jump remains at 160/161 MHz, and on 15 October the 120.32 MHz map is almost empty
and has no table. There an earlier step is wrong too.

**On 27 August three more channels lose the noise storm's circular polarisation. Instrumental.**

![27 August: noise storm polarisation at 178 to 241 MHz](../figures/quiet2014/aug27_dd/leaksurvey/maps_polarisation.svg)

At 177.92, 195.84 and 197.12 MHz the tables shift V/I by 12–16 points and the noise storm has
−2 to +3 %; at 179.20, 239.36 and 240.64 MHz they shift it by 3–6 points and it has +11 to +12 %.
At 196/197 MHz **both** channels are wrong in the same way, so comparing the two channels does not
find it, and one table for both would not repair it.

**How the pipeline can tell.** Its own check does not see it: for the tables of 26 March at
97–109 MHz and 17 September at 160/161 MHz it reports a remaining leakage below 1 %. The table
itself shows it:

| Table of one of the channels | Pairs | Ratio in the maps outside 0.95–1.07 | V/I of the two channels differs by more than 5 points |
|---|---|---|---|
| changes brightness > 15 % or V/I ≥ 10 points | 20 | 12 | 9 |
| changes less | 58 | 5 | 2 |

**Limits.**

- The factor is the median over all baselines. It reproduces the four changes measured by imaging
  within 11 % (0.97, 0.91, 1.93, 3.33 against 0.90, 0.82, 2.05, 3.27). So the small changes, such as
  the +10 % of most tables on 8 December, are not certain.
- The mean over baselines was tried first and is wrong: a few tiles with values near zero dominate it.
- "Divided by the factor" is calculated, not imaged again.
- The limits of 15 % and 10 points were chosen on these days and not tested on others.

**The test is now part of the quality check (1 Jan 2027).** It fails a channel whose table changes
the brightness by more than 15 % or V/I by more than 10 points. It reads only the table, never the
Sun in the map, so a burst or a noise storm cannot fail it by being bright. The map stays as it is
and gets a red label "instrumental". All eight days were checked again with it:

![Quality check of the eight days, before and now](../figures/quiet2014/aug27_dd/leaksurvey/qa_eight_days.svg)

- **The same 34 of 169 tables are found**, in 24 of the 96 channel pairs.
- **24 pairs pass, as before, but not the same ones.** Three no longer pass: 178/179 and
  196/197 MHz on 27 August and 79/81 MHz on 1 December. Three on 8 December now pass (119/120,
  160/161, 178/179 MHz): their old results came from checks since corrected.
- **Most marked pairs already failed another test.** New is the reason, and that it is instrumental.
- Tests that need files deleted at the clean-up could not run again; their earlier result is kept.

17 September, where the tables change the brightness most visibly:

![17 September 2014, all channels; red label: leakage table suspicious](../figures/quiet2014/aug27_dd/leaksurvey/maps_labelled_sep17.png)

### The steps before, all fine

![Intensity self-calibration, rounds 0–9](../figures/quiet2014/aug27_dd/nb/15_selfcal_rounds_images.svg)

![Self-calibration: flux, gains, bandpass](../figures/quiet2014/aug27_dd/nb/16_selfcal_rounds_flux_gains.svg)

Both channels lose about 18 % when amplitude solving starts (round 4 → 5), together:
217.60 MHz stays 2–4 % above 216.31 MHz. Gains and bandpass of the last round are smooth
and alike. Not the cause.

![Sun after the Cen A tables](../figures/quiet2014/aug27_dd/nb/13_sun_after_cenA_tables.svg)

![Start model of self-calibration](../figures/quiet2014/aug27_dd/nb/14_selfcal_start_model.svg)

After the Cen A tables the Sun has 44.0 and 44.6 kJy on 10–100 m baselines. The Gaussian
disk model that starts self-calibration matches the short baselines in both channels.

![Cen A bandpass, first round](../figures/quiet2014/aug27_dd/nb/09_cenA_bandpass_first_round.svg)

![Cen A bandpass, second round, and cross-hand phase](../figures/quiet2014/aug27_dd/nb/10_cenA_bandpass_second_round_crosshand.svg)

![Bandpass joined and scaled for the attenuation](../figures/quiet2014/aug27_dd/nb/11_bandpass_joined_attenuation.svg)

The bandpass differs by 1 % between the channels. Calibrated Cen A matches its model
within 1 %, except one fine channel next to the flagged centre (217.62 MHz, +4 %). The
gains are scaled by 0.224 for the 13 dB more attenuation on the Sun, the same for both.

![Cen A imaged from the calibrated data](../figures/quiet2014/aug27_dd/nb/12_cenA_image_check.svg)

Cen A: peak 143 / 140 Jy/beam against 144 / 142 in the model; 585 / 583 Jy within 5°.
The flux scale from Cen A is right in both channels.

![Cen A data kept](../figures/quiet2014/aug27_dd/nb/06_cenA_data_kept.svg)

![Cen A flagging](../figures/quiet2014/aug27_dd/nb/07_cenA_flagging.svg)

![Cen A sky model](../figures/quiet2014/aug27_dd/nb/08_cenA_sky_model.svg)

98 s of Cen A, averaged to 10 s. The 8 broken tiles and baselines below 81 wavelengths
are flagged (30 %, the same in both channels). The sky model is 2.3 times the raw
amplitude in both channels.

### The input data

![Metafits: tiles and header values](../figures/quiet2014/aug27_dd/nb/01_metafits_tiles_and_headers.svg)

![The two measurement sets](../figures/quiet2014/aug27_dd/nb/02_measurement_sets.svg)

![Raw spectra, Sun and Cen A](../figures/quiet2014/aug27_dd/nb/03_raw_spectra_sun_cenA.svg)

![Flags reset before the pipeline](../figures/quiet2014/aug27_dd/nb/05_flag_reset.svg)

![Averaging limits: bandwidth](../figures/quiet2014/aug27_dd/nb/04a_averaging_limits_bandwidth.svg)

![Averaging limits: time](../figures/quiet2014/aug27_dd/nb/04b_averaging_limits_time.svg)

![Quack flags](../figures/quiet2014/aug27_dd/nb/04c_quack_flags.svg)

The same 8 broken tiles in both observations; the Sun at 14 dB attenuation, Cen A at
1 dB. The raw spectra are smooth: 217.60 MHz is 2 % below 216.31 MHz on the Sun and 3 %
on Cen A, the receiver's band shape, which the bandpass removes.

## Interference flagging (29 December)

Three of the twelve pairs (69-70, 76-77, 103-104) have narrowband interference (instrumental).
Rerun with it flagged, the storm keeps its light curve and V/I; levels move by −2 to +12 %
(97.28 MHz 3.12 → 3.49 MK). Since 29 December 2026 production flags it. Figure made
29 December 2026, grey production, red flagged; details in the 12 July deep dive.

![](../figures/quiet2014/jul12_deepdive/rfiflag_prod_1093148224.svg)

## Open

- Why the 217.60 MHz leakage table takes 9–10 % more flux, and why both tables lower
  Stokes I by 10–19 % (section 10).
- Why the tables of 177.92, 195.84, 197.12 and 217.60 MHz remove the noise storm's circular
  polarisation (section 10). A test that recognises such tables is in the quality check since 1 Jan 2027;
  the tables themselves are not repaired.
- The Q/I patches on the disk at 217.60 MHz, with every table (section 10).
- Why the maps of 178–216 MHz become smoother after the 04:19:55 burst.
- Why the 79.36 MHz disk dims during the low-frequency burst.
- 132 MHz: the bandpass's last fine channel, the cross-hand phase and the polarisation
  conversion.
