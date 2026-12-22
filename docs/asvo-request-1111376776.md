# Quiet-Sun control: 26 March 2015

Same CASA pipeline as 4 December 2015 and Figure 4. A different season, so
that a co-rotating western bright region cannot stay in the same place.

| | Sun | 3C444 |
|---|---|---|
| obs | **1111376776** | **1111367952** |
| UTC | 2015-03-26 03:46:00, 296 s | 2.45 h earlier |
| elevation | 60.3° | — |
| hour angle | −0.50 h (near noon) | — |
| channels | same 24 as Figure 4, including 84–85, 125–126, 169–170, 187–188 | same |

Not the Sharma & Oberoi scan (3 December) and not the 4 December noon
control. P-angle in late March is near zero; in early December it is
+15°. Conversion parameters match 4 December:

```text
Sun:  output=ms,avg_time_res=0.5,avg_freq_res=160,flag_edge_width=80,no_rfi=true
Cal:  output=ms,avg_time_res=4,  avg_freq_res=160,flag_edge_width=80,no_rfi=true
```

No AOFlagger. No `apply_di_cal`. Phase-only CASA bandpass on 3C444, then
SuperUniform 0.5 s frames. Phase centre is this observation’s pointing.

## Jobs submitted 21 November 2026

| Observation | ASVO job | Parameters |
|---|---|---|
| Sun `1111376776` | **1125020** | 0.5 s, 160 kHz, `no_rfi` |
| 3C444 `1111367952` | **1125021** | 4 s, 160 kHz, `no_rfi` |
