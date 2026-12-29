"""Find and flag short narrow-band interference in a Sun MS (12 Jul 2014 test).

For baselines shorter than --max-m, the Stokes I amplitude ((XX+YY)/2) is
averaged over baselines per time step and fine channel, and each channel is
divided by its own median over time. A channel is interference when its
highest value over time is far above that of its neighbours (robust sigma,
solarburst.qa.measure.local_outliers). Solar bursts are megahertz wide, so
they raise all neighbours together and are not flagged.

Writes <out>.json (channels, MHz, sigma) and <out>.svg (normalised spectrum
in time and frequency, and the peak per channel). With --apply, sets FLAG on
those channels for all rows of the MS (give a copy, never the extracted raw).

    python sun_rfi_flag.py <sun.ms> <out_stem> [--apply] [--sigma 8]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from solarburst.qa.measure import local_outliers


def amp_tf(ms: Path, max_m: float):
    from casacore.tables import table
    with table(str(ms) + "/SPECTRAL_WINDOW", ack=False) as s:
        freq = s.getcol("CHAN_FREQ")[0]
    with table(str(ms), ack=False) as t:
        times = np.unique(t.getcol("TIME"))
        n = t.nrows()
        nch = len(freq)
        s_ = np.zeros((len(times), nch)); c_ = np.zeros((len(times), nch))
        step = 25_000   # rows per read: 200 000 rows of 768 channels used 22 GB (29 Dec 2026)
        for r0 in range(0, n, step):
            nr = min(step, n - r0)
            uvw = t.getcol("UVW", r0, nr)
            sel = np.hypot(uvw[:, 0], uvw[:, 1])
            sel = (sel > 1) & (sel < max_m)
            if not sel.any():
                continue
            tm = t.getcol("TIME", r0, nr)[sel]
            d = t.getcol("DATA", r0, nr)[sel]
            fl = t.getcol("FLAG", r0, nr)[sel]
            a = np.abs(0.5 * (d[:, :, 0] + d[:, :, -1]))
            ok = ~(fl[:, :, 0] | fl[:, :, -1])
            ti = np.searchsorted(times, tm)
            np.add.at(s_, ti, np.where(ok, a, 0.0))
            np.add.at(c_, ti, ok)
    with np.errstate(invalid="ignore", divide="ignore"):
        amp = s_ / c_
    amp[c_ == 0] = np.nan
    return times, freq, amp


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ms", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--max-m", type=float, default=200.0)
    ap.add_argument("--sigma", type=float, default=8.0)
    ap.add_argument("--window", type=int, default=9)
    ap.add_argument("--max-channels", type=int, default=8)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if "/qs/" in str(a.ms.resolve()) and "/raw/" in str(a.ms.resolve()):
        raise SystemExit("refusing to change the pipeline's extracted raw MS")
    times, freq, amp = amp_tf(a.ms, a.max_m)
    with np.errstate(invalid="ignore"):
        norm = amp / np.nanmedian(amp, axis=0)
    peak = np.nanmax(norm, axis=0)
    z = local_outliers(peak, a.window)
    z[~np.isfinite(peak)] = 0.0
    bad = [int(i) for i in np.argsort(-z) if z[i] > a.sigma][: a.max_channels]
    bad.sort()
    rows = [{"channel": i, "mhz": round(float(freq[i]) / 1e6, 4), "peak": round(float(peak[i]), 2),
             "sigma": round(float(z[i]), 1)} for i in bad]
    for r in rows:
        print(f"INTERFERENCE ch {r['channel']} {r['mhz']:.3f} MHz peak {r['peak']}x sigma {r['sigma']}")
    good = np.isfinite(peak) & ~np.isin(np.arange(len(peak)), bad)
    info = {"ms": str(a.ms), "max_baseline_m": a.max_m, "sigma": a.sigma, "flagged": rows,
            "peak_other_channels_max": round(float(np.nanmax(peak[good])), 3),
            "applied": bool(a.apply)}
    a.out.with_suffix(".json").write_text(json.dumps(info, indent=1))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["svg.fonttype"] = "none"
    fm = freq / 1e6
    tsec = times - times[0]
    fig, ax = plt.subplots(2, 1, figsize=(9, 7), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
    im = ax[0].pcolormesh(fm, tsec, norm, vmin=0.8, vmax=2.0, cmap="inferno", shading="nearest",
                          rasterized=True)
    fig.colorbar(im, ax=ax[0], label="amplitude / channel median")
    ax[0].set_ylabel("seconds from start")
    ax[0].set_title(f"{a.ms.name}: baselines < {a.max_m:.0f} m, Stokes I amplitude")
    ax[1].plot(fm, peak, ".-", color="0.3", lw=0.8, label="highest value over the scan")
    if bad:
        ax[1].plot(fm[bad], peak[bad], "o", color="tab:red", label="flagged (interference)")
    ax[1].set_ylabel("peak / median")
    ax[1].set_xlabel("frequency (MHz)")
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(a.out.with_suffix(".svg"))

    if a.apply and bad:
        # P-AIRCARS (master_flow, reset_weights_and_flags) unflags every input MS and sets
        # WEIGHT and SIGMA to 1 unless <ms>/.reset exists. Do the same reset here, then flag
        # only the interference channels and write the marker, so the run differs from the
        # unflagged one only in these channels.
        from casacore.tables import table
        with table(str(a.ms), readonly=False, ack=False) as t:
            n = t.nrows(); step = 25_000   # rows per read: 200 000 rows of 768 channels used 22 GB (29 Dec 2026)
            for r0 in range(0, n, step):
                nr = min(step, n - r0)
                fl = t.getcol("FLAG", r0, nr)
                fl[:] = False
                fl[:, bad, :] = True
                t.putcol("FLAG", fl, r0, nr)
                t.putcol("FLAG_ROW", np.zeros(nr, bool), r0, nr)
                for c in ("WEIGHT", "SIGMA"):
                    if c in t.colnames():
                        w = t.getcol(c, r0, nr)
                        t.putcol(c, np.ones_like(w), r0, nr)
            for c in ("WEIGHT_SPECTRUM", "SIGMA_SPECTRUM"):
                if c in t.colnames():
                    t.removecols(c)
        (a.ms / ".reset").touch()
        print("FLAG_APPLIED", len(bad), "(P-AIRCARS reset done here, .reset written)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
