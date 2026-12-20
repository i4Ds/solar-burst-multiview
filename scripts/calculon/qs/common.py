"""Shared pieces of the quiet-Sun controller: configuration, catalogue, paths, state.

Nothing in this package names an observation. Every per-observation value comes
from the catalogue row (configs/quiet/quiet_noon_2013_2015.csv), the metafits or
the measurement set (derive.py).

Layout on calculon (root = /scratch/$USER/qs):

    <root>/<obsid>/state/<stage>[@<key>].{jobid,ok,poor,fail,skip,stale}
    <root>/<obsid>/raw/<obsid>_ch<a>-<b>.ms, <obsid>.metafits
    <root>/<obsid>/derive.json
    <root>/<obsid>/selfcheck/ qa/ figs/
    <root>/<obsid>/metrics.json  provenance.json

Calibrators are entities of their own (<root>/<cal_obsid>/...); a target day
refers to them.
"""
from __future__ import annotations

import csv
import fcntl
import getpass
import hashlib
import json
import os
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
# Repo layout: scripts/calculon/qs -> repo root is parents[2].
# Installed layout (~/mwa/qs/bin/qs): configs are in ~/mwa/qs/configs.
_CANDIDATES = [HERE.parents[2] / "configs", HERE.parents[1] / "configs", HERE.parent / "configs"]
CONFIGS = next((c for c in _CANDIDATES if (c / "quiet" / "recipe.yaml").exists()), _CANDIDATES[0])
RECIPE_PATH = CONFIGS / "quiet" / "recipe.yaml"
CONTROLLER_PATH = CONFIGS / "quiet" / "controller.yaml"
CATALOGUE_PATH = CONFIGS / "quiet" / "quiet_noon_2013_2015.csv"
# Reference scans outside the noon list (the Figure 4 scan), same columns.
REFERENCE_PATH = CONFIGS / "quiet" / "reference_days.csv"

STATES = ("ok", "poor", "fail", "skip", "stale")
FINAL = ("ok", "poor", "skip")


def user() -> str:
    return os.environ.get("USER") or getpass.getuser()


def load_yaml(p: Path) -> dict:
    with open(p) as f:
        return yaml.safe_load(f)


def recipe() -> dict:
    return load_yaml(RECIPE_PATH)


def recipe_hash() -> str:
    return hashlib.sha256(RECIPE_PATH.read_bytes()).hexdigest()[:12]


def controller_cfg() -> dict:
    c = load_yaml(CONTROLLER_PATH)
    if os.environ.get("QS_ROOT"):
        c["root"] = os.environ["QS_ROOT"]
    c["root"] = Path(c["root"].format(user=user())).expanduser()
    for k in ("status_dir", "logs"):
        c[k] = Path(os.environ.get(f"QS_{k.upper()}", c[k])).expanduser()
    return c


# --------------------------------------------------------------------- catalogue

@dataclass
class Day:
    obsid: str
    start: str               # ISO UTC
    duration: int            # s
    channels: list[int]
    cal: str | None
    cal_name: str | None
    cal_dt_h: float | None
    sun_alt: float
    pairs: list[str] = field(default_factory=list)

    @property
    def year(self) -> int:
        return int(self.start[:4])

    @property
    def date(self) -> str:
        return self.start[:10]


def pairs_from_channels(ch: list[int]) -> list[str]:
    """Consecutive coarse channels form a pair, as ASVO names the MS (ch84-85)."""
    ch = sorted(ch)
    out, i = [], 0
    while i < len(ch):
        if i + 1 < len(ch) and ch[i + 1] == ch[i] + 1:
            out.append(f"{ch[i]}-{ch[i + 1]}")
            i += 2
        else:
            out.append(f"{ch[i]}-{ch[i]}")
            i += 1
    return out


def pair_mhz(pair: str) -> float:
    a, b = (int(x) for x in pair.split("-"))
    return round(1.28 * (a + b) / 2, 2)


def pair_label(pair: str) -> str:
    return f"{pair_mhz(pair):.0f}"


def pair_channels(pair: str) -> list[int]:
    a, b = (int(x) for x in pair.split("-"))
    return list(range(a, b + 1))


