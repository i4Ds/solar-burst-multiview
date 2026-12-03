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
import sys
import tarfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qs.common import (  # noqa: E402
    accepted_resolutions, resolution_ok,
    load_catalogue, merge_metrics, pair_channels, pair_label, pair_mhz, provenance, read_json,
    recipe, user, write_json,
)

BIN = Path(__file__).resolve().parents[1]          # ~/mwa/qs/bin
P = Path(f"/scratch/{user()}/paircars")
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

def _members(tar: Path, cache: Path) -> list[str]:
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.exists():
        with tarfile.open(tar) as t:
            cache.write_text("\n".join(m.name for m in t.getmembers()))
    return cache.read_text().split("\n")


def _extract(tar: Path, names_prefixes: list[str], dest: Path, members: list[str]) -> None:
    want = [m for m in members if any(m.lstrip("./").startswith(p) for p in names_prefixes)]
    if not want:
        raise SystemExit(f"nothing to extract for {names_prefixes} in {tar}")
    dest.mkdir(parents=True, exist_ok=True)
    sh(["tar", "-xf", str(tar), "-C", str(dest), *want])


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
            if not (probe / first).exists():
                _extract(tar, [first + "/"], probe, mem)
            info = ms_info(probe / first)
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
        subprocess.run(["singularity", "exec", "--bind", "/mnt/nas05", mwa_sif(), "giant-squid", "download",
                        "--keep-tar", "-d", str(dest), job], env=env)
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

def casa_frames(root: Path, obsid: str, pair: str) -> int:
    d = read_json(root / obsid / "derive.json")
    fr = recipe()["casa"]["frames"]
    out = root / obsid / "casa" / pair / "frames"
    tmp = out / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, TMPDIR=str(tmp), TMP=str(tmp), TEMP=str(tmp), OPENBLAS_NUM_THREADS="1",
               PYTHONPATH=str(BIN))
    sh(["python", str(BIN / "quiet_noon_casa_snap.py"), str(root / obsid / "casa" / pair / f"{obsid}_ch{pair}.ms"),
        str(out / f"{pair_label(pair)}MHz"), "--metafits", d["metafits"], "--all-frames",
        "--int-s", str(fr["int_s"]), "--datacolumn", fr["datacolumn"], "--niter", str(fr["niter"])],
       env=env, cwd=out)
    shutil.rmtree(tmp, ignore_errors=True)
    n = len(list(out.glob("*.fits")))
    merge_metrics(root, obsid, ["casa", pair], {"frames": n})
    print(f"CASA_FRAMES_OK {obsid} {pair} {n}")
    return 0 if n else 1


def casa_mean(root: Path, obsid: str, pair: str) -> int:
    d = read_json(root / obsid / "derive.json")
    q = recipe()["quality"]
    base = root / obsid / "casa" / pair
    js = base / "flux.json"
    haslam = Path.home() / "mwa/data/haslam/lambda_haslam408_nofilt.fits"
    env = dict(os.environ, PYTHONPATH=str(BIN))
    sh(["python", str(BIN / "sharma2020_oberoi_flux.py"), str(root / obsid / "raw" / f"{obsid}_ch{pair}.ms"),
        str(js), "--column", recipe()["casa"]["flux"]["column"], "--sky", "haslam", "--time", d["mid"][:19],
        "--haslam", str(haslam)], env=env)
    s_jy = float(json.loads(js.read_text())["s_odot_sfu"]) * 1e4
    npz = base / "mean_tb.npz"
    sh(["python", str(BIN / "quiet_noon_mean_tb.py"), str(base / "frames" / f"{pair_label(pair)}MHz_*.fits"),
        str(npz), "--s-odot-jy", str(s_jy)], env=env)
    z = np.load(npz)
    n_all = len(list((base / "frames").glob("*.fits")))
    kept = int(z["n"]) if "n" in z.files else None
    m = {"s_odot_sfu": s_jy / 1e4, "frames_kept": kept, "frames_total": n_all,
         "peak_mk": float(np.nanmax(z["tb"]) / 1e6), "mhz": pair_mhz(pair)}
    for k in ("f_nu_mean", "f_nu_std"):
        if k in z.files:
            m[k] = float(z[k])
    bp = read_json(root / obsid / "metrics.json").get("casa", {}).get(pair, {}).get("bandpass", {})
    reasons = []
    if kept is not None and n_all and kept / n_all < q["mohan_kept_min_fraction"]:
        reasons.append(f"Mohan 5σ kept {kept} of {n_all} frames")
    if bp.get("flagged", 0) > q["bandpass_flagged_max"]:
        reasons.append(f"{bp['flagged'] * 100:.0f} % of bandpass solutions flagged")
    if bp.get("phase_sd_chan_deg", 0) > q["bandpass_phase_sd_max_deg"]:
        reasons.append(f"bandpass phase scatter {bp['phase_sd_chan_deg']:.0f}°")
    m["poor"] = reasons
    merge_metrics(root, obsid, ["casa", pair], m)
    provenance(root, obsid, f"casa_mean@{pair}", {"s_odot_sfu": s_jy / 1e4})
    print(f"CASA_MEAN_OK {obsid} {pair} peak {m['peak_mk']:.2f} MK poor={reasons}")
    return POOR if reasons else 0


