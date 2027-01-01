"""Stage implementations run inside qs-stage.sbatch.

    python -m qs.steps <step> <root> <obsid> [args...]

Exit 0 = ok, exit 3 = poor (finished, quality below the recipe thresholds),
anything else = fail. The runner (qs.run) turns the exit code into a marker.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import shutil
import subprocess
import time
import sys
import tarfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qs.common import (  # noqa: E402
    accepted_resolutions, giant_squid, resolution_ok,
    load_catalogue, merge_metrics, pair_channels, pair_label, pair_mhz, provenance, read_json,
    State, recipe, tag_prefix, user, write_json,
)

BIN = Path(__file__).resolve().parents[1]          # ~/mwa/qs/bin
P = Path(os.environ.get("QS_PAIRCARS_BASE", f"/scratch/{user()}/paircars"))
POOR = 3


def sh(cmd, **kw) -> subprocess.CompletedProcess:
    print("+", cmd if isinstance(cmd, str) else " ".join(map(str, cmd)), flush=True)
    return subprocess.run(cmd, shell=isinstance(cmd, str), check=True, **kw)


def mwa_sif() -> str:
    out = subprocess.run("source ~/mwa/mwa-env.sh >/dev/null 2>&1; echo $MWA_DEMO_SIF",
                         shell=True, capture_output=True, text=True, executable="/bin/bash")
    return out.stdout.strip()


def day_of(obsid: str):
    for d in load_catalogue():
        if d.obsid == obsid:
            return d
    return None


# ------------------------------------------------------------------ data stages

# Registry of tars already looked at (<status_dir>/sources/): the member list and the
# resolution / AOFlagger verdict of each tar, kept outside the per-observation folders,
# so a tar is listed and probed once (listing a 188 GB tar takes hours) even when an
# observation's folder is cleaned up or moved aside. An entry is used only while the
# tar has the size and modification time recorded with it.

def _registry_dir() -> Path:
    from qs.common import controller_cfg
    d = Path(controller_cfg()["status_dir"]) / "sources"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _registry_get(tar: Path) -> dict:
    rec = read_json(_registry_dir() / f"{tar.name}.json") or {}
    st = tar.stat()
    if rec.get("size") != st.st_size or rec.get("mtime") != int(st.st_mtime):
        return {}
    return rec


def _registry_put(tar: Path, **fields) -> None:
    st = tar.stat()
    rec = _registry_get(tar) or {"tar": str(tar), "size": st.st_size, "mtime": int(st.st_mtime)}
    rec.update(fields)
    write_json(_registry_dir() / f"{tar.name}.json", rec)
    _registry_index()


def _registry_index() -> None:
    """Human-readable table of every registered tar: <status_dir>/sources.md."""
    d = _registry_dir()
    rows = []
    for f in sorted(d.glob("*.json")):
        r = read_json(f) or {}
        i = r.get("info") or {}
        rows.append(f"| {r.get('obsid', '')} | `{r.get('tar', '')}` | {r.get('size', 0) / 1e9:.1f} | "
                    f"{i.get('int_s', '')} | {i.get('chan_khz', '')} | {i.get('no_rfi', '')} | "
                    f"{len(i.get('pairs') or [])} | {r.get('checked', '')} |")
    (d.parent / "sources.md").write_text(
        "# Tars looked at by qs locate\n\n"
        "| obsid | tar | GB | int s | chan kHz | AOFlagger off | pairs | checked |\n"
        "|---|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n")


def _members(tar: Path, cache: Path) -> list[str]:
    """Member names of a tar, from the registry when it has them (else listed once)."""
    reg = _registry_dir() / f"{tar.name}.members"
    if not (reg.exists() and _registry_get(tar).get("listed")):
        with tarfile.open(tar) as t:
            reg.write_text("\n".join(m.name for m in t.getmembers()))
        _registry_put(tar, listed=True)
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.exists():
        shutil.copy(reg, cache)
    return reg.read_text().split("\n")


def _extract(tar: Path, names_prefixes: list[str], dest: Path, members: list[str]) -> None:
    want = [m for m in members if any(m.lstrip("./").startswith(p) for p in names_prefixes)]
    if not want:
        raise SystemExit(f"nothing to extract for {names_prefixes} in {tar}")
    # Pass only the top entries: GNU tar extracts a directory with its contents and
    # then reports every file also named on the command line as "Not found in archive".
    top: list[str] = []
    for m in sorted(want, key=lambda m: m.rstrip("/")):
        if not any(m.startswith(t.rstrip("/") + "/") for t in top):
            top.append(m)
    dest.mkdir(parents=True, exist_ok=True)
    sh(["tar", "-xf", str(tar), "-C", str(dest), *top])


def locate(root: Path, obsid: str) -> int:
    """Find a conversion of this observation with the recipe resolution and AOFlagger off.

    Writes <root>/<obsid>/source.json = {"tar": path} or {"tar": null}. A candidate tar is
    checked by extracting its metafits and its first pair MS and reading TIME, channel
    width and HISTORY (derive.ms_info).
    """
    from qs.derive import ms_info
    r = recipe()["data"]
    odir = root / obsid
    accepted = accepted_resolutions(obsid)
    tars = []
    for d in r["search"]:
        tars += sorted(Path(d).glob(f"{obsid}_*_ms.tar"), key=lambda p: p.stat().st_mtime, reverse=True)
    verdicts = []
    for tar in tars:
        probe = odir / "probe" / tar.stem
        try:
            mem = _members(tar, odir / "probe" / f"{tar.stem}.members")
            ms_names = sorted({m.lstrip("./").split("/")[0] for m in mem if re.search(rf"{obsid}_ch[\d-]+\.ms", m)})
            if not ms_names:
                verdicts.append((str(tar), "no pair MS"))
                continue
            first = ms_names[0]
            info = _registry_get(tar).get("info")
            if info:
                print(f"registry: {tar.name} {info}")
            else:
                if not (probe / first).exists():
                    _extract(tar, [first + "/"], probe, mem)
                full = ms_info(probe / first)
                info = {"int_s": full["int_s"], "chan_khz": full["chan_khz"], "no_rfi": full["no_rfi"],
                        "pairs": [n.split("_ch")[1].removesuffix(".ms") for n in ms_names]}
                _registry_put(tar, obsid=obsid, info=info, checked=time.strftime("%Y-%m-%d %H:%M"))
            ok = (resolution_ok(info["int_s"], info["chan_khz"], accepted)
                  and (info["no_rfi"] or not r["require_no_rfi"]))
            verdicts.append((str(tar), f"int {info['int_s']} s, chan {info['chan_khz']} kHz, no_rfi {info['no_rfi']}"))
            if ok:
                write_json(odir / "source.json", {"tar": str(tar), "checked": verdicts})
                shutil.rmtree(odir / "probe", ignore_errors=True)
                print(f"LOCATE_OK {obsid} {tar}")
                return 0
        except Exception as e:  # noqa: BLE001
            verdicts.append((str(tar), f"unreadable: {e}"))
    shutil.rmtree(odir / "probe", ignore_errors=True)
    # Tars on the NAS that do not match the recipe: the observation is held, not
    # requested again from ASVO (data on the NAS are never re-requested).
    write_json(odir / "source.json", {"tar": None, "on_nas": [str(t) for t in tars], "checked": verdicts})
    print(f"LOCATE_NONE {obsid} ({len(tars)} tars checked)")
    return 0


def download(root: Path, obsid: str, job: str, nbytes: str) -> int:
    """giant-squid download of one ASVO job, with a size check (giant-squid exits 0 on errors)."""
    dest = Path(recipe()["data"]["download_to"])
    tar = dest / f"{obsid}_{job}_ms.tar"
    want = int(nbytes)
    key = Path.home() / ".config/mwa_asvo/api_key"
    env = dict(os.environ, MWA_ASVO_API_KEY=key.read_text().strip())
    for attempt in range(30):
        if tar.exists() and tar.stat().st_size >= want > 0:
            break
        subprocess.run([giant_squid(), "download", "--keep-tar", "--no-job-subdir", "-d", str(dest), job], env=env)
    if not (tar.exists() and tar.stat().st_size >= want > 0):
        raise SystemExit(f"download incomplete: {tar}")
    write_json(root / obsid / "source.json", {"tar": str(tar), "asvo_job": job})
    print(f"DOWNLOAD_OK {obsid} {tar}")
    return 0


def extract(root: Path, obsid: str) -> int:
    src = read_json(root / obsid / "source.json")
    tar = Path(src["tar"])
    raw = root / obsid / "raw"
    mem = _members(tar, root / obsid / "members.txt")
    names = sorted({m.lstrip("./").split("/")[0] for m in mem
                    if re.search(rf"{obsid}_ch[\d-]+\.ms", m) or m.endswith(".metafits")})
    todo = [n + ("/" if n.endswith(".ms") else "") for n in names if not (raw / n).exists()]
    if todo:
        _extract(tar, todo, raw, mem)
    mfs = list(raw.rglob("*.metafits"))
    if mfs and not (raw / f"{obsid}.metafits").exists():
        shutil.copy(mfs[0], raw / f"{obsid}.metafits")
    n = len(list(raw.glob(f"{obsid}_ch*.ms")))
    print(f"EXTRACT_OK {obsid} {n} MS")
    return 0 if n else 1


def derive(root: Path, obsid: str) -> int:
    from qs import derive as dv
    rc = dv.main([str(root / obsid)])
    d = read_json(root / obsid / "derive.json")
    r = recipe()["data"]
    bad = {p: i for p, i in d["pairs"].items()
           if not i["resolution_ok"] or (r["require_no_rfi"] and not i["no_rfi"])}
    merge_metrics(root, obsid, ["data"], {"pairs": sorted(d["pairs"]), "rejected": sorted(bad)})
    if bad:
        # Data that do not match the recipe are never used: the controller asks ASVO again.
        print(f"DERIVE_MISMATCH {sorted(bad)}")
        return 4
    return rc


# ------------------------------------------------------------------ CASA

# ------------------------------------------------------------------ P-AIRCARS

def pc_tag(obsid: str, pair: str, label: str) -> str:
    v = recipe()["version"]
    return f"{tag_prefix()}{v}_{obsid}_ch{pair}"


def pc_target_dir(obsid: str, pair: str, label: str, datedir: str) -> Path:
    return P / "out" / pc_tag(obsid, pair, label) / datedir / f"{obsid}_target"


def rj_tb(jy_beam: np.ndarray, mhz: float, bmaj_as: float, bmin_as: float) -> np.ndarray:
    lam = 299792458.0 / (mhz * 1e6)
    omega = math.pi * math.radians(bmaj_as / 3600) * math.radians(bmin_as / 3600) / (4 * math.log(2))
    return jy_beam * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * omega)


def _pc_options(root: Path, obsid: str, key: str) -> str:
    """recipe paircars.options, with the fix library's override for a retry
    (<state>/<key>.override.json: mem_frac, walltime)."""
    opts = " ".join(recipe()["paircars"]["options"].split())
    ov = read_json(State(root, obsid).dir / f"{key}.override.json") or {}
    for k in ("mem_frac", "walltime"):
        if k in ov:
            opts = re.sub(rf"--{k} \S+", f"--{k} {ov[k]}", opts)
    return opts


def pc_run(root: Path, obsid: str, pair: str, label: str) -> int:
    r = recipe()["paircars"]
    want = r.get("version", "new")
    if os.environ.get("PAIRCARS_VERSION") != want:
        raise SystemExit(f"P-AIRCARS version {os.environ.get('PAIRCARS_VERSION')!r} in this job, recipe wants {want!r}")
    day = day_of(obsid)
    d = read_json(root / obsid / "derive.json")
    pv = d["pairs"][pair]
    tag = pc_tag(obsid, pair, label)
    env = dict(os.environ, NO_NOTIFY="1",
               SUN=obsid, SRC_MS=str(root / obsid / "raw" / f"{obsid}_ch{pair}.ms"),
               METAFITS=d["metafits"], TAG=tag, LABEL="qs",
               TRANGE=pv["trange"], TRES=str(pv["tres_s"] if r["image_timeres"] == "scan" else r["image_timeres"]),
               DATEDIR=d["datedir"], PC_OPTIONS=_pc_options(root, obsid, f"pc_{label}@{pair}"),
               SILENT_MIN=str(r["silent_min"]))
    extra = []
    if day.cal:
        caldir = P / "data" / f"{tag_prefix()}_{day.cal}_ch{pair}"
        cms = root / day.cal / "raw" / f"{day.cal}_ch{pair}.ms"
        if not (caldir / cms.name).exists():
            caldir.mkdir(parents=True, exist_ok=True)
            sh(["cp", "-a", str(cms), str(root / day.cal / "raw" / f"{day.cal}.metafits"), str(caldir)])
        env.update(CAL=day.cal, CALDIR=str(caldir))
    else:
        env.update(CAL="", CALDIR="")
        extra.append(r["no_calibrator_extra"])
    env["EXTRA"] = " ".join(extra)
    # Switches of our P-AIRCARS patches (recipe paircars.env), e.g. PAIRCARS_EXACT_FRAMES=1:
    # frames of exactly image_timeres (31 Dec 2026). The P-AIRCARS jobs inherit them.
    env.update({str(k): str(v) for k, v in (r.get("env") or {}).items()})
    if r.get("rfi_flag", {}).get("enabled"):
        # Interference flagging (29 Dec 2026, André: "Yes, flag it"; test on 12 Jul, 27 Aug 2014
        # and 8 Dec 2015). A fresh copy of the Sun MS goes into the P-AIRCARS data folder
        # (burst_series.sh then skips its own copy); sun_rfi_flag.py does the flag reset that
        # P-AIRCARS would do, flags the narrow-band interference channels and writes .reset.
        # The recipe options no longer carry --do_forcereset_weightflag, so the flags stay.
        src = Path(env["SRC_MS"])
        dd = P / "data" / tag
        dd.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(dd / src.name, ignore_errors=True)
        sh(["cp", "-a", str(src), d["metafits"], str(dd)])
        out = root / obsid / "rfi"
        out.mkdir(exist_ok=True)
        args = [sys.executable, str(BIN / "sun_rfi_flag.py"), str(dd / src.name), str(out / pair), "--apply"]
        if r["rfi_flag"].get("sigma"):
            args += ["--sigma", str(r["rfi_flag"]["sigma"])]
        rc = subprocess.run(args, env=dict(os.environ, PYTHONPATH=str(BIN)), check=False).returncode
        if rc:
            print(f"RFI_FLAG_FAILED rc={rc}")
            return rc
        fl = (read_json(out / f"{pair}.json") or {}).get("flagged", [])
        merge_metrics(root, obsid, ["interference_flagging", pair],
                      {"run_with_flagging": True, "channels_flagged": len(fl),
                       "mhz": [x.get("mhz") for x in fl], "date": time.strftime("%Y-%m-%d %H:%M")})
    else:
        merge_metrics(root, obsid, ["interference_flagging", pair],
                      {"run_with_flagging": False, "date": time.strftime("%Y-%m-%d %H:%M")})
    # Run a private copy (20 Dec 2026): install.sh replaces ~/mwa/qs/bin/burst_series.sh on the
    # NFS home, and a bash already reading the old file on a compute node then stopped silently
    # when P-AIRCARS finished (8 of the 26 Mar 2015 pairs, F22).
    jd = Path(f"/scratch/{user()}/qs/jobs/{os.environ.get('SLURM_JOB_ID', os.getpid())}_{tag}")
    jd.mkdir(parents=True, exist_ok=True)
    for f in ("burst_series.sh", "paircars_submit.py"):
        shutil.copy2(BIN / f, jd / f)
    subprocess.run(["bash", str(jd / "burst_series.sh")], env=env, check=False)
    st = (Path.home() / "overnight" / f"{tag}_{env['LABEL']}.md").read_text()
    res = re.findall(r"P-AIRCARS: (.*)", st)
    ok = bool(res) and ("Successful" in res[-1] or "successfully executed" in res[-1])
    img = sorted(pc_target_dir(obsid, pair, label, d["datedir"]).glob(f"imagedir_*_{env['LABEL']}"))
    # helioprojective maps: final_hpcs/ in P-AIRCARS since ddd88cb, pbcor_hpcs/ before
    fits_ = (sorted(img[-1].glob("final_hpcs/*.fits")) or sorted(img[-1].glob("pbcor_hpcs/*.fits"))) if img else []
    npz = Path(f"/scratch/{user()}/overnight/analysis/{tag}_{env['LABEL']}.npz")
    m = {"result": res[-1] if res else "no result line", "images": len(fits_), "tag": tag,
         "image_dir": str(img[-1]) if img else None, "cube": str(npz) if npz.exists() else None}
    z = np.load(npz) if npz.exists() else None
    if z is not None and len(z["freqs"]):     # an empty cube: images not found by make_cube
        peaks = []
        for j, fmhz in enumerate(z["freqs"]):
            b = z["beams"][j]
            tb = rj_tb(np.nanmax(z["data"][:, j]), float(fmhz), b[0], b[1])
            peaks.append(float(tb / 1e6))
        m["peak_mk"] = float(np.nanmax(peaks))
        m["beam_arcsec"] = [float(x) for x in np.nanmean(z["beams"], axis=0)[:2]]
        m["mhz"] = float(np.mean(z["freqs"]))
    merge_metrics(root, obsid, ["paircars", pair, label], m)
    provenance(root, obsid, f"pc_{label}@{pair}", {"tag": tag, "trange": pv["trange"],
                                                   "paircars_version": os.environ.get("PAIRCARS_VERSION"),
                                                   "paircars_env": os.environ.get("PAIRCARS_ENV")})
    print(f"PC_RUN {label} {obsid} {pair}: {m['result']} images={len(fits_)}")
    return 0 if ok and fits_ else 1


# ------------------------------------------------------------------ cross-hand phase across the band (F23)
#
# P-AIRCARS solves one cross-hand phase per fine channel of each coarse channel and
# smooths it over frequency (fitted_crossphase) only when the calibrator has more than
# 8 channels of at most 40 kHz per coarse channel. With the 160 kHz calibrator copies
# (26 Mar and 8 Dec 2015) it uses the raw values; on 26 Mar 2015 they scatter by up to
# 330 deg inside 195.8 MHz, and Stokes V came out as U there (docs/deepdive-mar26-2015.md).
# pc_xfit fits the phase of all coarse channels of the day together, with P-AIRCARS's own
# fitted_crossphase; pc_xp runs each pair again with these tables (the test of 21 Dec 2026
# on 153-154: V/I -0.01 -> +0.61). Nothing is done when P-AIRCARS smoothed it itself.

XP_ATT_WARNING = "No bandpass solution with target attenuation is found"


def _pc_caltables(obsid: str, pair: str, datedir: str, base: Path | None = None) -> Path:
    return (base or P / "out") / pc_tag(obsid, pair, "self") / datedir / "calibrators" / "caltables"


def _read_kcross(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Frequencies (Hz) and cross-hand phase (deg, NaN where flagged) of one kcrosscal table."""
    from casacore.tables import table
    with table(str(path / "SPECTRAL_WINDOW"), ack=False) as t:
        f = np.asarray(t.getcol("CHAN_FREQ")[0], float)
    with table(str(path), ack=False) as t:
        g, fl = t.getcol("CPARAM")[:, :, 0], t.getcol("FLAG")[:, :, 0]
    g = np.where(fl, np.nan, g)
    with np.errstate(invalid="ignore"):
        ph = np.angle(np.nanmean(g, axis=0), deg=True)
    ph[np.all(fl, axis=0)] = np.nan
    return f, ph