def _obsid(v: str | None) -> str | None:
    """Catalogue ids may be written as floats (1132966928.0)."""
    return str(int(float(v))) if v and v.strip() else None


def load_catalogue(path: Path = CATALOGUE_PATH, max_dt_h: float | None = None) -> list[Day]:
    """Noon catalogue, then the reference scans (reference_days.csv)."""
    if max_dt_h is None:
        max_dt_h = recipe()["calibrators"]["max_dt_h"]
    days = []
    rows = list(csv.DictReader(open(path)))
    if path == CATALOGUE_PATH and REFERENCE_PATH.exists():
        rows += list(csv.DictReader(open(REFERENCE_PATH)))
    if True:
        for r in rows:
            ch = [int(x) for x in r["channel_numbers_csv"].split(",") if x.strip()]
            cal = _obsid(r.get("cal_obs_id"))
            dt = float(r["cal_dt_h"]) if r.get("cal_dt_h") else None
            if cal and (dt is None or abs(dt) > max_dt_h):
                cal = None
            d = Day(obsid=_obsid(r["obs_id"]), start=r["starttime_utc"], duration=int(r["duration"]),
                    channels=ch, cal=cal, cal_name=(r.get("cal_name") or None) if cal else None,
                    cal_dt_h=dt if cal else None, sun_alt=float(r["sun_alt"] or 0))
            d.pairs = pairs_from_channels(ch)
            days.append(d)
    return days


def accepted_resolutions(obsid: str) -> list[tuple[float, float]]:
    """(integration s, channel kHz) a conversion of this observation may have.

    Targets: the requested resolution, and on the NAS also the resolutions in
    recipe data.target_also_accept_on_nas (locate only searches the NAS and the
    ASVO download folder, and ASVO downloads have the requested resolution).
    Calibrators also accept the extra
    resolutions in recipe data.calibrator_also_accept: their bandpass is one
    solution over the whole scan, so coarser averaging does not change it, and
    existing tars can be used without a new ASVO conversion.
    """
    r = recipe()["data"]
    res = [(float(r["time_res_s"]), float(r["freq_res_khz"]))]
    res += [(float(t), float(f)) for t, f in r.get("target_also_accept_on_nas", [])]
    if obsid in {d.cal for d in load_catalogue() if d.cal}:
        res += [(float(t), float(f)) for t, f in r.get("calibrator_also_accept", [])]
    # André's exceptions for single observations (controller.yaml resolution_exceptions)
    exc = (controller_cfg().get("resolution_exceptions") or {}).get(str(obsid)) or []
    res += [(float(t), float(f)) for t, f in exc]
    return res


def resolution_ok(int_s: float | None, chan_khz: float | None, accepted: list[tuple[float, float]]) -> bool:
    """True if (int_s, chan_khz) matches one accepted pair within 1 %."""
    if int_s is None or chan_khz is None:
        return False
    return any(abs(int_s - t) <= 0.01 * t and abs(chan_khz - f) <= 0.01 * f for t, f in accepted)


# --------------------------------------------------------------------- state