# ------------------------------------------------------------------ P-AIRCARS

def pc_tag(obsid: str, pair: str, label: str) -> str:
    v = recipe()["version"]
    return f"qs{v}_{obsid}_ch{pair}" + ("_noself" if label == "noself" else "")


def pc_target_dir(obsid: str, pair: str, label: str, datedir: str) -> Path:
    return P / "out" / pc_tag(obsid, pair, label) / datedir / f"{obsid}_target"


def rj_tb(jy_beam: np.ndarray, mhz: float, bmaj_as: float, bmin_as: float) -> np.ndarray:
    lam = 299792458.0 / (mhz * 1e6)
    omega = math.pi * math.radians(bmaj_as / 3600) * math.radians(bmin_as / 3600) / (4 * math.log(2))
    return jy_beam * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * omega)


def pc_run(root: Path, obsid: str, pair: str, label: str) -> int:
    r = recipe()["paircars"]
    day = day_of(obsid)
    d = read_json(root / obsid / "derive.json")
    pv = d["pairs"][pair]
    tag = pc_tag(obsid, pair, label)
    env = dict(os.environ, NO_NOTIFY="1",
               SUN=obsid, SRC_MS=str(root / obsid / "raw" / f"{obsid}_ch{pair}.ms"),
               METAFITS=d["metafits"], TAG=tag, LABEL="qs" if label == "self" else "noself",
               TRANGE=pv["trange"], TRES=str(pv["tres_s"] if r["image_timeres"] == "scan" else r["image_timeres"]),
               DATEDIR=d["datedir"], PC_OPTIONS=r["options"], SILENT_MIN=str(r["silent_min"]))
    extra = []
    if label == "noself":
        extra.append(r["noself_extra"])
    if day.cal:
        caldir = P / "data" / f"qs_{day.cal}_ch{pair}"
        cms = root / day.cal / "raw" / f"{day.cal}_ch{pair}.ms"
        if not (caldir / cms.name).exists():
            caldir.mkdir(parents=True, exist_ok=True)
            sh(["cp", "-a", str(cms), str(root / day.cal / "raw" / f"{day.cal}.metafits"), str(caldir)])
        env.update(CAL=day.cal, CALDIR=str(caldir))
    else:
        env.update(CAL="", CALDIR="")
        extra.append(r["no_calibrator_extra"])
    env["EXTRA"] = " ".join(extra)
    subprocess.run(["bash", str(BIN / "burst_series.sh")], env=env, check=False)
    st = (Path.home() / "overnight" / f"{tag}_{env['LABEL']}.md").read_text()
    res = re.findall(r"P-AIRCARS: (.*)", st)
    ok = bool(res) and "Successful" in res[-1]
    img = sorted(pc_target_dir(obsid, pair, label, d["datedir"]).glob(f"imagedir_*_{env['LABEL']}"))
    fits_ = sorted(img[-1].glob("pbcor_hpcs/*.fits")) if img else []
    npz = Path(f"/scratch/{user()}/overnight/analysis/{tag}_{env['LABEL']}.npz")
    m = {"result": res[-1] if res else "no result line", "images": len(fits_), "tag": tag,
         "image_dir": str(img[-1]) if img else None, "cube": str(npz) if npz.exists() else None}
    if npz.exists():
        z = np.load(npz)
        peaks = []
        for j, fmhz in enumerate(z["freqs"]):
            b = z["beams"][j]
            tb = rj_tb(np.nanmax(z["data"][:, j]), float(fmhz), b[0], b[1])
            peaks.append(float(tb / 1e6))
        m["peak_mk"] = float(np.nanmax(peaks))
        m["beam_arcsec"] = [float(x) for x in np.nanmean(z["beams"], axis=0)[:2]]
        m["mhz"] = float(np.mean(z["freqs"]))
    merge_metrics(root, obsid, ["paircars", pair, label], m)
    provenance(root, obsid, f"pc_{label}@{pair}", {"tag": tag, "trange": pv["trange"]})
    print(f"PC_RUN {label} {obsid} {pair}: {m['result']} images={len(fits_)}")
    return 0 if ok and fits_ else 1


