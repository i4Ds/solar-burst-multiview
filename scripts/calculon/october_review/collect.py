#!/usr/bin/env python3
"""October 2026 board review: collect, read-only, what each of the 36 board products was made with.

For every product registry ~/mwa/products/<product>.json (the October board), writes
OUT/<product>/ with
  facts.json       registry, work/out dirs, P-AIRCARS runs (command, env, result, warnings, errors),
                   flag summaries (per tile), MS histories (Birli / cotter command lines), map files
  *.fits           the primary-beam-corrected helioprojective maps (peak products: all; series: all)
  *.pdf            P-AIRCARS calibration diagnostic plots (calibrator bandpass, self-cal gains)
  dynamic_spectra  P-AIRCARS dynamic spectrum files (small)
Reads only; writes only under OUT. Run with sbatch (collect.sbatch).
"""
import glob
import json
import os
import re
import shutil
import sys

HOME = os.path.expanduser("~")
PR = f"{HOME}/mwa/products"
P = "/scratch/andre_csillaghy/paircars"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/scratch/andre_csillaghy/october_review"


def table_history(ms):
    """HISTORY rows of an MS: application, message, cli_command (Birli writes CLI_COMMAND)."""
    rows = []
    try:
        from casacore.tables import table
        t = table(ms + "/HISTORY", ack=False)
        cols = t.colnames()
        for i in range(t.nrows()):
            r = {}
            for c in ("APPLICATION", "MESSAGE", "CLI_COMMAND", "APP_PARAMS", "ORIGIN"):
                if c in cols:
                    try:
                        v = t.getcell(c, i)
                        r[c] = v if isinstance(v, str) else list(map(str, v))
                    except Exception as e:  # noqa: BLE001
                        r[c] = f"<{e}>"
            rows.append(r)
        t.close()
    except Exception as e:  # noqa: BLE001
        rows.append({"error": repr(e)})
    return rows


def flag_fraction(ms):
    """Overall flag fraction of an MS (FLAG column), read in chunks."""
    try:
        import numpy as np
        from casacore.tables import table
        t = table(ms, ack=False)
        n, f = 0, 0
        for s in range(0, t.nrows(), 200000):
            a = t.getcol("FLAG", s, 200000)
            n += a.size
            f += int(a.sum())
        t.close()
        return f / n if n else None
    except Exception as e:  # noqa: BLE001
        return repr(e)


def summary(path):
    d = {"file": path, "antenna": {}, "other": {}}
    for line in open(path):
        p = line.split()
        if len(p) == 3:
            try:
                d.setdefault(p[0], {})[p[1]] = float(p[2])
            except ValueError:
                pass
        elif len(p) == 2:
            try:
                d["other"][p[0]] = float(p[1])
            except ValueError:
                pass
    return d


def grep(path, pat, n=80):
    out = []
    try:
        for line in open(path, errors="replace"):
            if re.search(pat, line):
                out.append(line.rstrip()[:400])
    except OSError:
        pass
    return out[-n:]


def run_info(work):
    runs = []
    for log in sorted(glob.glob(f"{work}/main_paircars_*.log")):
        jid = re.search(r"main_paircars_(\d+)\.log", log).group(1)
        sh = f"{work}/paircars_slurm_{jid}.sh"
        cmd = [l.strip() for l in open(sh) if l.startswith("run-mwa")] if os.path.exists(sh) else []
        inner = glob.glob(f"{work}/*/*_{jid}_target/logs")
        logs = {}
        for d in inner:
            for lf in sorted(glob.glob(f"{d}/*.log")):
                key = os.path.basename(lf)
                if key.startswith(("selfcal_", "basic_cal", "flagging", "imaging_", "modeling")):
                    logs[key] = grep(lf, r"(?i)error|fail|warn|flag|round|dynamic|DR|rms|solution|snr|"
                                         r"antenna|baseline|leakage|model|aoflagger|rflag|tfcrop", 120)
        runs.append({
            "jobid": jid, "log": log, "command": cmd,
            "mtime": os.path.getmtime(log),
            "result": grep(log, r"execution is finished|Total succeeded|Total failed|successfully executed"),
            "warnings": grep(log, r"WARNING|ERROR|Error|failed|Traceback|solely"),
            "steps": grep(log, r"Frequency averaging|Imaging frequency|Target coarse|calibrator observations are sorted|"
                               r"Calibrator solutions remains|Self-calibration remains|Selfcal measurement set list|"
                               r"selfcal_\d+_ch|Target mslist|Final image directory|Time window|Time interval"),
            "python": sorted(set(re.findall(r"/\S*envs/[^/\s]+/bin/python\S*",
                                            " ".join(open(s).read() for s in glob.glob(f"{work}/**/*.sh", recursive=True)[:20])))),
            "inner_logs": logs,
        })
    return runs