def pc_xfit(root: Path, obsid: str) -> int:
    """Fit the calibrator's cross-hand phase over all coarse channels of the day.
    Writes <root>/<obsid>/xfit.json, xfit.tsv and xfit/<pair>/ (the pair's bandpass
    tables, with the attenuator-scaled ones, and its kcrosscal with the fitted phase)."""
    day = day_of(obsid)
    d = read_json(root / obsid / "derive.json")
    xdir = root / obsid / "xfit"
    rows, have, fitted_by_paircars = [], [], []
    for pair in sorted(d["pairs"], key=lambda p: int(p.split("-")[0])):
        ct = _pc_caltables(obsid, pair, d["datedir"])
        tabs = sorted(ct.glob(f"calibrator_{day.cal}_ch_*.kcrosscal"))
        if not tabs:
            continue
        have.append(pair)
        for tab in tabs:
            f, ph = _read_kcross(tab)
            df = float(np.median(np.diff(f))) if len(f) > 1 else float("inf")
            fitted_by_paircars.append(len(f) > 8 and df <= 40e3)    # P-AIRCARS's own condition
            ch = int(tab.name.split("_ch_")[1].split(".")[0])
            rows += [(pair, ch, fk, pk) for fk, pk in zip(f, ph)]
    out = {"pairs_with_tables": have, "missing_pairs": sorted(set(d["pairs"]) - set(have))}
    if not have:
        print(f"PC_XFIT {obsid}: no cross-hand phase tables")
        return 1
    if all(fitted_by_paircars):
        out.update(applied=False, reason="P-AIRCARS fitted the cross-hand phase itself (calibrator channels <= 40 kHz)")
    else:
        rows.sort(key=lambda r: r[2])
        f = np.array([r[2] for r in rows])
        ph = np.array([r[3] for r in rows])
        n_ok = int(np.isfinite(ph).sum())
        if n_ok < 12:
            out.update(applied=False, reason=f"only {n_ok} unflagged channels, too few to fit")
        else:
            fit = _fitted_crossphase(f, ph)
            # fitted_crossphase leaves the ends without a value: nearest fitted value
            ok = np.where(np.isfinite(fit))[0]
            fit[: ok[0]] = fit[ok[0]]
            fit[ok[-1] + 1:] = fit[ok[-1]]
            dev = np.abs((ph - fit + 180) % 360 - 180)
            with open(root / obsid / "xfit.tsv", "w") as fh:
                fh.write("pair\tch\tmhz\tphase_deg\tfit_deg\tdev_deg\n")
                for (pair, ch, fk, pk), fi, dv in zip(rows, fit, dev):
                    fh.write(f"{pair}\t{ch}\t{fk / 1e6:.4f}\t{pk:.2f}\t{fi:.2f}\t{dv:.2f}\n")
            shutil.rmtree(xdir, ignore_errors=True)
            per_pair = {}
            for pair in have:
                ct = _pc_caltables(obsid, pair, d["datedir"])
                dst = xdir / pair
                dst.mkdir(parents=True)
                for t in sorted(ct.glob(f"calibrator_{day.cal}_ch_*.bcal*")) \
                        + sorted(ct.glob(f"calibrator_{day.cal}_ch_*.kcrosscal")):
                    shutil.copytree(t, dst / t.name)
                for tab in sorted(dst.glob("*.kcrosscal")):
                    _write_kcross(tab, f, fit)
                sel = np.array([r[0] == pair for r in rows])
                per_pair[pair] = {"max_dev_deg": round(float(np.nanmax(dev[sel])), 1),
                                  "median_dev_deg": round(float(np.nanmedian(dev[sel])), 1),
                                  "att_tables": len(list(dst.glob("*.bcal.att*")))}
            out.update(applied=True, pairs=per_pair,
                       fit="paircars.utils.crossphasecal.fitted_crossphase over all coarse channels, "
                           "ends filled with the nearest fitted value")
    write_json(root / obsid / "xfit.json", out)
    merge_metrics(root, obsid, ["xfit"], out)
    provenance(root, obsid, "pc_xfit", {"applied": out["applied"]})
    print(f"PC_XFIT {obsid}: applied={out['applied']} {out.get('reason', '')}")
    return 0


