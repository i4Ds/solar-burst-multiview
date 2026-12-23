# Proposal: an archive of the quiet-Sun maps as FITS

Status: proposal, 23 December 2026. Nothing written yet.

## What P-AIRCARS writes now

- One FITS per 10 s frame and per coarse channel:
  `final_hpcs/time_<t>_freq_<MHz>_pol_IQUV_pbcor_HPC.fits`.
- Each file holds the four Stokes parameters for one channel and one frame
  (axes x, y, frequency, Stokes), in Jy/beam, helioprojective, beam-corrected.
- The header has the beam, statistics, and leakage values. It has no HISTORY and
  none of the calibration or imaging parameters.
- The pixel size changes with frequency: 87″ at 79 MHz (290 × 290 pixels), 29″ at
  239 MHz (878 × 878). Putting all channels in one cube would mean regridding the data.
- One day: 24 channels × about 28 frames = about 670 files, spread over 12 run folders
  that the pipeline cleans up.

## Proposal

### 1. One file per channel and day: x, y, Stokes, time

```
<root>/v<version>/<YYYY>/<MM>/<DD>/<obsid>/
    mwa_qs_<YYYYMMDD>_<obsid>_<MHz>MHz_v<version>.fits     (one per coarse channel, 24)
    mwa_qs_<YYYYMMDD>_<obsid>_v<version>.json              (day summary: tests, versions)
<root>/catalogue.csv                                       (one row per file, all versions)
```

Each FITS file contains:

| HDU | content |
|---|---|
| primary | 4D cube: x, y, Stokes (I, Q, U, V; the standard `STOKES` axis 1–4), time (one plane per 10 s frame). Brightness temperature in K, Rayleigh–Jeans with each frame's beam. Helioprojective WCS, solar north up. |
| `MEAN` | 3D: x, y, Stokes, the mean over the scan (the map the gallery shows) |
| `FRAMES` | table, one row per frame: start, end, beam (major, minor, angle), factor from Jy/beam to K, peak, noise, the P-AIRCARS statistics and leakage values |
| `TESTS` | table: every test (D, C, S, I) for this channel: value, limit, result, and the verdict (ok or poor) with reasons |
| `PARAMS` | table of every parameter used (below), one row per parameter: name, value, where it came from |

Notes on the choices:

- **K rather than Jy/beam.** The beam changes from frame to frame, so a cube in
  Jy/beam cannot be compared across frames without the beam table. Converting
  to K per frame makes it comparable. The table keeps the factor, so Jy/beam can be
  recovered exactly.
- **Crop to 3 solar radii.** The P-AIRCARS images cover about 7°. Cropping to
  ±2,900″ keeps the Sun and its corona and makes a channel 10–70 MB instead of 40–350 MB.
  That is about 0.5–1 GB per day, and 150–300 GB for the 305 days of the catalogue.
- **Poor channels are archived too,** with the verdict in the header (`QS_VERD = 'poor'`)
  and the reasons in `TESTS`. Applications can choose.

### 2. Every parameter in the file

The `PARAMS` table and the primary header hold:

- **data:** ASVO job, conversion settings (0.5 s / 40 kHz, AOFlagger off, edge flags),
  the Birli version and command from the MS HISTORY, time range used;
- **calibrator:** obsid, source, time difference, sky model, the calibration tables used,
  and the cross-hand phase fit (F23) if it was applied;
- **P-AIRCARS:** version (git tag and commit, with our patches), the full command
  line and every option as run (self-calibration rounds, Briggs weighting, uv range,
  time and frequency resolution, beam correction);
- **recipe:** `configs/quiet/recipe.yaml` as a whole, its version and hash;
- **fix library:** the entries applied to this channel;
- **code:** the git commit of this repository and the archive script;
- **conversion to K:** the formula and constants.

The header gets the parameters that applications filter on (obsid, date, frequency,
calibrator, product version, verdict). Everything else goes in `PARAMS`, so that the
header stays readable.

### 3. Versions

- The product version is the recipe version (`recipe.yaml` `version`, now 2). Every
  change that affects the maps already needs a new recipe version. A change that only
  adds metadata gets a minor number (2.1).
- A new version goes into a new `v<version>/` tree. Older versions stay until we delete
  them on purpose. `catalogue.csv` marks the current version of each day.
- Each file records its version in the file name, in the header (`QS_VERS`, `QS_HASH`),
  and in `PARAMS`.
- The file is never changed after writing; a fix makes a new version.

### 4. When it is written

- A new stage `archive` after the tests of a day and before cleanup, so the 10 s frames
  are still there. It writes the 24 files, the summary, and the catalogue row.
- Catch-up: the test days already run (12 Jul, 27 Aug, 17 Sep, 15 Oct 2014; 26 Mar, 1 Dec,
  8 Dec 2015) from the frames still on calculon. Their parameters come from the run
  folders and logs (P-AIRCARS options, logs, `provenance.json`).

### 5. Where

To decide:

- NAS (`/mnt/nas05/data02/MWA_data/...`): shared, readable from other
  machines. Writing needs a job on calculon with the NAS mounted.
- Own folder on calculon `/scratch` (`/scratch/andre_csillaghy/qs-archive/`): fast,
  but only on calculon.