def main():
    os.makedirs(OUT, exist_ok=True)
    prods = sorted(glob.glob(f"{PR}/*.json"))
    for pj in prods:
        name = os.path.basename(pj)[:-5]
        if name == "events":
            continue
        reg = json.load(open(pj))
        o = f"{OUT}/{name}"
        os.makedirs(o, exist_ok=True)
        facts = {"product": name, "registry": reg}
        md = f"{PR}/{name}.md"
        facts["product_md"] = open(md).read() if os.path.exists(md) else None
        lm = reg.get("legacy_md")
        facts["legacy_md"] = open(lm).read() if lm and os.path.exists(lm) else None
        tag = reg.get("tag")
        if tag:
            work, out = f"{P}/work/{tag}", f"{P}/out/{tag}"
            facts["work"], facts["out"] = work, out
            facts["work_exists"], facts["out_exists"] = os.path.isdir(work), os.path.isdir(out)
            ins = f"{work}/inputs.txt"
            facts["inputs_txt"] = open(ins).read() if os.path.exists(ins) else None
            facts["runs"] = run_info(work) if os.path.isdir(work) else []
            facts["flag_summaries"] = [summary(s) for s in sorted(glob.glob(f"{out}/*/*/flag_summary/*.summary"))]
            # image dirs and maps
            imgs = {}
            for d in sorted(glob.glob(f"{out}/*/*_target/imagedir_*")):
                hpc = sorted(glob.glob(f"{d}/pbcor_hpcs/*.fits"))
                imgs[os.path.basename(d)] = {"n_hpc": len(hpc), "files": [os.path.basename(h) for h in hpc],
                                             "mtime": [os.path.getmtime(h) for h in hpc]}
                lab = os.path.basename(d).split("briggs_0.0")[-1].lstrip("_") or "nolabel"
                if (reg.get("label") in lab) or lab == "nolabel":
                    dd = f"{o}/maps_{lab}"
                    os.makedirs(dd, exist_ok=True)
                    for h in hpc:
                        if not os.path.exists(f"{dd}/{os.path.basename(h)}"):
                            shutil.copy2(h, dd)
            facts["imagedirs"] = imgs
            facts["imgdir_registry_exists"] = bool(reg.get("imgdir")) and os.path.isdir(reg["imgdir"])
            for pdf in glob.glob(f"{out}/*/*/diagnostic_plots/*.pdf"):
                shutil.copy2(pdf, f"{o}/{os.path.basename(os.path.dirname(os.path.dirname(pdf)))}__{os.path.basename(pdf)}")
            for ds in glob.glob(f"{out}/*/*_target/dynamic_spectra/*"):
                if os.path.isfile(ds) and os.path.getsize(ds) < 50e6:
                    os.makedirs(f"{o}/dynamic_spectra", exist_ok=True)
                    shutil.copy2(ds, f"{o}/dynamic_spectra/")
            # MS histories: target MS and calibrator MSs named in the command
            cmdl = facts["inputs_txt"] or ""
            hist = {}
            m = re.search(r"run-mwa-paircars (\S+)", cmdl)
            if m:
                for ms in sorted(glob.glob(f"{m.group(1)}/*.ms")):
                    real = os.path.realpath(ms)
                    hist[ms] = {"realpath": real, "history": table_history(real), "flagfrac": flag_fraction(real)}
            m = re.search(r"--cal_datadir (\S+)", cmdl)
            if m:
                for cd in m.group(1).split(","):
                    cms = sorted(glob.glob(f"{cd}/*.ms"))
                    facts.setdefault("cal_ms", {})[cd] = [os.path.basename(c) for c in cms]
                    for ms in cms:
                        if f"ch{reg.get('ch')}." in ms or ms == cms[0]:
                            real = os.path.realpath(ms)
                            hist[ms] = {"realpath": real, "history": table_history(real), "flagfrac": flag_fraction(real)}
            facts["ms_history"] = hist
        json.dump(facts, open(f"{o}/facts.json", "w"), indent=1, default=str)
        print(name, "done", flush=True)
    open(f"{OUT}/DONE", "w").write("ok\n")


if __name__ == "__main__":
    main()
