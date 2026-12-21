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
    State, recipe, user, write_json,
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
    return f"qs{v}_{obsid}_ch{pair}"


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
    ok = bool(res) and "Successful" in res[-1]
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
    rc = subprocess.run(["python", "-m", "solarburst.qa", "run", tag, "--base", str(P), "--out", str(out)],
                        env=env, check=False).returncode
    js = out / tag / "qa.json"
    if not js.exists():
        print(f"PC_QA {obsid} {pair}: no qa.json (exit {rc})")
        return 1
    (out / pair).mkdir(parents=True, exist_ok=True)
    for f in ("qa.json", "qa.md"):
        shutil.copy(out / tag / f, out / pair / f)
    rows = read_json(js)["results"]
    from qs import fixes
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
         "fixes": [{"id": h["id"], "title": h["title"], "why": h["why"]} for h in hits]}
    merge_metrics(root, obsid, ["qa", pair], m)
    provenance(root, obsid, f"pc_qa@{pair}", {"tag": tag})
    print(f"PC_QA {obsid} {pair}: {m['verdict']} {count}")
    return 3 if bad else 0


def cleanup(root: Path, obsid: str) -> int:
    """Delete scratch copies of the visibilities once every column is final. Tars stay on the NAS."""
    v = recipe()["version"]
    freed = 0
    # the calibrated Sun MSs kept for the tests (--keep_calibrated_ms) go too; images stay
    paths = (list((root / obsid / "raw").glob("*.ms"))
             + list((P / "data").glob(f"qs{v}_{obsid}_ch*")) + list((P / "work").glob(f"qs{v}_{obsid}_ch*"))
             + list((P / "out").glob(f"qs{v}_{obsid}_ch*/*/{obsid}_target/calibrated_ms")))
    # P-AIRCARS logs live in the work folder; keep them next to the images, so a failed run
    # can still be read after the clean-up (19 Dec 2026: the logs of 8 failed runs were lost)
    for w in (P / "work").glob(f"qs{v}_{obsid}_ch*"):
        keep = P / "out" / w.name / "logs"
        keep.mkdir(parents=True, exist_ok=True)
        for f in w.rglob("*.log"):
            shutil.copy2(f, keep / f.relative_to(w).as_posix().replace("/", "__"))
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


STEPS = {f.__name__: f for f in (locate, download, extract, derive, pc_run, pc_check, pc_qa, qa_ext, cleanup)}


def main(argv: list[str] | None = None) -> int:
    a = argv if argv is not None else sys.argv[1:]
    step, root, obsid, *rest = a
    return STEPS[step](Path(root), obsid, *rest)


if __name__ == "__main__":
    raise SystemExit(main())