def _fitted_crossphase(f: np.ndarray, ph: np.ndarray) -> np.ndarray:
    """P-AIRCARS's fitted_crossphase, in its own process: P-AIRCARS loads casatools, and
    casatools with python-casacore in one process aborts ("free(): invalid pointer")."""
    code = ("import json,sys,warnings; warnings.simplefilter('ignore'); import numpy as np;"
            "from paircars.utils.crossphasecal import fitted_crossphase;"
            "a=json.load(sys.stdin); f=fitted_crossphase(np.array(a['f']), np.array(a['ph'],float));"
            "print(json.dumps([None if not np.isfinite(x) else float(x) for x in f]))")
    inp = json.dumps({"f": f.tolist(), "ph": [None if not np.isfinite(x) else float(x) for x in ph]})
    out = subprocess.run([sys.executable, "-c", code], input=inp, capture_output=True, text=True, check=True)
    return np.array([np.nan if x is None else x for x in json.loads(out.stdout.strip().splitlines()[-1])], float)


def _write_kcross(tab: Path, f_all: np.ndarray, fit_all: np.ndarray) -> None:
    from casacore.tables import table
    with table(str(tab / "SPECTRAL_WINDOW"), ack=False) as t:
        f = np.asarray(t.getcol("CHAN_FREQ")[0], float)
    with table(str(tab), readonly=False, ack=False) as t:
        v = t.getcol("CPARAM")
        for k, fk in enumerate(f):
            j = int(np.argmin(np.abs(f_all - fk)))
            if abs(f_all[j] - fk) > 1.0:
                raise RuntimeError(f"{tab.name}: no fitted value at {fk / 1e6:.4f} MHz")
            v[:, k, 0] = np.exp(1j * np.radians(fit_all[j]))
        t.putcol("CPARAM", v)


