# Tests on the finished reference days (phase 2)

The 26 tests ([qa-tests.md](qa-tests.md)) were run on P-AIRCARS runs that were
already finished. Nothing was rerun; the tests only read the products. The
quiet-Sun controller does this on calculon by itself: it tests each run listed
under `validate` in `configs/quiet/controller.yaml` once the run has finished,
and again whenever the installed code changes. Results on calculon:
`~/qs/validation/<label>.md` and `.svg`.

| Label | Runs | What they are |
|---|---|---|
| dec1 | 4 pairs, 8 channels | 1 December 2015, Stokes I, one map over the scan, 160 kHz data, older P-AIRCARS |
| dec4_full | 12 pairs, 24 channels, 28 maps of 10 s each | 4 December 2015, the archive recipe (full Stokes, polarisation calibration), 160 kHz data |
| dec4_flagfix | pair 76-77, twice | 4 December 2015, before and after the patch that keeps the calibrator flags (see [qa-validation-dec4.md](qa-validation-dec4.md)) |

![Test values against frequency, with the limits](../figures/qa/validation_dec1_dec4.svg)

*Test values against frequency, 4 December (circles, one per 10 s map) and
1 December (squares). Dashed: warning limit; solid: failure limit. Marker
colour: green pass, yellow warning, red failure.*

## What the tests found

**98.56 MHz too bright on 4 December, in the 24-channel run.** In every one of
the 28 maps of pair 76-77, 98.56 MHz has 1.33 times the flux of 97.28 MHz
(I05; expected 1.00–1.01 from the frequencies). The calibrator bandpass of
98.56 MHz has a 188 % step at 98.155 MHz (C05), its cross-hand phase jumps by
71° (C06), and the calibrator data have unflagged interference at 97.8–99.1 MHz
(C03, 80 times the noise). This is the problem found by hand in the walkthrough.
The run did have the patch that keeps the calibrator flags: its log
(`~/mwa/logs/dec4_run24_kf_full.out` on calculon) shows commit `bb30cde59`
loaded at the start (17 Dec 13:32 local time), and `run24_kf.sh` stops if the
patch is missing. But its Cen A copy of pair 76-77 carries no hand flags (see
the script header), so there were no interference flags to keep, and
P-AIRCARS's own flagging does not catch the interference (C03). Keeping flags
is not enough on its own; the interference has to be flagged first.
(Corrected 19 Dec 2026 evening by the daily review: an earlier version of this
paragraph said the run likely used the code from before the patch.) The
separate before/after run with hand flags (dec4_flagfix) shows the patch
working: 1.27 before, 0.99 after.

**The two noisy maps at 131.84 MHz are found.** The first two 10 s maps of
131.84 MHz on 4 December have a dynamic range of 19 and 13 (I03; the other
maps of that channel 460–880) and 29 % and 46 % polarisation leakage (I04). This
is the problem seen by hand in the walkthrough (fix library F12).

**Interference in the calibrator at 145.8 MHz.** C03 finds unflagged
interference at 145.835 and 145.995 MHz in the 4 December calibrator data. The
pair ratio 144.64/145.92 MHz is 1.072–1.077 in all maps, just past the warning
limit (1.072). Whether the interference causes it is not confirmed.

**1 December passes.** Peak brightness temperature 0.9–1.6 MK, flux 1.0–1.3
times a 0.75 MK disk, dynamic range 400–850, pair ratios 1.01–1.02, bandpass
smooth, self-calibration finished in all 8 channels.

## Failures that are expected or known

| Test | Result | Why |
|---|---|---|
| D02 resolution | 0.5 s / 160 kHz in every run | These runs used 160 kHz data; the archive asks for 40 kHz. |
| D04 broken tiles | 14–87 % flagged (dec4_flagfix only; the other runs did not keep the calibrated data) | P-AIRCARS flags a broken tile only where it is the first antenna of a baseline. Patch installed 19 Dec 2026 (`8315e5adf`); these runs are older. |
| I09 image size | 4–10 pixels smaller than requested, in 18 of 24 channels on 4 December and 6 of 8 on 1 December | Known from the walkthrough; cause not confirmed. Does not mark a band poor. |
| I08 map time | 1 December: 03:48:54.5, half a second before the requested start 03:48:55 | One integration (0.5 s). P-AIRCARS starts the map at the integration that contains the start time. |

## Limits to decide

Values from these runs that sat at or just past a warning limit. André set
the new values on 19 December 2026 (`configs/qa/limits.yaml`).

| Limit | Before | Seen | Set to |
|---|---|---|---|
| Dynamic range warning, 100–200 MHz (I03) | 400 | 4 Dec 107–109 MHz: 270–520; 144.64 MHz: 345–650 | 250 |
| Dynamic range warning, above 200 MHz (I03) | 250 | 4 Dec 240.64 MHz: 180–210 | 150 |
| Leakage warning (I04) | 3 % | 3.1–4.5 % at 79–81, 216 and 240 MHz, 57 of 672 maps | 5 % |
| Centroid offset warning (I07) | 0.30 R☉ | 1 Dec 216 MHz: 0.300 R☉ (bright sources near the north-west limb) | 0.35 R☉ |
| Map time (I08) | inside the requested range | 0.5 s before the start | allow one integration before the start |

The failure limits catch the real problems above (98.56 MHz, 131.84 MHz) and
are not changed.