def pc_check(root: Path, obsid: str, pair: str) -> int:
    day = day_of(obsid)
    d = read_json(root / obsid / "derive.json")
    ct = P / "out" / pc_tag(obsid, pair, "self") / d["datedir"] / "calibrators" / "caltables"
    sh(["python", str(BIN / "qs" / "cal_selfcheck.py"), str(root), obsid, day.cal, day.cal_name, pair,
        "paircars", str(ct)])
    return 0


# ------------------------------------------------------------------ Rapthor

def _rapthor_input(root: Path, obsid: str, chan: str, d: dict, work: Path) -> Path:
    """One coarse channel of the raw Birli MS (DATA, no calibration applied), cut to
    the derived TRANGE and phase-shifted to the Sun at mid-scan, made with DP3 from
    the Rapthor image. The raw MS itself is not modified."""
    pair = next(p for p in d["pairs"] if int(chan) in pair_channels(p))
    info = d["pairs"][pair]
    raw = Path(info["ms"])
    if not raw.exists():
        raise SystemExit(f"raw MS {raw} missing (extract again)")
    lo, hi = 1.28 * int(chan) - 0.64, 1.28 * int(chan) + 0.64
    idx = [i for i, f in enumerate(info["freq_mhz"]) if lo <= f < hi]
    if not idx or idx != list(range(idx[0], idx[-1] + 1)):
        raise SystemExit(f"channel {chan}: no contiguous fine channels in {lo:.3f}-{hi:.3f} MHz in {raw}")
    t0, t1 = info["trange"].split("~")
    out = work / "input" / f"{obsid}_ch{int(chan)}_raw.ms"
    if (out / "table.dat").exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    sun = d["sun"]
    cmd = ["singularity", "exec", "--env", "OPENBLAS_NUM_THREADS=1", "--bind", "/scratch,/mnt/nas05",
           os.environ["RAPTHOR_SIF"], "DP3",
           f"msin={raw}", "msin.datacolumn=DATA", f"msin.startchan={idx[0]}", f"msin.nchan={len(idx)}",
           f"msin.starttime={t0}", f"msin.endtime={t1}",
           f"msout={out}", "msout.overwrite=true", "msout.antennacompression=false", "msout.uvwcompression=false",
           "msout.scalarflags=false", "steps=[shift]", "shift.type=phaseshift",
           f"shift.phasecenter=[{sun['ra_deg']:.6f}deg,{sun['dec_deg']:.6f}deg]"]
    print("RAPTHOR_INPUT", " ".join(cmd), flush=True)
    if subprocess.run(cmd).returncode != 0 or not (out / "table.dat").exists():
        shutil.rmtree(out, ignore_errors=True)
        raise SystemExit(f"DP3 failed for {raw} channel {chan}")
    return out