def pc_xp(root: Path, obsid: str, pair: str) -> int:
    """Run the pair again with the tables of pc_xfit. The first run is kept under
    out/pass1/ and work/pass1/. P-AIRCARS reuses tables found in the output folder and
    then skips its attenuator scaling, so the scaled tables (.bcal.att<dB>) are copied
    too; a run that warns about them fails (its flux would be wrong by the attenuation
    difference, x19.95 on 26 Mar 2015)."""
    x = read_json(root / obsid / "xfit.json")
    if not x.get("applied") or pair not in x.get("pairs", {}):
        print(f"PC_XP {obsid} {pair}: no fitted tables for this pair")
        return 1
    return _rerun(root, obsid, pair, root / obsid / "xfit" / pair, "pass1", "xfit", x["pairs"][pair])


def _rerun(root: Path, obsid: str, pair: str, tables: Path, keep: str, mkey: str, info: dict) -> int:
    """Run the pair again with the caltables in `tables`; the run before is kept under
    out/<keep>/ and work/<keep>/ (pass1: before pc_xp, pass2: before pc_xs)."""
    d = read_json(root / obsid / "derive.json")
    tag = pc_tag(obsid, pair, "self")
    out, work = P / "out" / tag, P / "work" / tag
    ko, kw = P / "out" / keep / tag, P / "work" / keep / tag
    if not ko.exists():
        ko.parent.mkdir(parents=True, exist_ok=True)
        kw.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            shutil.move(str(out), str(ko))
        if work.exists():
            shutil.move(str(work), str(kw))
        npz = Path(f"/scratch/{user()}/overnight/analysis/{tag}_qs.npz")
        if npz.exists():
            shutil.copy2(npz, ko / npz.name)
    else:                       # an earlier run of this stage that failed
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(P / "data" / tag, ignore_errors=True)      # fresh copy of the Sun data
    ct = _pc_caltables(obsid, pair, d["datedir"])
    shutil.copytree(tables, ct)
    want = {t.name: _read_kcross(t)[1] for t in ct.glob("*.kcrosscal")}
    rc = pc_run(root, obsid, pair, "self")
    logs = [p for p in work.rglob("*.log")] if work.exists() else []
    att_warn = any(XP_ATT_WARNING in p.read_text(errors="ignore") for p in logs)
    changed = [n for n, ph in want.items()
               if not (ct / n).exists() or np.nanmax(np.abs((_read_kcross(ct / n)[1] - ph + 180) % 360 - 180)) > 0.1]
    m = {"result": rc, "att_warning": att_warn, "tables_replaced_by_paircars": changed,
         keep: str(ko), **info}
    merge_metrics(root, obsid, [mkey, "runs", pair], m)
    provenance(root, obsid, f"pc_{'xp' if mkey == 'xfit' else 'xs'}@{pair}", {"tag": tag, keep: str(ko)})
    if att_warn or changed:
        print(f"RERUN {obsid} {pair}: attenuation warning={att_warn}, tables replaced={changed}")
        return 1
    if rc == 0:
        # the calibrator check and the tests of the run before no longer describe this run
        st = State(root, obsid)
        for k in (f"pc_check@{pair}", f"pc_qa@{pair}"):
            st.clear(k)
    print(f"RERUN {obsid} {pair} ({mkey}): rc={rc}")
    return rc


