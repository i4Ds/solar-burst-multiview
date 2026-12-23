# Quiet-Sun selection 2013-2015 (12 Nov 2026)

`quiet_noon_2013_2015.csv`: one Sun observation per day, the one closest to local solar
noon (hour angle `ha_h`, hours), from André's list `data/G0002_2013_2015_good_only.xlsx`
(G0002, Phase I, quality Good; 976 Sun observations on 351 days). Only observations with
archived data and not flagged deleted: 305 days (2013: 42, 2014: 95, 2015: 168).
`sun_alt`: Sun elevation at mid-observation at the MWA (astropy).

Calibrator (`cal_*`, re-picked 3 Dec 2026): the archived calibrator observation nearest
in time whose `channel_numbers_csv` equals the Sun observation's. Candidates are the
union of (a) MWA TAP `mwa.observation` scans with `calibration='True'`, any project, and
(b) the `calibrator` rows of André's xlsx (G0002). (b) is needed because many G0002
calibrator scans are not flagged `calibration` in TAP; the first pick used (a) only and
missed them (e.g. 12 July 2014 got PicA at +1077 h instead of Vir A at +5.4 h). Each
candidate needs `total_archived_data_bytes > 0`, not deleted, mode HW_LFILES.
`cal_dt_h` = calibrator minus Sun start, hours; `cal_GB` = archived bytes / 1e9.
`cal_name` is the key in `recipe.yaml` `calibrators:` (obsname suffixes such as
`_121`, `_picket` dropped; `PKS2356-61` → `PKS2356`). `cal_note`: only where useful.

