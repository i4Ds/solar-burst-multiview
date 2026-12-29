"""Production against production with interference flagging (rfiflag_test.sbatch).

For every day (Sun obsid) and channel: the brightest point of Stokes I per 10 s
frame (MK, Rayleigh-Jeans from the beam) and V/I there, in production's first pass
(out/pass1/<tag> when a cross-hand rerun replaced it) and in the flagged run.
Pairs where nothing was flagged are production by construction and are drawn as such.

Per day one figure <out>/<sun>.svg:
  top left   median of the frame peaks per channel, both runs (MK)
  top right  max / min of the frame peaks per channel (how much a channel jumps)
  bottom left  largest |V/I| at the brightest point per channel
  bottom right frame series of the channel that changed most
and <out>/<sun>.json with every number; <out>/summary.json for all days.

    python rfiflag_compare.py <out_dir> <sun obsid> [<sun obsid> ...]
"""
from __future__ import annotations

import glob
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits

USER = Path.home().name
P = Path(f"/scratch/{USER}/paircars")
QS = Path(f"/scratch/{USER}/qs")
B = Path(f"/scratch/{USER}/qs-cmp/rfiflag")


def tb_mk(jy, mhz, h):
    lam = 299792458.0 / (float(mhz) * 1e6)
    om = math.pi * math.radians(h["BMAJ"]) * math.radians(h["BMIN"]) / (4 * math.log(2))
    return jy * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * om) / 1e6


def maps(tagdir: Path) -> dict[str, list[Path]]:
    out: dict[str, list[Path]] = {}
    for f in sorted(glob.glob(f"{tagdir}/*/*_target/imagedir_*_qs/final_hpcs/*_pol_IQUV_pbcor_HPC.fits")):
        m = re.search(r"_freq_([\d.]+)_pol", f)
        out.setdefault(m.group(1), []).append(Path(f))
    return out


def frames(files: list[Path]) -> list[dict]:
    res = []
    for f in files:
        h = fits.getheader(f); d = fits.getdata(f)[:, 0]
        mhz = re.search(r"_freq_([\d.]+)_pol", f.name).group(1)
        i = tb_mk(d[0], mhz, h); v = tb_mk(d[3], mhz, h)
        k = np.unravel_index(np.nanargmax(i), i.shape)
        t = re.search(r"time_(\d{14})", f.name).group(1)
        res.append({"time": f"{t[8:10]}:{t[10:12]}:{t[12:14]}", "peak_mk": round(float(i[k]), 4),
                    "v_over_i": round(float(v[k] / i[k]), 4)})
    return res


def stats(fr: list[dict]) -> dict:
    if not fr:
        return {"frames": 0}
    p = np.array([x["peak_mk"] for x in fr])
    return {"frames": len(p), "median_mk": round(float(np.median(p)), 3),
            "max_over_min": round(float(p.max() / p.min()), 2) if p.min() > 0 else None,
            "abs_v_over_i_max": round(float(max(abs(x["v_over_i"]) for x in fr)), 3)}


def day(sun: str, out: Path) -> dict:
    pairs = sorted(json.loads((QS / sun / "derive.json").read_text())["pairs"], key=lambda s: int(s.split("-")[0]))
    rows = []
    for pair in pairs:
        tag = f"qs2_{sun}_ch{pair}"
        prod = P / "out" / "pass1" / tag
        if not prod.exists():
            prod = P / "out" / tag
        r = B / f"{sun}_{pair}"
        rfi = json.loads((r / "rfi.json").read_text()) if (r / "rfi.json").exists() else None
        st = (r / "status.txt").read_text().strip().splitlines()[-1] if (r / "status.txt").exists() else "not started"
        flagged = rfi is not None and len(rfi["flagged"]) > 0
        pm = maps(prod)
        fm = maps(P / "out" / f"rfiflag_{sun}_ch{pair}") if flagged else pm
        for mhz in sorted(set(pm) | set(fm), key=float):
            a, b = frames(pm.get(mhz, [])), frames(fm.get(mhz, [])) if flagged else None
            rows.append({"pair": pair, "mhz": float(mhz), "status": st,
                         "flagged_channels": rfi["flagged"] if rfi else None,
                         "production": stats(a), "flagged": stats(b) if flagged else "same as production",
                         "frames_production": a, "frames_flagged": b})
    res = {"sun": sun, "made": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M"), "channels": rows}
    (out / f"{sun}.json").write_text(json.dumps(res, indent=1))
    figure(sun, rows, out / f"{sun}.svg")
    return res


def figure(sun, rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["svg.fonttype"] = "none"
    f = np.array([r["mhz"] for r in rows])

    def col(run, key):
        out = []
        for r in rows:
            s = r["production"] if run == "production" or r["flagged"] == "same as production" else r["flagged"]
            out.append(s.get(key) if isinstance(s, dict) and s.get(key) is not None else np.nan)
        return np.array(out, float)

    fl = np.array([r["flagged"] != "same as production" for r in rows])
    fig, ax = plt.subplots(2, 2, figsize=(13, 8.5), layout="constrained")
    for a, key, lab, log in ((ax[0, 0], "median_mk", "median of the frame peaks (MK)", False),
                             (ax[0, 1], "max_over_min", "max / min of the frame peaks", True),
                             (ax[1, 0], "abs_v_over_i_max", "largest |V/I| at the brightest point", False)):
        a.plot(f, col("production", key), "o-", color="0.5", lw=1, label="production")
        a.plot(f, col("flagged", key), "o-", color="tab:red", lw=1, ms=4, label="interference flagged")
        if fl.any():
            a.plot(f[fl], col("flagged", key)[fl], "s", mfc="none", mec="k", ms=8,
                   label="pair with flagged channels")
        a.set_xlabel("frequency (MHz)"); a.set_ylabel(lab)
        if log:
            a.set_yscale("log")
        a.legend(fontsize=8)
    # channel that changed most (max/min ratio)
    a = ax[1, 1]
    ch = np.abs(np.log(col("production", "max_over_min") / col("flagged", "max_over_min")))
    if np.isfinite(ch).any() and np.nanmax(ch) > 0:
        r = rows[int(np.nanargmax(ch))]
        for fr, c, lab in ((r["frames_production"], "0.5", "production"),
                           (r["frames_flagged"], "tab:red", "interference flagged")):
            a.plot([x["peak_mk"] for x in fr], "o-", color=c, label=lab)
        mz = ", ".join(f"{x['mhz']:.3f}" for x in r["flagged_channels"])
        a.set_title(f"{r['mhz']:.2f} MHz (flagged: {mz} MHz)", fontsize=10)
        a.set_xlabel("10 s frame"); a.set_ylabel("brightest point (MK)"); a.set_yscale("log")
        a.legend(fontsize=8)
    else:
        a.text(0.5, 0.5, "no channel changed", ha="center", transform=a.transAxes)
        a.set_axis_off()
    fig.suptitle(f"Sun {sun}: production against production with interference flagging "
                 f"({int(fl.sum())} of {len(rows)} channels in flagged pairs)")
    fig.savefig(path)
    fig.savefig(Path(path).with_suffix(".png"), dpi=110)


def main() -> int:
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    summ = {}
    for sun in sys.argv[2:]:
        res = day(sun, out)
        summ[sun] = [{k: r[k] for k in ("pair", "mhz", "status", "production", "flagged")} for r in res["channels"]]
        print(sun, "done")
    (out / "summary.json").write_text(json.dumps(summ, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