# ------------------------------------------------------------------ cross-hand phase checked on the Sun (F25)
#
# At these frequencies the Sun's linear polarisation is washed out (Faraday rotation
# differs across the band and across the source), so on a circularly polarised source
# (a noise storm) Stokes U should be about zero. A wrong cross-hand phase turns V into
# U: the measured (V, U) is rotated by the phase error psi. pc_xsun measures psi on the
# helioprojective maps of the final run, where I is above half its peak, as half the
# angle of sum((V + iU)^2) (this gives psi up to 180 deg; the sign of V is taken from
# the pairs the Sun confirms). A pair with |psi| > max_deg is run again (pc_xs) with
# phase + psi on every fine channel.
# 1 Dec 2015 (Cen A, 28 Dec 2026): the calibrator phase jumps to +21, +137, +130 deg at
# 196-241 MHz; on the Sun psi = -34, +28 (-152), +34 (-146) deg there, and the runs with the
# phase set to -11.3 deg gave U/I -5.5 -> -0.3, -6.2 -> -0.5, -6.5 -> -0.9 %, psi -2 to -4 deg.
# Why the calibrator phase jumps is not confirmed. Below min_pol (no storm) the Sun
# cannot tell and the calibrator phase stays.

def _hpc_maps(obsid: str, pair: str, datedir: str) -> list[Path]:
    img = sorted(pc_target_dir(obsid, pair, "self", datedir).glob("imagedir_*_qs"))
    if not img:
        return []
    return sorted(img[-1].glob("final_hpcs/*.fits")) or sorted(img[-1].glob("pbcor_hpcs/*.fits"))