Within `calibrators.max_dt_h` (24 h) for 259 days (was 238): 2014: 91, 2015: 168.
None for the 42 days of 2013 (no same-channel calibrator within 24 h). 40 rows changed,
all to G0002 scans from (b). New source, added to `recipe.yaml`: VirA (3 days). 3C392 (= W44, an extended
supernova remnant, ~30') is excluded: its 5 days (30 Oct – 4 Nov 2014) use the
next-nearest calibrator, HydA (−7 to +21 h).
1089174016 (12 July 2014): VirA 1089193288 (+5.4 h); 3C444 1089154616 (−5.4 h) is
equally usable. First plan was an ASVO conversion (10 s, 160 kHz, no_rfi=true, no
AOFlagger). On hold since 12 Nov for the full list: André brings those data on an
external drive. One control, 4 December 2015 (`1133236216` + Cen A `1133236576`),
is requested from ASVO at 0.5 s so that we can run the Figure 4 pipeline before
the drive arrives. See `docs/asvo-request-1133236216.md`.

# Archive rebuild, GOES status, and Phase III 2024-2026 (22 Dec 2026)

Script: `scripts/quiet_noon_catalogue.py` (`fetch`, `goes`, `build`, `check`). It reads the
MWA TAP `mwa.observation` table month by month (cache in `data/quiet/tap/`) and the NOAA
GOES XRS flare summaries (`xrsf-l2-flsum` science files: GOES-15 for 2013-2015, GOES-18
for 2024-2026, in `data/quiet/goes/`). Phase II (2016-2024) is left out.

Sun scans: G0002, obsname `Sun…` (Phase I) or `…_Sun_Ch[…]` (Phase III, e.g.
`Oberoi2025A_Sun_Ch[58,61,...,210,226]`), quality Good, archived, not deleted, mode
HW_LFILES (Phase I) or MWAX_CORRELATOR (Phase III). Triggered flare observations
(`YAMAGAWA_SolarTrigger_…`) are left out. One per day, smallest |hour angle| at
mid-observation (astropy, apparent sidereal time).

Check against `quiet_noon_2013_2015.csv` (`check`):
- The archive has 16,883 such Sun scans in 2013-2015; André's xlsx has 976 of them
  (about 3 per day). So the archive picks a scan closer to noon on 248 of the 305 days
  (median 0.09 h closer, at most 3.9 h), and finds 4 more days. Where both pick the same
  scan, hour angle and elevation agree exactly.
- The 2013-2015 scans are **kept as they are**: the drive and the finished runs use them.
- Calibrator rule on the same 305 scans: same calibrator on all 259 days within 24 h.
  The 14 other differences are 2013 days where both picks are months away.

GOES columns (both files): `goes_n_flares_1h` and `goes_max_class_1h` = flares whose
start-end overlaps the scan ±1 h (a flare without an end record ends at most 2 h after
its peak); `goes_bkg_class` = NOAA background flux at the nearest flare;
`goes_quiet` = no flare of class C1 or above in that window. The rule is ours, chosen
22 Dec 2026; the old site text "GOES-quiet" had no rule behind it in this repo.

`quiet_noon_2013_2015_goes.csv`: the GOES columns for the 305 scans of
`quiet_noon_2013_2015.csv` (same obs_id). 187 days GOES-quiet (2013: 30, 2014: 42,
2015: 115). Of the finished days, 3 and 4 Dec 2015 are quiet; 1 Dec 2015 has a C1.5
flare in the window and 12 July 2014 a C1.9.

`quiet_noon_phase3_2024_2026.csv`: 506 days (2024: 29, from 21 Nov; 2025: 220;
2026: 257), all with the same 24 channels, 0.25 s / 160 kHz, 88-176 s scans of about
48-54 GB. 487 days within 30 min of noon. Calibrator: same rule as Phase I, only named
sources (`Cal_solar_PicA` etc., project D0006, 296 s at 2 s / 10 kHz, about 150-480 GB
raw each; the `Cal_solar_pol_RADec…` fields are not used). Nearest calibrator typically
6.6 h away (4.1-30.8 h); 2 days have none within 24 h. 280 days GOES-quiet; 269 are
quiet, within 30 min of noon and have a calibrator within 24 h (2024: 6, 2025: 98,
2026: 165).

# Radio check of the GOES-quiet days (23 Dec 2026)

`quiet_noon_radio.csv` (script `scripts/quiet_radio_check.py`): radio bursts around each
GOES-quiet noon scan of both lists (plus 40 flare days used to test the method), from two
spectrographs:
- Learmonth (Bureau of Meteorology, 114.1 E, same local noon as the MWA), 25-180 MHz, 3 s,
  one file per day. Used for all years; almost no data for April-November 2026.
- e-Callisto Australia-ASSA, focus codes 62 (15-88 MHz) and 56 (108-377 MHz), 0.5 s
  averaged to 3 s. Only from 2024 on.

Detection: per channel, minus its 5-min running median (split at receiver level jumps);
a pixel is bright above 4 robust sigma; channels bright more than 3 % of the time are
interference and left out. A burst = at least 2 consecutive sweeps (6 s) in which more than
30 % of a band's clean channels are bright, not within 15 s of a receiver dropout.
Columns `lm_*` and `assa_*`: bursts and burst minutes within ±1 h (`_1h`) and within the
scan ±10 min (`_scan`). `radio_quiet_1h`, `radio_quiet_scan`: no burst in any instrument
with data (at least 80 % of the window covered).

The detector alone cannot tell weak bursts from interference (interference reaches
40-70 % of Learmonth's upper band; some weak bursts stay under 20 %). So every flagged
scan was looked at (spectrum ±30 min): `radio_review` = `burst` (20 scans) or `doubtful`
(8: interference or a data gap). `radio_quiet_scan_final` = no burst near the scan after
that check. At the 30 % threshold at least 3 weak real events are missed (12 Feb 2014,
4 May 2014 in Learmonth; 4 Dec 2025 is caught by ASSA).

Result: of 467 GOES-quiet days, 463 have radio data; 20 have a burst within 10 min of
the scan (2013: 2, 2015: 5, 2024: 1, 2025: 10, 2026: 2). GOES-quiet days that are also
within 30 min of noon and have a calibrator within 24 h: 2014-2015 117 → 109 radio-quiet;
2024-2026 269 → 256.
