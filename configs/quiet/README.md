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