def sun_psi(files: list[Path], frac: float = 0.5) -> dict[float, dict]:
    """Per frequency: psi (deg, -90..90), |V+iU|/I and Q/I where I > frac of its peak,
    on the time mean of the full-Stokes maps."""
    from astropy.io import fits
    acc: dict[float, list] = {}
    for f in files:
        m = re.search(r"_freq_([\d.]+)_", f.name)
        if not m:
            continue
        d = np.squeeze(fits.getdata(f)).astype(float)
        if d.ndim != 3 or d.shape[0] != 4:
            continue
        a = acc.setdefault(float(m.group(1)), [np.zeros_like(d), 0])
        if a[0].shape != d.shape:
            continue
        a[0] += np.nan_to_num(d)
        a[1] += 1
    out = {}
    for mhz, (s, n) in sorted(acc.items()):
        I, Q, U, V = s / n
        sel = I > frac * np.nanmax(I)
        z = (V + 1j * U)[sel]
        out[mhz] = {"psi_deg": round(float(np.degrees(np.angle(np.sum(z ** 2))) / 2), 1),
                    "pol": round(float(np.sqrt(np.mean(np.abs(z) ** 2)) / np.mean(I[sel])), 4),
                    "q_over_i": round(float(np.mean(Q[sel]) / np.mean(I[sel])), 4),
                    "frames": n}
    return out


def _wrap(x):
    return (np.asarray(x, float) + 180) % 360 - 180


def _cmedian(ph) -> float:
    ph = np.asarray(ph, float)
    ph = ph[np.isfinite(ph)]
    if not len(ph):
        return float("nan")
    c = np.degrees(np.angle(np.mean(np.exp(1j * np.radians(ph)))))
    return float(_wrap(c + np.median(_wrap(ph - c))))


def pc_xsun(root: Path, obsid: str) -> int:
    """Check the cross-hand phase of every pair on the Sun (F25). Writes
    <root>/<obsid>/xsun.json and, for the pairs to run again, xsun/<pair>/ (the final
    run's tables with phase + psi)."""
    r = recipe()["paircars"].get("xsun") or {}
    min_pol, max_deg = float(r.get("min_pol", 0.02)), float(r.get("max_deg", 10))
    d = read_json(root / obsid / "derive.json")
    st = State(root, obsid)
    pairs = {}
    for pair in sorted(d["pairs"], key=lambda p: int(p.split("-")[0])):
        files = _hpc_maps(obsid, pair, d["datedir"])
        ct = _pc_caltables(obsid, pair, d["datedir"])
        tabs = sorted(ct.glob("*.kcrosscal"))
        if not files or not tabs:
            continue
        chans = sun_psi(files)
        ok = {k: v for k, v in chans.items() if v["pol"] >= min_pol}
        cal = np.concatenate([_read_kcross(t)[1] for t in tabs])
        p = {"channels": {f"{k:.2f}": v for k, v in chans.items()}, "cal_phase_deg": round(_cmedian(cal), 1)}
        if ok:
            # psi is known up to 180 deg: circular mean of 2 psi over the channels
            ang = np.radians(2 * np.array([v["psi_deg"] for v in ok.values()]))
            p["psi_deg"] = round(float(np.degrees(np.angle(np.mean(np.exp(1j * ang)))) / 2), 1)
            p["verdict"] = "rerun" if abs(p["psi_deg"]) > max_deg else "confirmed"
        else:
            p["verdict"] = "not measurable"
        pairs[pair] = p
    # reference for the sign of V: the calibrator phase of the pairs the Sun confirms, else
    # of the pairs where the Sun cannot tell (1 Dec 2015: no pair confirmed, 62-63 to 125-126 not measurable)
    confirmed = [p["cal_phase_deg"] for p in pairs.values() if p["verdict"] == "confirmed"] \
        or [p["cal_phase_deg"] for p in pairs.values() if p["verdict"] == "not measurable"]
    ref = _cmedian(confirmed) if confirmed else float("nan")
    xdir = root / obsid / "xsun"
    shutil.rmtree(xdir, ignore_errors=True)
    for pair, p in pairs.items():
        if p["verdict"] != "rerun":
            continue
        if not np.isfinite(ref):
            p["verdict"] = "ambiguous"     # no reference pair: the sign of V is not known
            continue
        # psi or psi + 180: the one that brings the pair's phase nearest the confirmed pairs
        cands = [p["psi_deg"], p["psi_deg"] + 180]
        shift = min(cands, key=lambda c: abs(_wrap(p["cal_phase_deg"] + c - ref)))
        p["shift_deg"] = round(float(_wrap(shift)), 1)
        p["new_phase_deg"] = round(float(_wrap(p["cal_phase_deg"] + shift)), 1)
        ct = _pc_caltables(obsid, pair, d["datedir"])
        dst = xdir / pair
        dst.mkdir(parents=True)
        for t in sorted(ct.glob("*.bcal*")) + sorted(ct.glob("*.kcrosscal")):
            shutil.copytree(t, dst / t.name)
        for tab in sorted(dst.glob("*.kcrosscal")):
            f, ph = _read_kcross(tab)
            _write_kcross(tab, f, _wrap(np.where(np.isfinite(ph), ph, _cmedian(ph)) + shift))
    out = {"min_pol": min_pol, "max_deg": max_deg, "reference_phase_deg": None if not np.isfinite(ref) else round(ref, 1),
           "rerun": [k for k, v in pairs.items() if v["verdict"] == "rerun"], "pairs": pairs}
    write_json(root / obsid / "xsun.json", out)
    merge_metrics(root, obsid, ["xsun"], {k: v for k, v in out.items() if k != "pairs"}
                  | {"verdicts": {k: v["verdict"] for k, v in pairs.items()}})
    provenance(root, obsid, "pc_xsun", {"rerun": out["rerun"]})
    print(f"PC_XSUN {obsid}: rerun {out['rerun']} " + " ".join(f"{k}:{v['verdict']}" for k, v in pairs.items()))
    return 0


