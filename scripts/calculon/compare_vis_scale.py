#!/usr/bin/env python3
"""Compare one 0.5 s of Rohit's 108 MHz visibilities with our applycal set.

Same time. Match channels by frequency. No imaging.
"""

from __future__ import annotations

import numpy as np
from astropy.time import Time
from casacore.tables import table

ROHIT = "/mnt/nas05/data02/rohit/20151203_MWA/new_ms/108MHz/1133149192-084-085.ms"
OURS = (
    "/scratch/andre_csillaghy/mwa/sharma2020/raw/"
    "cal_0p5s_casa/1133149192_ch84-85_0p5s.ms"
)

T0 = Time("2015-12-03T03:42:04.0", format="isot", scale="utc").mjd * 86400
T1 = Time("2015-12-03T03:42:04.5", format="isot", scale="utc").mjd * 86400


def freqs(ms: str) -> tuple[np.ndarray, np.ndarray]:
    spw = table(ms + "/SPECTRAL_WINDOW")
    f = np.asarray(spw.getcol("CHAN_FREQ"))[0]
    w = np.asarray(spw.getcol("CHAN_WIDTH"))[0]
    spw.close()
    return f, w


def snap(ms: str) -> dict:
    tb = table(ms)
    q = "TIME >= {0} && TIME < {1}".format(T0, T1)
    sub = tb.query(q, sortlist="ANTENNA1,ANTENNA2")
    tb.close()
    out = {
        "nrows": sub.nrows(),
        "a1": sub.getcol("ANTENNA1"),
        "a2": sub.getcol("ANTENNA2"),
        "data": sub.getcol("DATA"),
        "flag": sub.getcol("FLAG"),
        "weight": sub.getcol("WEIGHT"),
    }
    if "CORRECTED_DATA" in sub.colnames():
        out["corr"] = sub.getcol("CORRECTED_DATA")
    sub.close()
    print(
        ms.split("/")[-1],
        "nrows",
        out["nrows"],
        "DATA",
        out["data"].shape,
        "FLAG",
        float(out["flag"].mean()),
        flush=True,
    )
    return out


def stokes_i(vis: np.ndarray) -> np.ndarray:
    # casacore: (npol, nchan, nrow) or (nrow, nchan, npol)
    if vis.shape[0] in (2, 4) and vis.ndim == 3:
        return 0.5 * (vis[0] + vis[-1])
    return 0.5 * (vis[..., 0] + vis[..., -1])


def flag_i(flag: np.ndarray) -> np.ndarray:
    if flag.shape[0] in (2, 4) and flag.ndim == 3:
        return flag[0] | flag[-1]
    return flag[..., 0] | flag[..., -1]


