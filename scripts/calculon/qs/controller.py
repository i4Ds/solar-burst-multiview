#!/usr/bin/env python3
"""Quiet-Sun controller: one tick that never waits.

    python -m qs.controller [--dry-run] [--only OBSID ...]

--dry-run: read the real queue, ASVO list and state, print what this tick would
submit, and change nothing (no job, no state file, no status page, no log line).
Controller(dry=True) is the tests' simulation (fake queue and ASVO, writes to a
temporary root); it is not what --dry-run uses.

Each tick reads the state files under <root>/<obsid>/state, moves every
observation forward by whatever is possible now, submits Slurm jobs
(qs-stage.sbatch), rewrites ~/qs/status.md and ~/qs/status.json, and exits.
A stuck ASVO conversion or a long P-AIRCARS run holds up only its own
observation. qs-controller.sbatch repeats the tick every 10 min and resubmits
itself before the wall time (scrontab is disabled on calculon).

Data stages for an entity (target or calibrator):
  locate -> (asvo, polled here) -> download -> extract -> derive
Processing stages: the column modules (qs/columns), then figs, then cleanup.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import urllib.request
import sys
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qs import common, fixes  # noqa: E402
from qs.columns import all_stages  # noqa: E402
from qs.common import (  # noqa: E402
    FINAL, Day, State, asvo_options, asvo_params, controller_cfg, giant_squid, job_prefix, load_catalogue, pair_channels,
    read_json, recipe,
    recipe_hash, write_json,
)

BIN = Path(__file__).resolve().parents[1]
DATA_STAGES = ("locate", "download", "extract", "derive")
DONE = FINAL + ("fail",)    # fail counts as final once its retries are used


@dataclass
class Ctx:
    root: Path
    day: Day
    r: dict
    bin: Path
    derive: dict | None
    cal_derive: dict | None

    def pair_of_chan(self, chan: str) -> str:
        return next(p for p in self.derive["pairs"] if int(chan) in pair_channels(p))


class Controller:
    def __init__(self, dry: bool = False, only: list[str] | None = None, now: float | None = None,
                 readonly: bool = False):
        self.cfg = controller_cfg()
        self.r = recipe()
        self.root: Path = self.cfg["root"]
        self.dry = dry
        self.readonly = readonly
        common.READONLY = readonly
        self.only = set(only or [])
        self.now = now or time.time()
        self.lines: list[str] = []
        self.submitted: list[list[str]] = []
        if not readonly:
            self.cfg["status_dir"].mkdir(parents=True, exist_ok=True)
            self.cfg["logs"].mkdir(parents=True, exist_ok=True)
        self.days = load_catalogue()
        self.by_id = {d.obsid: d for d in self.days}
        self.stages = all_stages()
        self.jobs, self.cpus_used = self._squeue()
        self.asvo = None   # giant-squid list, fetched on demand

    # ------------------------------------------------------------ cluster

    def _squeue(self) -> tuple[set[str], int]:
        self.pc_running = 0     # P-AIRCARS drivers (qs-pc_self, qs-pc_xp, qs-pc_xs) running or pending
        if self.dry:
            f = os.environ.get("QS_FAKE_SQUEUE")
            ids = set(Path(f).read_text().split()) if f and Path(f).exists() else set()
            self.pc_running = int(os.environ.get("QS_FAKE_PC_RUNNING", "0"))
            self.pc_own = 0
            # QS_FAKE_SQUEUE_JOBS: lines "id name cpus" as squeue prints them (tests of the slot split)
            fj = os.environ.get("QS_FAKE_SQUEUE_JOBS")
            if fj and Path(fj).exists():
                jp = job_prefix()
                for line in Path(fj).read_text().splitlines():
                    parts = line.split()
                    pre, _, stage = parts[1].partition("-")
                    if pre in ("qs", "as") and stage in ("pc_self", "pc_xp", "pc_xs"):
                        self.pc_running += 1
                        self.pc_own += pre == jp
            return ids, 0
        out = subprocess.run(["squeue", "-M", self.cfg["slurm"]["cluster"], "-u", os.environ["USER"], "-h",
                              "-o", "%i %j %C"], capture_output=True, text=True).stdout
        ids, cpus = set(), 0
        jp = job_prefix()
        self.pc_own = 0         # of these, this pipeline's own (bursts pipeline, 30 Dec 2026)
        for line in out.splitlines():
            parts = line.split()
            if len(parts) == 3:
                ids.add(parts[0].split("_")[0])
                if parts[1].startswith(f"{jp}-"):
                    cpus += int(parts[2])
                # The Prefect server is shared by both pipelines (qs- and as- jobs): every
                # P-AIRCARS run counts against limits.paircars_runs.
                pre, _, stage = parts[1].partition("-")
                if pre in ("qs", "as") and stage in ("pc_self", "pc_xp", "pc_xs"):
                    self.pc_running += 1
                    self.pc_own += pre == jp
        return ids, cpus

    def prefect_ok(self) -> bool:
        """The login-node Prefect server answers and its database works (checked once a tick).
        While it does not, no P-AIRCARS run is started: they would all fail (19 Dec 2026)."""
        if getattr(self, "_prefect", None) is None:
            if self.dry:
                self._prefect = not os.environ.get("QS_FAKE_PREFECT_DOWN")
            else:
                url = self.cfg.get("prefect_url", "http://calc-m-001:4260/api")
                try:
                    req = urllib.request.Request(url + "/flows/filter", data=b'{"limit": 1}',
                                                 headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=60) as r:
                        self._prefect = r.status == 200
                except Exception as e:
                    self._prefect = False
                    self.note(f"Prefect server {url} not usable ({str(e)[:120]}): no P-AIRCARS run started")
        return self._prefect

    def sbatch(self, obsid: str, key: str, res_key: str, cmd: list[str]) -> str | None:
        res = dict(self.cfg["resources"][res_key])
        ov = read_json(State(self.root, obsid).dir / f"{key}.override.json") or {}
        if ov.get("mem"):        # fix library (F2): more memory on the retry
            n = int(re.match(r"\d+", res["mem"]).group()) * ov["mem"]
            res["mem"] = f"{n}{res['mem'].lstrip('0123456789')}"
        if self.cpus_used + res["cpus"] > self.cfg["limits"]["cpus"]:
            return None
        # All P-AIRCARS runs share one Prefect server. With 22 runs at once (19 Dec 2026) it
        # answered "500 Internal Server Error" and runs ended without a result (F3, F19).
        if res_key == "pc_run" and self.pc_running >= self.cfg["limits"].get("paircars_runs", 8):
            return None
        own = self.cfg["limits"].get("paircars_own")      # bursts pipeline: at most 3 of the 8
        if res_key == "pc_run" and own is not None and getattr(self, "pc_own", 0) >= own:
            return None
        if res_key == "pc_run" and not self.prefect_ok():
            return None
        log = self.cfg["logs"] / f"{obsid}_{key.replace('@', '_')}_%j.log"
        argv = ["sbatch", "-M", self.cfg["slurm"]["cluster"], "-p", self.cfg["slurm"]["partition"],
                "-n1", "-c", str(res["cpus"]), f"--mem={res['mem']}", f"--time={res['time']}",
                "-J", f"{job_prefix()}-{key.split('@')[0]}", "-o", str(log), "--parsable",
                f"--export=ALL,QS_LOG={log}", str(BIN / "qs" / "qs-stage.sbatch"),
                str(self.root), obsid, key, "--", *cmd]
        st = State(self.root, obsid)
        if self.dry or self.readonly:
            jid = f"dry{time.time_ns() % 10**12}"
            self.submitted.append(argv)
        else:
            p = subprocess.run(argv, capture_output=True, text=True)
            if p.returncode != 0:
                self.note(f"sbatch failed for {obsid} {key}: {p.stderr.strip()[:200]}")
                return None
            jid = p.stdout.strip().split(";")[0]
        st.submitted(key, jid)
        st.bump(key)
        self.cpus_used += res["cpus"]
        if res_key == "pc_run":
            self.pc_running += 1
            # count this pipeline's own run too, or one tick submits past paircars_own
            # (30 Dec 2026: the bursts pipeline submitted 8 at once against a limit of 3)
            self.pc_own = getattr(self, "pc_own", 0) + 1
        self.jobs.add(jid)
        self.note(f"submitted {obsid} {key} as {jid}")
        return jid

    def note(self, s: str) -> None:
        self.lines.append(f"{time.strftime('%Y-%m-%d %H:%M')} {s}")

    # ------------------------------------------------------------ state

    def status(self, obsid: str, key: str) -> str | None:
        """Final state, 'running', 'waiting' (failed with retries left: resubmit) or None."""
        st = State(self.root, obsid)
        s = st.get(key)
        if s == "running":
            jid = st.jobid(key)
            if jid not in self.jobs:
                st.set(key, "fail", f"job {jid} ended without a result (wall time, node failure or cancel)")
                if not self.readonly:
                    (st.dir / f"{key}.jobid").unlink(missing_ok=True)
                s = "fail"
        if s == "stale":
            return None
        if s == "fail" and st.attempts(key) <= self.cfg["limits"]["retries"] \
                and not st.text(key, "fail").split(" ", 1)[-1].startswith("mismatch"):
            # Fix library (configs/quiet/fixes.yaml): retried only if an entry says a
            # retry can help; a failure no entry matches is a new problem, not retried.
            rec = fixes.on_fail(st, key, self.paircars_work(obsid, key), dry=self.dry)
            last = rec.get("last") or {}
            if rec.get("fresh"):
                what = ", ".join(m["id"] for m in last.get("matched", [])) or "no library entry (new problem)"
                self.note(f"{obsid} {key} failed: {what}; " + ("retry" if rec["retry"] else "not retried"))
            if rec.get("retry"):
                return None
        return s

    def paircars_work(self, obsid: str, key: str) -> Path | None:
        """P-AIRCARS work folder of a pc_ stage (its main log is read by the fix library)."""
        if not key.startswith("pc_") or "@" not in key:
            return None
        from qs.steps import P, pc_tag
        return P / "work" / pc_tag(obsid, key.split("@")[1], "self")

    def stale_check(self, obsid: str) -> None:
        """Processing products of another recipe version are marked stale (re-run), data stages kept."""
        st = State(self.root, obsid)
        vf = st.dir / "recipe_version"
        cur = f"{self.r['version']} {recipe_hash()}"
        if vf.exists() and vf.read_text().split()[0] != str(self.r["version"]):
            for k, s in st.all().items():
                if k.split("@")[0] not in DATA_STAGES and s in ("ok", "poor", "fail", "skip"):
                    st.set(k, "stale", f"recipe {vf.read_text().strip()} -> {cur}")
                    if not self.readonly:
                        (st.dir / f"{k}.attempts").unlink(missing_ok=True)
            self.note(f"{obsid}: products of recipe {vf.read_text().split()[0]} marked stale")
            if not any((self.root / obsid / "raw").glob("*.ms")):
                for k in ("extract", "derive"):     # visibilities were cleaned up: extract again
                    st.clear(k)
        if not self.readonly:
            st.dir.mkdir(parents=True, exist_ok=True)
            vf.write_text(cur)

    # ------------------------------------------------------------ disk and ASVO

    def disk_ok(self) -> bool:
        lim = self.cfg["limits"]
        try:
            s = shutil.disk_usage(self.root).free / 1e12
            n = shutil.disk_usage(self.r["data"]["download_to"]).free / 1e12
        except OSError:
            return True
        ok = s >= lim["scratch_free_tb"] and n >= lim["nas_free_tb"]
        if not ok:
            self.note(f"disk floor: scratch {s:.1f} TB, NAS {n:.1f} TB free; no new data")
        return ok

    def asvo_list(self) -> dict | None:
        """All jobs of the ASVO account (giant-squid list), or None if the list
        could not be read. Read once per tick."""
        if self.asvo is None:
            f = os.environ.get("QS_FAKE_ASVO")
            if self.dry or f:
                txt = Path(f).read_text() if f and Path(f).exists() else "{}"
                self.asvo = False if txt.strip() == "UNREADABLE" else json.loads(txt)   # tests
            else:
                raw = self._giant_squid(["list", "--json"])
                try:
                    self.asvo = json.JSONDecoder().raw_decode(raw[raw.index("{"):])[0]
                except ValueError:
                    self.note(f"ASVO job list not readable: {raw.strip()[-200:]}")
                    self.asvo = False
            if self.asvo:
                self.asvo = {k: self._norm_job(v) for k, v in self.asvo.items()}
        return self.asvo if self.asvo is not False else None

    @staticmethod
    def _norm_job(v: dict) -> dict:
        """A job of giant-squid 3 (ASVO API v2 keys) in the 2.x form the controller uses:
        jobId, obsid, jobState (Ready, Error, Cancelled, Expired or the running state),
        files[].fileSize, and params (the settings ASVO stored). 2.x entries pass through."""
        if "job_state" not in v:
            return v
        files = (v.get("product") or {}).get("files") or []
        st = str(v["job_state"])
        state = {"completed": "Ready", "error": "Error", "cancelled": "Cancelled"}.get(st, st)
        if state == "Ready":
            # download links work 7 days; the end is the Expires of the signed URL
            exp = [int(m) for f in files for m in re.findall(r"[?&]Expires=(\d+)", f.get("url") or "")]
            if exp and min(exp) < time.time():
                state = "Expired"
        exp_all = [int(m) for f in files for m in re.findall(r"[?&]Expires=(\d+)", f.get("url") or "")]
        return {"jobId": v.get("job_id"), "obsid": v.get("obs_id"), "jobState": state,
                "expires": min(exp_all) if exp_all else None,
                "files": [{"fileSize": f.get("size"), "fileUrl": f.get("url")} for f in files],
                "params": v.get("job_params") or {}}

    ASVO_DONE = ("Ready", "Error", "Expired", "Cancelled")

    def asvo_running(self) -> int | None:
        """Jobs on the ASVO account not yet finished (queued or being converted),
        whoever submitted them. None if the account list could not be read."""
        jobs = self.asvo_list()
        if jobs is None:
            return None
        return sum(1 for v in jobs.values() if str(v.get("jobState")) not in self.ASVO_DONE)

    def _giant_squid(self, args: list[str]) -> str:
        env = dict(os.environ, MWA_ASVO_API_KEY=(Path.home() / ".config/mwa_asvo/api_key").read_text().strip())
        p = subprocess.run([giant_squid(), *args], capture_output=True, text=True, env=env, timeout=300)
        return p.stdout + "\n" + p.stderr

    def asvo_outstanding(self) -> int:
        n = 0
        for d in self.root.glob("*/asvo.json"):
            a = read_json(d)
            if a.get("state") in ("downloaded", "Error", "Expired", "Cancelled", "rejected"):
                continue
            if State(self.root, d.parent.name).get("download") in ("ok", "poor"):
                continue    # on the NAS already; its state may not have been updated
            n += 1
        return n

    def on_nas(self, obsid: str) -> list[str]:
        """Any data of this observation already on the NAS (tar or MS), in the search folders."""
        hits = []
        for d in self.r["data"]["search"]:
            hits += sorted(str(p) for p in Path(d).glob(f"{obsid}_*") if p.name.endswith((".tar", ".ms")))
        return hits

    def rerequest(self) -> set[str]:
        """Observations André allowed to be requested from ASVO although on the NAS."""
        return {str(x) for x in self.cfg.get("rerequest") or []}

    def asvo_step(self, obsid: str) -> str:
        """Submit or poll the ASVO conversion. Returns 'ready', 'waiting' or 'failed'."""
        p = self.root / obsid / "asvo.json"
        a = read_json(p)
        if not a:
            # Rule (André, 3 December 2026): data already on the NAS are never requested again.
            # Exceptions André named are listed in controller.yaml rerequest.
            if not self.dry and self.on_nas(obsid) and obsid not in self.rerequest():
                return "on_nas"
            # One lock for both pipelines (quiet and bursts, 30 Dec 2026), at a fixed path: the
            # account list is read again, counted and the job submitted inside it, so two ticks
            # close together cannot both see 2 running and both submit.
            lock = Path(os.environ.get("QS_ASVO_LOCK", str(Path.home() / "qs" / "locks" / "asvo.lock")))
            lock.parent.mkdir(parents=True, exist_ok=True)
            with open(lock, "a") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                self.asvo = None          # re-read the account list inside the lock
                # Rule (André, 18 December 2026): at most limits.asvo_running jobs on ASVO
                # at the same time, counted on the account itself; nothing is submitted
                # when the account cannot be read.
                running = self.asvo_running()
                if running is None or running >= self.cfg["limits"]["asvo_running"]:
                    return "waiting"
                if self.asvo_outstanding() >= self.cfg["limits"]["asvo_outstanding"] or not self.disk_ok():
                    return "waiting"
                params = asvo_params(obsid)
                if "no_rfi=true" not in params:
                    raise SystemExit("recipe asvo_params without no_rfi=true")
                opts = asvo_options(params)
                if self.dry or self.readonly:
                    job = f"9{obsid[-6:]}"
                    self.note(f"[dry] giant-squid submit-preprocess {' '.join(opts)} {obsid}")
                else:
                    out = self._giant_squid(["submit-preprocess", *opts, obsid])
                    m = re.findall(r"\b(\d{6,8})\b", out.replace(obsid, ""))
                    if not m:
                        self.note(f"ASVO submit for {obsid} refused: {out.strip()[-200:]}")
                        return "waiting"
                    job = m[-1]
                write_json(p, {"job": job, "params": params, "state": "submitted",
                               "submitted": time.strftime("%Y-%m-%dT%H:%M:%S")})
                if self.asvo:   # count it at once, so one tick cannot pass the limit
                    self.asvo[str(job)] = {"jobId": job, "obsid": obsid, "jobState": "Queued"}
                self.note(f"ASVO job {job} submitted for {obsid}")
                return "waiting"
        if a.get("state") == "downloaded":
            return "ready"
        jobs = self.asvo_list() or {}      # unreadable this tick: keep waiting
        j = jobs.get(str(a["job"])) or next(
            (v for v in jobs.values() if str(v.get("jobId")) == str(a["job"])), None)
        if j is None:
            return "waiting"
        a["state"] = j["jobState"]
        a["bytes"] = sum(f.get("fileSize") or 0 for f in (j.get("files") or []))
        # The settings ASVO stored must match the request (19 Dec 2026: no_rfi was dropped).
        # A job without no_rfi is never downloaded; the obsid waits for André.
        stored = j.get("params") or {}
        if "no_rfi=true" in a.get("params", "") and stored and stored.get("no_rfi") is not True:
            if a["state"] != "rejected":
                self.note(f"ASVO job {a['job']} for {obsid} stored no_rfi={stored.get('no_rfi')}: not used")
            a["state"] = "rejected"
            a["stored_params"] = stored
            write_json(p, a)
            return "failed"
        write_json(p, a)
        if a["state"] in ("Error", "Expired", "Cancelled"):
            return "failed"
        return "ready" if a["state"] == "Ready" else "waiting"

    DL_WARN_S = 2 * 86400     # warn, and ignore the download limit, when links end sooner
    DL_MAX_TRIES = 6          # download jobs per ASVO job (each tries giant-squid 30 times)

    def asvo_sweep(self) -> None:
        """Download every Ready ASVO job of the controller before its links expire
        (André, 28 Dec 2026). Runs first in every tick, whatever the place of its day in
        the queue: before, a Ready job was downloaded only when its day came up, and the
        queue looks only a few days ahead. A failed download is resubmitted while the
        links work (at most DL_MAX_TRIES jobs). A job that expired before its download is
        set aside (asvo.expired-<job>.json) so the day requests it again; nothing of it is
        on the NAS. Jobs whose links end within DL_WARN_S and that are not downloaded go
        to status.md (self.asvo_warn)."""
        self.asvo_warn = []
        jobs = self.asvo_list()
        if jobs is None:
            return
        now = time.time()
        for p in sorted(self.root.glob("*/asvo.json")):
            obsid = p.parent.name
            a = read_json(p)
            if not a or a.get("state") in ("downloaded", "rejected"):
                continue
            st = State(self.root, obsid)
            dl = st.get("download")
            if dl in ("ok", "poor"):
                continue
            j = jobs.get(str(a["job"]))
            if j is None:
                continue
            if j["jobState"] == "Expired":
                self.note(f"ASVO job {a['job']} for {obsid} expired before its download: set aside, requested again")
                if not self.readonly:
                    p.rename(p.with_name(f"asvo.expired-{a['job']}.json"))
                    st.clear("download")
                continue
            if j["jobState"] != "Ready":
                continue
            stored = j.get("params") or {}
            if "no_rfi=true" in a.get("params", "") and stored and stored.get("no_rfi") is not True:
                continue    # asvo_step marks it rejected; never downloaded
            left = (j.get("expires") or now + 7 * 86400) - now
            urgent = left < self.DL_WARN_S
            if urgent:
                self.asvo_warn.append(f"ASVO job {a['job']} ({obsid}): links end in {left / 3600:.0f} h, "
                                      f"not downloaded (download {dl or 'not started'})")
            if dl == "running":
                continue
            if dl == "fail":
                if st.attempts("download") >= self.DL_MAX_TRIES:
                    self.asvo_warn.append(f"ASVO job {a['job']} ({obsid}): {self.DL_MAX_TRIES} downloads failed, "
                                          f"last: {st.text('download', 'fail').strip()[-150:]}")
                    continue
                self.note(f"{obsid} download failed ({st.text('download', 'fail').strip()[-100:]}); "
                          f"resubmitted, links work {left / 86400:.1f} more days")
            if self.n_downloads() >= self.cfg["limits"]["downloads"] and not urgent:
                continue
            a["state"] = "Ready"
            a["bytes"] = sum(f.get("fileSize") or 0 for f in (j.get("files") or []))
            if not self.readonly:
                write_json(p, a)
            self.sbatch(obsid, "download", "download",
                        ["python", "-m", "qs.steps", "download", str(self.root), obsid, str(a["job"]),
                         str(a["bytes"])])

    def n_downloads(self) -> int:
        return sum(1 for f in self.root.glob("*/state/download.jobid"))

    # ------------------------------------------------------------ data stages

    def data_ready(self, obsid: str, fetch_only: bool = False) -> bool:
        """Advance the data stages of one entity; True when derive is ok."""
        st = State(self.root, obsid)
        s = {k: self.status(obsid, k) for k in DATA_STAGES}
        if s["derive"] in ("ok", "poor"):
            return True
        if any(v == "running" for v in s.values()):
            return False
        if s["derive"] == "fail":
            txt = st.text("derive", "fail")
            src = read_json(self.root / obsid / "source.json")
            # Data that do not match the recipe stay failed with the reason; they are
            # never requested again from ASVO (data on the NAS are not re-requested).
            return False
        if s["extract"] in ("ok", "poor"):
            self.sbatch(obsid, "derive", "derive", ["python", "-m", "qs.steps", "derive", str(self.root), obsid])
            return False
        if s["extract"] == "fail":
            return False
        src = read_json(self.root / obsid / "source.json")
        if s["locate"] is None and not src:
            self.sbatch(obsid, "locate", "locate", ["python", "-m", "qs.steps", "locate", str(self.root), obsid])
            return False
        if s["locate"] == "fail":
            return False
        if src.get("on_nas") and not src.get("tar") and obsid not in self.rerequest():
            return False    # on the NAS but not matching the recipe: held, never re-requested
        if src.get("tar"):
            if fetch_only:
                return False
            if self.active_extractions() < self.cfg["limits"]["days_active"] * 2 and self.disk_ok():
                self.sbatch(obsid, "extract", "extract", ["python", "-m", "qs.steps", "extract", str(self.root), obsid])
            return False
        # nothing usable on disk: ASVO
        a = self.asvo_step(obsid)
        if a == "ready" and s["download"] is None and self.n_downloads() < self.cfg["limits"]["downloads"]:
            info = read_json(self.root / obsid / "asvo.json")
            self.sbatch(obsid, "download", "download",
                        ["python", "-m", "qs.steps", "download", str(self.root), obsid, str(info["job"]),
                         str(info.get("bytes", 0))])
        if s["download"] in ("ok", "poor"):
            a = read_json(self.root / obsid / "asvo.json")
            a["state"] = "downloaded"
            write_json(self.root / obsid / "asvo.json", a)
        return False

    def active_extractions(self) -> int:
        return sum(1 for _ in self.root.glob("*/state/extract.jobid"))

    # ------------------------------------------------------------ processing stages

    def keys(self, stage, ctx: Ctx) -> list[str]:
        pairs = sorted(ctx.derive["pairs"], key=lambda p: int(p.split("-")[0]))
        if stage.scope == "pair":
            return pairs
        if stage.scope == "chan":
            return [str(c) for p in pairs for c in pair_channels(p)]
        return [""]

    def process(self, day: Day) -> dict:
        """Advance every processing stage of one day. Returns {key: state} for the status page."""
        st = State(self.root, day.obsid)
        ctx = Ctx(self.root, day, self.r, BIN, read_json(self.root / day.obsid / "derive.json") or None,
                  read_json(self.root / day.cal / "derive.json") or None if day.cal else None)
        out: dict[str, str] = {}
        runs: list[str] = []    # keys of the P-AIRCARS run stages (resources pc_run)
        newest = 0.0
        for stage in self.stages:
            for k in self.keys(stage, ctx):
                key = State.key(stage.name, k)
                if stage.resources == "pc_run":
                    runs.append(key)
                s = self.status(day.obsid, key)
                if s is None:
                    need = stage.needs(ctx, k)
                    if isinstance(need, str):
                        st.set(key, "skip", need)
                        s = "skip"
                    else:
                        dep = [(o, dk, self.status(o, dk)) for o, dk in need]
                        bad = [f"{dk} {ds}" for o, dk, ds in dep if ds in ("skip", "fail")]
                        if bad:
                            st.set(key, "skip", "upstream: " + ", ".join(bad))
                            s = "skip"
                        elif all(ds in ("ok", "poor") for _, _, ds in dep):
                            if self.sbatch(day.obsid, key, stage.resources, stage.command(ctx, k)):
                                s = "running"
                if s in FINAL or s == "fail":
                    m = (st.dir / f"{key}.{s}")
                    if m.exists():
                        newest = max(newest, m.stat().st_mtime)
                out[key] = s or "waiting"
        # A day whose P-AIRCARS runs all failed is "failed": no figures, no clean-up, its data
        # kept for a look and a rerun (1 Jan 2027, André: "Yes, change it"). Before, it went
        # figs -> cleanup -> "done" with nothing in it (21 Nov 2024 rerun: calibrator data
        # missing, all 24 runs failed in seconds, extracted data deleted). No figures either
        # while no run has succeeded yet.
        run_ok = any(out[k] in ("ok", "poor") for k in runs)
        if runs and not run_ok and all(out[k] in DONE for k in runs) and any(out[k] == "fail" for k in runs):
            if st.get("day_failed") != "fail":
                st.set("day_failed", "fail", f"all {sum(out[k] == 'fail' for k in runs)} failed P-AIRCARS runs, "
                                            f"{sum(out[k] == 'skip' for k in runs)} skipped; data kept")
                self.note(f"{day.obsid}: every P-AIRCARS run failed; day marked failed, data kept (no figs, no cleanup)")
            out["figs"] = self.status(day.obsid, "figs") or "not made"
            out["cleanup"] = "held (day failed)"
            out["day_failed"] = "fail"
            return out
        if st.get("day_failed"):
            st.clear("day_failed")      # runs were reset and one succeeded or is running again
        # figures whenever a stage finished since the last figure job (once a run has succeeded)
        fs = self.status(day.obsid, "figs")
        fmark = next((st.dir / f"figs.{x}" for x in ("ok", "fail") if (st.dir / f"figs.{x}").exists()), None)
        if fs != "running" and newest and (run_ok or not runs) and (fmark is None or fmark.stat().st_mtime < newest):
            st.clear("figs")
            self.sbatch(day.obsid, "figs", "figs", ["python", "-m", "qs.figs", str(self.root), day.obsid])
        out["figs"] = self.status(day.obsid, "figs") or "waiting"
        # clean-up when every stage is final and the figures are up to date
        if all(v in DONE for k, v in out.items() if k != "figs") and out["figs"] == "ok" \
                and self.status(day.obsid, "cleanup") is None:
            self.sbatch(day.obsid, "cleanup", "cleanup", ["python", "-m", "qs.steps", "cleanup", str(self.root), day.obsid])
        out["cleanup"] = self.status(day.obsid, "cleanup") or "waiting"
        return out

    # ------------------------------------------------------------ ordering

    def queue(self) -> list[Day]:
        gate = [str(x) for x in self.cfg["gate"]]
        if self.only:
            return [self.by_id[o] for o in self.only if o in self.by_id]
        done = {str(x) for x in self.cfg.get("done_elsewhere") or []}
        gate = [g for g in gate if g not in done]
        first = [self.by_id[g] for g in gate if g in self.by_id]
        if self.r.get("status") == "gate":
            return first
        rest = [d for d in self.days if d.obsid not in gate and d.obsid not in done]
        on_disk = {p.parent.parent.name for p in self.root.glob("*/state/extract.ok")}
        # Phase III days that are not quiet (flare, burst, far from noon, no calibrator) never run.
        rest = [d for d in rest if d.quiet is not False]
        # Years André stopped (controller.yaml skip_years; 29 Dec 2026: 2025 and 2026): no new
        # day of these years starts; days already started are finished ("finish those that you
        # have already started, including 2025-2026, dont start new ones").
        skip = {int(y) for y in self.cfg.get("skip_years") or []}
        rest = [d for d in rest if d.year not in skip or self.started(d.obsid)]
        p1 = lambda d: d.quiet is None      # Phase I: no quiet cut in that list
        groups = {
            "on_disk": lambda d: d.obsid in on_disk,
            "year_2015_with_cal": lambda d: p1(d) and d.year == 2015 and d.cal,
            "year_2014_with_cal": lambda d: p1(d) and d.year == 2014 and d.cal,
            "distant_cal": lambda d: p1(d) and d.cal is None and d.year > 2013,
            "no_cal": lambda d: p1(d),
            "phase3_quiet": lambda d: bool(d.quiet),
        }
        def build(names):
            out = []
            for g in names:
                for d in rest:
                    if d.obsid not in seen and groups[g](d):
                        out.append(d)
                        seen.add(d.obsid)
            return out
        ordered, seen = list(first), set(gate)
        main = build(self.cfg["order"])
        # Interleaved groups take every other place in the queue (26 Dec 2026, André: Phase III
        # matters most, while the Phase I catalogue keeps running).
        other = build(self.cfg.get("interleave") or [])
        for i in range(max(len(main), len(other))):
            ordered += other[i:i + 1] + main[i:i + 1]
        # Reruns (controller.yaml rerun; 31 Dec 2026, André: "rerun the 2024 days at 10 s once
        # fixed"): these days go first and pass the pause; their old products were moved aside,
        # so they start again from the NAS tars like a new day.
        rerun = [str(x) for x in self.cfg.get("rerun") or []]
        if rerun:
            ordered = [self.by_id[o] for o in rerun if o in self.by_id] + [d for d in ordered if d.obsid not in rerun]
        if self.cfg.get("pause"):
            # Pause (29 Dec 2026, André: "finish those that you are doing and then pause"):
            # only days whose P-AIRCARS work has begun go on, until their clean-up.
            ordered = [d for d in ordered if self.in_progress(d.obsid) or d.obsid in rerun]
        return ordered

    def in_progress(self, obsid: str) -> bool:
        """P-AIRCARS work has begun on the day (any pc_ stage has a state) and it is not cleaned up."""
        sd = State(self.root, obsid).dir
        return State(self.root, obsid).get("cleanup") != "ok" and sd.exists() and any(sd.glob("pc_*"))

    # ------------------------------------------------------------ tick

    def started(self, obsid: str) -> bool:
        """Processing has begun (data extracted to raw/), the day is not cleaned up and not
        failed (a failed day keeps its data but no longer takes a days_active slot)."""
        st = State(self.root, obsid)
        return (self.root / obsid / "raw").exists() and st.get("cleanup") != "ok" and st.get("day_failed") != "fail"

    def tick(self) -> dict:
        report = {}
        prefetch = ready = 0
        self.asvo_sweep()
        queue = self.queue()
        # Days already started (raw/ exists, not cleaned up) count against days_active wherever
        # they are in the queue. Counting only those met so far let every unstarted day earlier
        # in the queue start too: 45 days extracted in one day with days_active 3 (F26).
        active = sum(1 for d in queue if self.started(d.obsid))
        for day in queue:
            st = State(self.root, day.obsid)
            self.stale_check(day.obsid)
            if st.get("cleanup") in ("ok",):
                report[day.obsid] = {"phase": "done"}
                continue
            if st.get("day_failed") == "fail":
                # kept as it is, outside days_active; process() clears the mark once its runs
                # are reset by hand (then it is an ordinary started day again)
                stages = self.process(day)
                report[day.obsid] = {"phase": "failed" if stages.get("day_failed") == "fail" else "processing",
                                     **self.data_summary(day), "stages": stages}
                continue
            started = self.started(day.obsid)
            if not started and active >= self.cfg["limits"]["days_active"]:
                # Fetch ahead, independent of the processing: locate, ASVO and download for
                # the next days, no extraction. Days whose data are all here wait as "ready"
                # (at most days_ready_ahead, for the disk); they do not hold up the ASVO
                # requests of the days after them.
                tars = [read_json(self.root / o / "source.json").get("tar") for o in (day.obsid, day.cal) if o]
                if all(tars):
                    on_scratch = any(str(t).startswith(str(self.root)) for t in tars)   # NAS tars cost no disk
                    if not on_scratch or ready < self.cfg["limits"]["days_ready_ahead"]:
                        ready += on_scratch
                        report[day.obsid] = {"phase": "ready", **self.data_summary(day)}
                    else:
                        report[day.obsid] = {"phase": "queued"}
                    continue
                if prefetch < self.cfg["limits"]["asvo_outstanding"] \
                        and ready < self.cfg["limits"]["days_ready_ahead"]:
                    prefetch += 1
                    for o in filter(None, (day.obsid, day.cal)):
                        self.data_ready(o, fetch_only=True)
                    report[day.obsid] = {"phase": "fetching", **self.data_summary(day)}
                else:
                    report[day.obsid] = {"phase": "queued"}
                continue
            if not started:
                active += 1
            t_ok = self.data_ready(day.obsid)
            if day.cal:
                self.data_ready(day.cal)     # calibrator stages wait for its derive through their needs
            if not t_ok:
                report[day.obsid] = {"phase": "data", **self.data_summary(day)}
                continue
            report[day.obsid] = {"phase": "processing", **self.data_summary(day), "stages": self.process(day)}
            if report[day.obsid]["stages"].get("cleanup") == "ok":
                report[day.obsid]["phase"] = "done"
            elif report[day.obsid]["stages"].get("day_failed") == "fail":
                report[day.obsid]["phase"] = "failed"
        self.cal_cleanup(report)
        self.validation = self.validate()
        self.write_status(report)
        if not self.readonly:
            # active days for the active-Sun pipeline (qs/activity.py; written by the clean-up job)
            try:
                from qs.activity import handoff
                handoff(self.root)
            except Exception as e:  # noqa: BLE001  never stops the tick
                self.note(f"hand-off list not written: {e!r}")
        return report

    # ------------------------------------------------------------ validation

    @staticmethod
    def run_finished(work: Path, quiet_s: float = 600) -> bool:
        """A P-AIRCARS run has ended: its newest main log ends with the cluster
        closed and has not changed for quiet_s seconds."""
        logs = sorted(work.glob("main_paircars_*.log"))
        if not logs:
            return False
        last = logs[-1]
        with open(last, "rb") as f:
            f.seek(max(0, last.stat().st_size - 4000))
            tail = f.read()
        return b"Cluster closed" in tail and time.time() - last.stat().st_mtime > quiet_s

    def validate(self) -> list[str]:
        """Tests on finished runs the pipeline did not make (controller.yaml
        `validate`, the reference days). Read-only. A run is tested once it has
        finished, and again whenever the installed code changes (COMMIT)."""
        from qs.steps import P
        commit = (BIN / "COMMIT").read_text().strip() if (BIN / "COMMIT").exists() else ""
        lines = []
        for v in self.cfg.get("validate") or []:
            label, ent = v["label"], f"_validate_{v['label']}"
            st = State(self.root, ent)
            tags = sorted({p.name for g in v["runs"] for p in (P / "out").glob(g)})
            n = {"tested": 0, "running": 0, "run not finished": 0, "failed": 0}
            for tag in tags:
                key = f"qa@{tag}"
                cf = st.dir / f"{key}.commit"
                s = self.status(ent, key)
                if s in ("ok", "fail") and (not cf.exists() or cf.read_text().strip() != commit):
                    st.clear(key)
                    s = None
                if s is None:
                    if not self.run_finished(P / "work" / tag):
                        n["run not finished"] += 1
                        continue
                    if self.sbatch(ent, key, "qa_ext", ["python", "-m", "qs.steps", "qa_ext", str(self.root), ent, tag]):
                        if not self.readonly:
                            cf.write_text(commit)
                        s = "running"
                n[{"ok": "tested", "running": "running", "fail": "failed"}.get(s or "", "run not finished")] += 1
            lines.append(f"Validation {label}: {len(tags)} runs; " + ", ".join(f"{k} {x}" for k, x in n.items() if x)
                         + f". Summary ~/qs/validation/{label}.md")
        return lines

    def data_summary(self, day: Day) -> dict:
        def one(o):
            if o is None:
                return None
            a = read_json(self.root / o / "asvo.json")
            src = read_json(self.root / o / "source.json")
            held = {"held": "on the NAS, not matching the recipe; not requested again"} \
                if src.get("on_nas") and not src.get("tar") and o not in self.rerequest() else {}
            return {k: self.status(o, k) for k in DATA_STAGES} | ({"asvo": f"{a['job']} {a['state']}"} if a else {}) | held
        return {"target": one(day.obsid), "calibrator": one(day.cal), "cal": day.cal, "cal_name": day.cal_name}

    def cal_cleanup(self, report: dict) -> None:
        """Delete a calibrator's scratch MSs when no unfinished day uses it."""
        users: dict[str, list[str]] = {}
        for d in self.days:
            if d.cal:
                users.setdefault(d.cal, []).append(d.obsid)
        for cal, days in users.items():
            raw = self.root / cal / "raw"
            if not raw.exists() or not any(raw.glob("*.ms")):
                continue
            if all(State(self.root, o).get("cleanup") == "ok" or o not in report for o in days) \
                    and any(State(self.root, o).get("cleanup") == "ok" for o in days):
                if self.dry or self.readonly:
                    self.note(f"[dry] remove calibrator MSs {raw}")
                else:
                    for ms in raw.glob("*.ms"):
                        shutil.rmtree(ms, ignore_errors=True)
                    self.note(f"calibrator {cal}: scratch MSs removed")

    def asvo_line(self) -> str:
        """One line on the ASVO account for status.md, read every tick."""
        jobs = self.asvo_list()
        lim = self.cfg["limits"]["asvo_running"]
        if jobs is None:
            return "ASVO: job list not readable this tick; nothing submitted."
        run = {k: v for k, v in jobs.items() if str(v.get("jobState")) not in self.ASVO_DONE}
        line = f"ASVO: {len(run)} job(s) running (limit {lim})"
        if run:
            line += ": " + ", ".join(f"{k} {v.get('obsid', '')} {v.get('jobState')}" for k, v in sorted(run.items()))
        if len(run) > lim:
            line += f". **Over the limit of {lim}**: jobs not submitted by the controller? No new requests until below."
        return line + "."

    def write_status(self, report: dict) -> None:
        if self.readonly:
            return
        sd = self.cfg["status_dir"]
        write_json(sd / "status.json", {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "recipe": self.r["version"],
                                        "recipe_hash": recipe_hash(), "mode": self.r.get("status"),
                                        "cpus_used": self.cpus_used, "asvo_warn": getattr(self, "asvo_warn", []), "days": report})
        rows = [f"# {'Quiet-Sun' if common.PROFILE == 'quiet' else 'Bursts'} controller, {time.strftime('%Y-%m-%d %H:%M')} (recipe v{self.r['version']}, "
                f"{self.r.get('status')}), {self.cpus_used} CPUs in {job_prefix()} jobs", "",
                "| obsid | date | phase | detail |", "|---|---|---|---|"]
        for o, rep in report.items():
            if rep["phase"] == "queued":
                continue
            det = ""
            if rep["phase"] == "data":
                det = f"target {rep['target']}; cal {rep['cal']} {rep['calibrator']}"
            elif rep["phase"] == "failed":
                det = "every P-AIRCARS run failed; data kept, no figures, no clean-up (logs: ~/qs/logs)"
            elif rep["phase"] == "processing":
                cnt: dict[str, int] = {}
                for v in rep["stages"].values():
                    cnt[v] = cnt.get(v, 0) + 1
                det = ", ".join(f"{k} {v}" for k, v in sorted(cnt.items()))
            rows.append(f"| {o} | {self.by_id[o].date} | {rep['phase']} | {det} |")
        n = {}
        for rep in report.values():
            n[rep["phase"]] = n.get(rep["phase"], 0) + 1
        rows += ["", "Totals: " + ", ".join(f"{k} {v}" for k, v in sorted(n.items()))]
        warn = getattr(self, "asvo_warn", [])
        rows += ["", self.asvo_line()] + (["", "**ASVO data not downloaded, links ending soon:**", ""]
                                          + [f"- {w}" for w in warn] if warn else []) \
            + [""] * bool(getattr(self, "validation", [])) \
            + list(getattr(self, "validation", []))
        rows += ["", "## This tick", ""]
        rows += [f"- {line}" for line in self.lines] or ["- nothing new"]
        (sd / "status.md").write_text("\n".join(rows) + "\n")
        try:
            fixes.write_report(self.root, sd / "fixes.md")
        except Exception as e:  # noqa: BLE001
            self.note(f"fixes.md not written: {type(e).__name__}: {e}")
        with open(sd / "controller.log", "a") as f:
            for line in self.lines:
                f.write(line + "\n")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--only", nargs="*")
    a = p.parse_args(argv)
    c = Controller(readonly=a.dry_run, only=a.only)
    c.tick()
    for s in c.submitted:
        print("DRY", " ".join(s[s.index("--") - 3:]))
    for line in c.lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