class State:
    """Marker files for one entity (target day or calibrator)."""

    def __init__(self, root: Path, obsid: str):
        self.dir = Path(root) / obsid / "state"

    @staticmethod
    def key(stage: str, sub: str | None = None) -> str:
        return stage if not sub else f"{stage}@{sub}"

    def get(self, k: str) -> str | None:
        """ok/poor/fail/skip/stale, 'running' if a job id is recorded and no result, or None."""
        for s in STATES:
            if (self.dir / f"{k}.{s}").exists():
                return s
        if (self.dir / f"{k}.jobid").exists():
            return "running"
        return None

    def jobid(self, k: str) -> str | None:
        p = self.dir / f"{k}.jobid"
        return p.read_text().split()[0] if p.exists() else None

    def text(self, k: str, s: str) -> str:
        p = self.dir / f"{k}.{s}"
        return p.read_text() if p.exists() else ""

    def set(self, k: str, s: str, text: str = "") -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        for old in STATES:
            if old != s:
                (self.dir / f"{k}.{old}").unlink(missing_ok=True)
        tmp = self.dir / f".{k}.{s}.tmp"
        tmp.write_text(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {text}\n")
        tmp.rename(self.dir / f"{k}.{s}")

    def submitted(self, k: str, jobid: str) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / f"{k}.jobid").write_text(f"{jobid} {time.strftime('%Y-%m-%dT%H:%M:%S')}\n")
        for s in ("fail", "stale"):
            (self.dir / f"{k}.{s}").unlink(missing_ok=True)

    def attempts(self, k: str) -> int:
        p = self.dir / f"{k}.attempts"
        return int(p.read_text()) if p.exists() else 0

    def bump(self, k: str) -> int:
        n = self.attempts(k) + 1
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / f"{k}.attempts").write_text(str(n))
        return n

    def clear(self, k: str) -> None:
        for p in self.dir.glob(f"{k}.*"):
            p.unlink(missing_ok=True)

    def all(self) -> dict[str, str]:
        out: dict[str, str] = {}
        if not self.dir.exists():
            return out
        for p in self.dir.iterdir():
            if p.name.startswith("."):
                continue
            k, _, ext = p.name.rpartition(".")
            if ext in STATES or ext == "jobid":
                out[k] = self.get(k) or ""
        return out


# --------------------------------------------------------------------- products

def obs_dir(root: Path, obsid: str) -> Path:
    return Path(root) / obsid


def read_json(p: Path) -> dict:
    return json.loads(p.read_text()) if p.exists() else {}


def giant_squid() -> str:
    """The giant-squid command. 3.0.1 (ASVO API v2), from its Python package in a venv: the
    2.5.0 in the MWA image sent no_rfi in a form the new ASVO API ignores (19 Dec 2026: jobs
    1151441/2 stored no_rfi false), and the 3.0.1 binary needs a newer glibc than the nodes have."""
    return os.environ.get("QS_GIANT_SQUID", str(Path.home() / "mwa/giant-squid-3.0.1/venv/bin/giant-squid"))


def asvo_options(params: str) -> list[str]:
    """Recipe asvo_params (key=value,...) as giant-squid 3 options: no_rfi=true -> --no-rfi,
    avg_time_res=0.5 -> --avg-time-res 0.5."""
    out = []
    for kv in params.split(","):
        k, v = kv.split("=", 1)
        opt = "--" + k.strip().replace("_", "-")
        out += [opt] if v.strip().lower() == "true" else [opt, v.strip()]
    return out


def write_json(p: Path, data: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    # one temporary file per process: two jobs writing the same file at once crashed with a
    # shared name (19 Dec 2026, metrics.json.tmp not found)
    tmp = p.with_suffix(p.suffix + f".{os.getpid()}.{socket.gethostname()}.tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True, default=str))
    tmp.rename(p)


def merge_metrics(root: Path, obsid: str, path: list[str], values: dict) -> None:
    """metrics.json[path[0]][path[1]]... .update(values); read and write under a lock,
    so jobs of different pairs finishing together do not lose each other's values."""
    p = obs_dir(root, obsid) / "metrics.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    # the lock file sits in the home directory: POSIX locks there work across nodes, on the
    # scratch file system they may not
    lock = Path(os.environ.get("QS_LOCKS", Path.home() / "qs" / "locks")) / f"{obsid}.metrics.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "w") as lk:
        fcntl.lockf(lk, fcntl.LOCK_EX)
        m = read_json(p)
        d = m
        for k in path:
            d = d.setdefault(k, {})
        d.update(values)
        m["recipe_version"] = recipe()["version"]
        m["recipe_hash"] = recipe_hash()
        write_json(p, m)


def git_commit() -> str:
    stamp = HERE.parent / "COMMIT"
    if stamp.exists():
        return stamp.read_text().strip()
    try:
        return subprocess.run(["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def provenance(root: Path, obsid: str, stage: str, extra: dict | None = None) -> None:
    p = obs_dir(root, obsid) / "provenance.json"
    m = read_json(p)
    m[stage] = {
        "recipe_version": recipe()["version"],
        "recipe_hash": recipe_hash(),
        "commit": git_commit(),
        "host": os.uname().nodename,
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        **(extra or {}),
    }
    write_json(p, m)