def main() -> int:
    rf, rw = freqs(ROHIT)
    of, ow = freqs(OURS)
    print("TIME", T0, T1, flush=True)
    print(
        "rohit nchan",
        rf.size,
        rf.min() / 1e6,
        rf.max() / 1e6,
        "kHz",
        np.median(rw) / 1e3,
        flush=True,
    )
    print(
        "ours  nchan",
        of.size,
        of.min() / 1e6,
        of.max() / 1e6,
        "kHz",
        np.median(ow) / 1e3,
        flush=True,
    )
    groups = []
    for i, fc in enumerate(of):
        lo, hi = fc - 0.5 * ow[i], fc + 0.5 * ow[i]
        idx = np.where((rf >= lo) & (rf <= hi))[0]
        groups.append(idx)
        print(
            "ours[{0}] {1:.4f} MHz -> {2} rohit chans {3}".format(
                i, fc / 1e6, idx.size, idx.tolist()
            ),
            flush=True,
        )

    R = snap(ROHIT)
    O = snap(OURS)

    rkey = list(zip(R["a1"].tolist(), R["a2"].tolist()))
    okey = list(zip(O["a1"].tolist(), O["a2"].tolist()))
    rmap = {k: i for i, k in enumerate(rkey)}
    common = [k for k in okey if k in rmap]
    print("baselines ours", len(okey), "rohit", len(rkey), "common", len(common), flush=True)

    omap = {k: i for i, k in enumerate(okey)}
    ri = np.array([rmap[k] for k in common])
    oi = np.array([omap[k] for k in common])
    cross = np.array([a != b for a, b in common])
    print(
        "autos in common",
        int((~cross).sum()),
        "crosses",
        int(cross.sum()),
        flush=True,
    )
    ri, oi = ri[cross], oi[cross]

    rd = stokes_i(R["data"])
    od = stokes_i(O["data"])
    rf_g = flag_i(R["flag"])
    of_g = flag_i(O["flag"])
    # shapes after stokes: (nchan, nrow) or (nrow, nchan)
    if rd.shape[0] == R["nrows"]:
        rd, rf_g = rd[ri], rf_g[ri]
        od, of_g = od[oi], of_g[oi]
        chan_r, chan_o = 1, 1
    else:
        rd, rf_g = rd[:, ri], rf_g[:, ri]
        od, of_g = od[:, oi], of_g[:, oi]
        chan_r, chan_o = 0, 0
    print("stokes shapes rd", rd.shape, "od", od.shape, flush=True)

    def take_chan(arr, axis, idx):
        return np.take(arr, idx, axis=axis)

    ratios = []
    for i, idx in enumerate(groups):
        if idx.size == 0:
            continue
        r_amp = np.abs(take_chan(rd, chan_r, idx))
        r_fl = take_chan(rf_g, chan_r, idx)
        if r_amp.ndim == 2:
            # (nrow, nsubchan): average frequency, not baselines
            r_amp = np.nanmean(np.where(r_fl, np.nan, r_amp), axis=1)
            r_fl = np.all(r_fl, axis=1)
        o_amp = np.abs(take_chan(od, chan_o, [i] if od.shape[chan_o] > 1 else i))
        o_fl = take_chan(of_g, chan_o, [i] if of_g.shape[chan_o] > 1 else i)
        o_amp = np.squeeze(o_amp)
        o_fl = np.squeeze(o_fl)
        ok = ~(r_fl | o_fl) & np.isfinite(r_amp) & np.isfinite(o_amp) & (o_amp > 0)
        if int(ok.sum()) < 20:
            print("ch", i, "too few", int(ok.sum()), flush=True)
            continue
        rat = r_amp[ok] / o_amp[ok]
        ratios.append(rat)
        print(
            "ch {0}: n={1}  |R| med={2:.4g}  |O| med={3:.4g}  |R|/|O| med={4:.4g}  p16={5:.4g} p84={6:.4g}".format(
                i,
                int(ok.sum()),
                float(np.median(r_amp[ok])),
                float(np.median(o_amp[ok])),
                float(np.median(rat)),
                float(np.percentile(rat, 16)),
                float(np.percentile(rat, 84)),
            ),
            flush=True,
        )

    if ratios:
        allr = np.concatenate(ratios)
        print(
            "ALL |R|/|O| DATA med={0:.4g}  mean={1:.4g}  n={2}".format(
                float(np.median(allr)), float(np.mean(allr)), allr.size
            ),
            flush=True,
        )

    if "corr" in R and "corr" in O:
        rc = stokes_i(R["corr"])
        oc = stokes_i(O["corr"])
        if rc.shape[0] == R["nrows"]:
            rc = rc[ri]
            oc = oc[oi]
        else:
            rc = rc[:, ri]
            oc = oc[:, oi]
        crats = []
        for i, idx in enumerate(groups):
            if idx.size == 0:
                continue
            r_amp = np.abs(take_chan(rc, chan_r, idx))
            r_fl = take_chan(rf_g, chan_r, idx)
            if r_amp.ndim == 2:
                r_amp = np.nanmean(np.where(r_fl, np.nan, r_amp), axis=1)
                r_fl = np.all(r_fl, axis=1)
            o_amp = np.abs(np.squeeze(take_chan(oc, chan_o, [i] if oc.shape[chan_o] > 1 else i)))
            o_fl = np.squeeze(take_chan(of_g, chan_o, [i] if of_g.shape[chan_o] > 1 else i))
            ok = ~(r_fl | o_fl) & np.isfinite(r_amp) & np.isfinite(o_amp) & (o_amp > 0)
            if int(ok.sum()) < 20:
                continue
            crats.append(r_amp[ok] / o_amp[ok])
        if crats:
            allc = np.concatenate(crats)
            print(
                "ALL |R|/|O| CORRECTED med={0:.4g}  mean={1:.4g}  n={2}".format(
                    float(np.median(allc)), float(np.mean(allc)), allc.size
                ),
                flush=True,
            )
    print("VIS_SCALE_OK", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