def pc_xs(root: Path, obsid: str, pair: str) -> int:
    """Run the pair again with the phase corrected on the Sun (pc_xsun). The run before
    is kept under out/pass2/. Needs the Sun visibilities, so a day already cleaned up
    is not run again (André decides; no re-run of finished days)."""
    x = read_json(root / obsid / "xsun.json") or {}
    if pair not in x.get("rerun", []):
        print(f"PC_XS {obsid} {pair}: not to be run again")
        return 1
    return _rerun(root, obsid, pair, root / obsid / "xsun" / pair, "pass2", "xsun", {
        k: x["pairs"][pair][k] for k in ("psi_deg", "shift_deg", "new_phase_deg") if k in x["pairs"][pair]})


def pc_check(root: Path, obsid: str, pair: str) -> int:
    day = day_of(obsid)
    d = read_json(root / obsid / "derive.json")
    ct = P / "out" / pc_tag(obsid, pair, "self") / d["datedir"] / "calibrators" / "caltables"
    sh(["python", str(BIN / "qs" / "cal_selfcheck.py"), str(root), obsid, day.cal, day.cal_name, pair,
        "paircars", str(ct)])
    img = root / obsid / "selfcheck" / f"{pair}_paircars.fits"
    if not img.exists():
        print(f"PC_CHECK {obsid} {pair}: no self-check image")
        return 1
    sc = ct.parent / "selfcheck"           # where test C07 of solarburst.qa reads it
    sc.mkdir(exist_ok=True)
    shutil.copy(img, sc / img.name)
    return 0


def pc_qa(root: Path, obsid: str, pair: str) -> int:
    """The tests of solarburst.qa on one finished P-AIRCARS run (docs/qa-tests.md).
    Writes <root>/<obsid>/qa/<pair>/qa.json and qa.md; the summary goes to
    metrics.json. Exit 0 = band good, 3 = band poor (a failed test not in
    recipe quality.not_poor), 1 = the tests could not run."""
    d = read_json(root / obsid / "derive.json")
    tag = pc_tag(obsid, pair, "self")
    out = root / obsid / "qa"
    env = dict(os.environ, QA_CONFIGS=str(BIN / "configs" / "qa"), PYTHONPATH=str(BIN))
    # An earlier result must not stand in for this run: on 24 Dec 2026 a QA that crashed
    # (bare "python" on the PATH had no astropy) left the 21 Dec qa.json, and the band was
    # reported "poor" from it. The old files go aside first; this interpreter runs the tests.
    for qd in (out / tag, out / pair):
        for f in ("qa.json", "qa.md"):
            if (qd / f).exists():
                (qd / f).replace(qd / f"{f}.prev")
    rc = subprocess.run([sys.executable, "-m", "solarburst.qa", "run", tag, "--base", str(P), "--out", str(out)],
                        env=env, check=False).returncode
    js = out / tag / "qa.json"
    if not js.exists():
        print(f"PC_QA {obsid} {pair}: no qa.json (exit {rc})")
        return 1
    (out / pair).mkdir(parents=True, exist_ok=True)
    for f in ("qa.json", "qa.md"):
        shutil.copy(out / tag / f, out / pair / f)
    return qa_verdict(root, obsid, pair, read_json(js)["results"])


def leakage_marks(rows: list[dict]) -> dict[str, list[str]]:
    """Coarse channel -> what its leakage table makes unreliable ("brightness",
    "circular polarisation"), from the failed rows of test S06. The maps, the day page and
    the movie carry this as an instrumental label; no solar emission is removed."""
    out: dict[str, list[str]] = {}
    for r in rows:
        if r["id"] == "S06" and r["status"] == "fail":
            what = "brightness" if r["detail"].get("what") == "brightness" else "circular polarisation"
            out.setdefault(r["where"].split()[-1], []).append(what)
    return out


def qa_verdict(root: Path, obsid: str, pair: str, rows: list[dict]) -> int:
    """Verdict of one pair from its test rows, written to metrics.json. 0 good, 3 poor."""
    from qs import fixes
    d = read_json(root / obsid / "derive.json")
    hits = fixes.on_tests(State(root, obsid), f"pc_qa@{pair}", rows)
    not_poor = set(recipe()["quality"]["not_poor"])
    bad = [r for r in rows if r["status"] in ("fail", "error") and r["id"] not in not_poor]
    known = sorted({r["id"] for r in rows if r["status"] == "fail" and r["id"] in not_poor})
    count = {}
    for r in rows:
        count[r["status"]] = count.get(r["status"], 0) + 1
    m = {"counts": count, "known_issues": known,
         "poor_reasons": [f"{r['id']} {r['title']}: {r['where']} {r['value']} {r['unit']} (expected {r['expected']})"
                          .replace("  ", " ") for r in bad],
         "verdict": "poor" if bad else "good", "datedir": d["datedir"],
         # P-AIRCARS's "Quiet sun disk is not detected" (test S05, 30 Dec 2026)
         "disk_not_detected": any(r["id"] == "S05" and r["status"] == "warn" for r in rows),
         "leakage_marks": leakage_marks(rows),     # test S06 (1 Jan 2027)
         "fixes": [{"id": h["id"], "title": h["title"], "why": h["why"]} for h in hits]}
    merge_metrics(root, obsid, ["qa", pair], m)
    provenance(root, obsid, f"pc_qa@{pair}", {"tag": pc_tag(obsid, pair, "self")})
    print(f"PC_QA {obsid} {pair}: {m['verdict']} {count}")
    return 3 if bad else 0


