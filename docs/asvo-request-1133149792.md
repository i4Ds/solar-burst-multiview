# ASVO request: 4 s visibilities for 3 December 2015 noon (P-AIRCARS)

The noon-list row on 3 December is `1133149792` (03:49:35–03:54:31 UT).
It is not Figure 4 (`1133149192`, 03:39). Rohit’s calibrated measurement
sets cannot be the P-AIRCARS input. There is no uncalibrated tar for this
obsid on the NAS.

P-AIRCARS of Figure 4 used 4 s, 160 kHz, `no_rfi`, and 3C444
(`1133161488`, job 1113527). This request is the same conversion for the
noon scan, so the two 3 December columns match.

| | Sun | 3C444 (already on NAS) |
|---|---|---|
| obs | **1133149792** | **1133161488** |
| UTC | 03:49:35–03:54:31 | 07:04 (same day) |
| length | 296 s | — |
| this request | 4 s, 160 kHz, `no_rfi` | job **1113527**, 9.0 G tar, extracted |

Do not convert Cen A `1133139776` again. That is the CASA-path calibrator.
P-AIRCARS of both 3 December scans uses 3C444.

## Conversion

```text
Sun: output=ms,avg_time_res=4,avg_freq_res=160,flag_edge_width=80,no_rfi=true
```

No AOFlagger. No `apply_di_cal`. The 0.5 s CASA path is a separate
column and is not this request.

The same 4 s Sun conversion is also submitted for the other two mapped
noon scans, which so far exist only at 0.5 s:

| Observation | Date | Calibrator (4 s already on NAS) |
|---|---|---|
| `1133236216` | 4 December 03:49:59–03:54:55 | Cen A `1133236576` job 1124592 |
| `1133581016` | 8 December 03:36:39–03:41:35 | Cen A `1133571896` job 1125024 |

## Jobs

Submitted 23 November 2026 from calculon (ASVO submit job 263924).

| Observation | ASVO job | Parameters |
|---|---|---|
| Sun `1133149792` | **1125197** | 4 s, 160 kHz, `no_rfi` |
| Sun `1133236216` | **1125198** | 4 s, 160 kHz, `no_rfi` |
| Sun `1133581016` | **1125199** | 4 s, 160 kHz, `no_rfi` |

Destination: `/mnt/nas05/data02/MWA_data/data/mwa_data2/`.
P-AIRCARS chain: `scripts/calculon/overnight/dec3noon_paircars_bands.sh`.
Does not modify Rohit’s tree.