def rapthor(root: Path, obsid: str, chan: str) -> int:
    """Rapthor from the raw visibilities: no P-AIRCARS or CASA product is used."""
    rr = recipe()["rapthor"]
    d = read_json(root / obsid / "derive.json")
    v = recipe()["version"]
    run = f"qs{v}_{obsid}_ch{chan}"
    work = Path(f"/scratch/{user()}/rapthor/{run}")
    src = _rapthor_input(root, obsid, chan, d, work)
    conf = root / obsid / "rapthor" / f"ch{chan}" / "conf"
    conf.mkdir(parents=True, exist_ok=True)
    mhz = 1.28 * int(chan)
    cell = max(5.0, round(rr["cell_ref_arcsec"] * rr["f_ref_mhz"] / mhz / 5) * 5)
    sky_size = int(round(rr["start_model"]["field_deg"] * 3600 / cell))
    tpl = (BIN / "configs" / "rapthor" / "quiet.parset.in").read_text()
    parset = tpl.format(
        dir_working=work, input_ms=src, strategy=work / rr["strategy"],
        cellsize=cell, robust=rr["robust"], min_uv=rr["min_uv_lambda"],
        multiscale=str(rr["multiscale"]), average=str(rr["average_visibilities"]),
        skip_final=str(rr["skip_final_major_iteration"]),
        ra=d["sun"]["ra_deg"], dec=d["sun"]["dec_deg"], width=rr["field_deg"],
        cores=rr["resources"]["cpus"], mem=int(str(rr["resources"]["mem"]).rstrip("G")) - 10,
        header=f"Generated by qs.steps.rapthor, recipe v{v}, {obsid} channel {chan} ({mhz:.2f} MHz)")
    (conf / f"quiet_{run}.parset").write_text(parset)
    shutil.copy(BIN / "configs" / "rapthor" / rr["strategy"], conf / rr["strategy"])
    env = dict(os.environ, RUN=run, SRC_MS=str(src), CONF=str(conf),
               FILTER=str(BIN / "rapthor_filter_skymodel.py"),
               NMITER_FIXED="1" if rr["nmiter_fixed"] else "0",
               SKY_SCALE=f"{cell:g}asec", SKY_SIZE=str(sky_size))
    rc = subprocess.run(["bash", str(BIN / "rapthor-quiet.sbatch")], env=env).returncode
    imgs = sorted(work.glob("images/image_*/field-MFS-image-pb.fits*"))
    m = {"run": run, "returncode": rc, "rounds": len(imgs), "final_image": str(imgs[-1]) if imgs else None,
         "cell_arcsec": cell, "mhz": mhz, "input_ms": str(src)}
    merge_metrics(root, obsid, ["rapthor", str(chan)], m)
    provenance(root, obsid, f"rapthor@{chan}", {"run": run, "strategy": rr["strategy"],
                                                "nmiter_fixed": rr["nmiter_fixed"]})
    return 0 if rc == 0 and imgs else 1


# ------------------------------------------------------------------ clean-up

def cleanup(root: Path, obsid: str) -> int:
    """Delete scratch copies of the visibilities once every column is final. Tars stay on the NAS."""
    v = recipe()["version"]
    freed = 0
    paths = (list((root / obsid / "raw").glob("*.ms")) + list((root / obsid / "casa").glob("*/*.ms"))
             + list((P / "data").glob(f"qs{v}_{obsid}_ch*")) + list((P / "work").glob(f"qs{v}_{obsid}_ch*"))
             + list(Path(f"/scratch/{user()}/rapthor").glob(f"qs{v}_{obsid}_ch*/input")))
    for p in paths:
        freed += sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
        shutil.rmtree(p, ignore_errors=True)
    merge_metrics(root, obsid, ["cleanup"], {"freed_gb": round(freed / 1e9, 1)})
    print(f"CLEANUP_OK {obsid} {freed / 1e9:.1f} GB")
    return 0


STEPS = {f.__name__: f for f in (locate, download, extract, derive, casa_frames, casa_mean,
                                  pc_run, pc_check, rapthor, cleanup)}


def main(argv: list[str] | None = None) -> int:
    a = argv if argv is not None else sys.argv[1:]
    step, root, obsid, *rest = a
    return STEPS[step](Path(root), obsid, *rest)


if __name__ == "__main__":
    raise SystemExit(main())