def cleanup(root: Path, obsid: str) -> int:
    """Delete scratch copies of the visibilities once every column is final. Tars stay on the NAS."""
    v = recipe()["version"]
    tp = tag_prefix()
    freed = 0
    # solar activity from the final maps (maps stay; qs/activity.py), for the active-Sun hand-off
    try:
        from qs.activity import day as activity_day
        activity_day(root, obsid)
    except Exception as e:  # noqa: BLE001  never blocks the clean-up
        print(f"ACTIVITY {obsid} error {e!r}")
    # the calibrated Sun MSs kept for the tests (--keep_calibrated_ms) go too; images stay
    paths = (list((root / obsid / "raw").glob("*.ms"))
             + list((P / "data").glob(f"{tp}{v}_{obsid}_ch*")) + list((P / "work").glob(f"{tp}{v}_{obsid}_ch*"))
             + list((P / "out").glob(f"{tp}{v}_{obsid}_ch*/*/{obsid}_target/calibrated_ms"))
             # runs before pc_xp (pass1) and before pc_xs (pass2)
             + [w for k in ("pass1", "pass2") for w in (P / "work" / k).glob(f"{tp}{v}_{obsid}_ch*")]
             + [c for k in ("pass1", "pass2")
                for c in (P / "out" / k).glob(f"{tp}{v}_{obsid}_ch*/*/{obsid}_target/calibrated_ms")])
    # P-AIRCARS logs live in the work folder; keep them next to the images, so a failed run
    # can still be read after the clean-up (19 Dec 2026: the logs of 8 failed runs were lost)
    for w in list((P / "work").glob(f"{tp}{v}_{obsid}_ch*")) \
            + [w for k in ("pass1", "pass2") for w in (P / "work" / k).glob(f"{tp}{v}_{obsid}_ch*")]:
        keep = (P / "out" / w.parent.name if w.parent.name in ("pass1", "pass2") else P / "out") / w.name / "logs"
        keep.mkdir(parents=True, exist_ok=True)
        for f in w.rglob("*.log"):
            shutil.copy2(f, keep / f.relative_to(w).as_posix().replace("/", "__"))
        # the run-mwa-paircars command line too: the tests read the run's settings from it,
        # so they can run again after the clean-up (24 Dec 2026, 1093148224)
        for f in [*w.glob("paircars_slurm_*.sh"), w / "inputs.txt"]:
            if f.exists():
                shutil.copy2(f, keep.parent / f.name)
    # the calibrated Sun MSs of a pair whose tests have not run stay (test D04 reads them;
    # 22 Dec 2026: a failed calibrator check left the tests of 24 pairs without them)
    st = State(root, obsid)
    untested = {pr for pr in (read_json(root / obsid / "derive.json").get("pairs") or {})
                if st.get(f"pc_qa@{pr}") not in ("ok", "poor")}
    paths = [p for p in paths
             if not (p.name == "calibrated_ms" and any(f"_ch{pr}/" in str(p) + "/" for pr in untested))]
    for p in paths:
        freed += sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
        shutil.rmtree(p, ignore_errors=True)
    merge_metrics(root, obsid, ["cleanup"], {"freed_gb": round(freed / 1e9, 1)})
    print(f"CLEANUP_OK {obsid} {freed / 1e9:.1f} GB")
    return 0


def qa_ext(root: Path, entity: str, tag: str) -> int:
    """The tests on a finished P-AIRCARS run that the pipeline did not make
    (controller.yaml `validate`: the reference days, read-only). entity is
    _validate_<label>. Writes <root>/<entity>/<tag>/qa.json, then the label's
    summary: <root>/<entity>/summary.md and limits.svg, copied to
    ~/qs/validation/<label>.md and .svg. Exit 0 = the tests ran, 1 = they did not."""
    out = root / entity
    env = dict(os.environ, QA_CONFIGS=str(BIN / "configs" / "qa"), PYTHONPATH=str(BIN))
    rc = subprocess.run(["python", "-m", "solarburst.qa", "run", tag, "--base", str(P), "--out", str(out)],
                        env=env, check=False).returncode
    if not (out / tag / "qa.json").exists():
        print(f"QA_EXT {tag}: no qa.json (exit {rc})")
        return 1
    validation_summary(root, entity)
    return 0


def validation_summary(root: Path, entity: str) -> None:
    """One table for all runs of a validation label: every failed, erroring or
    warning result, the counts per run, and the figure of values against limits."""
    label = entity.removeprefix("_validate_")
    out = root / entity
    runs = sorted(p.parent for p in out.glob("*/qa.json"))
    commit = (BIN / "COMMIT").read_text().strip() if (BIN / "COMMIT").exists() else "?"
    rows = [f"# Test validation: {label}", "",
            f"Written {time.strftime('%Y-%m-%d %H:%M')} on calculon, test code {commit}. Read-only: the runs "
            "are only read, nothing is rerun.", "",
            "| Run | pass | warn | fail | error | skip |", "|---|---|---|---|---|---|"]
    issues = []
    for d in runs:
        res = read_json(d / "qa.json")["results"]
        c = {k: sum(r["status"] == k for r in res) for k in ("pass", "warn", "fail", "error", "skip")}
        rows.append(f"| {d.name} | " + " | ".join(str(c[k]) for k in c) + " |")
        for r in res:
            if r["status"] in ("fail", "error", "warn"):
                issues.append(f"| {d.name} | {r['status']} | {r['id']} {r['title']} | {r['where']} | "
                              f"{r['value']} {r['unit']} | {r['expected']} | {r['message'][:120]} |")
    rows += ["", "## Failures and warnings", "",
             "| Run | Result | Test | Where | Value | Limit | Note |", "|---|---|---|---|---|---|---|"] + issues
    (out / "summary.md").write_text("\n".join(rows) + "\n")
    try:
        from solarburst.qa.figure import draw
        draw(out / "limits.svg", [(label, out)])
    except Exception as e:  # noqa: BLE001
        print(f"figure not drawn: {type(e).__name__}: {e}")
    dest = Path.home() / "qs" / "validation"
    dest.mkdir(parents=True, exist_ok=True)
    for src, name in ((out / "summary.md", f"{label}.md"), (out / "limits.svg", f"{label}.svg"),
                      (out / "limits.png", f"{label}.png")):
        if src.exists():
            shutil.copy(src, dest / name)


STEPS = {f.__name__: f for f in (locate, download, extract, derive, pc_run, pc_xfit, pc_xp, pc_xsun, pc_xs,
                                  pc_check, pc_qa, qa_ext, cleanup)}


def main(argv: list[str] | None = None) -> int:
    a = argv if argv is not None else sys.argv[1:]
    step, root, obsid, *rest = a
    return STEPS[step](Path(root), obsid, *rest)


if __name__ == "__main__":
    raise SystemExit(main())
