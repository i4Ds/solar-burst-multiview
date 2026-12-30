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
# Profile (30 Dec 2026): the bursts pipeline runs this same controller with
# QS_PROFILE=active (configs/active). Unset = the quiet-Sun pipeline, unchanged.
PROFILE = os.environ.get("QS_PROFILE", "quiet")
RECIPE_PATH = CONFIGS / PROFILE / "recipe.yaml"
CONTROLLER_PATH = CONFIGS / PROFILE / "controller.yaml"
CATALOGUE_PATH = CONFIGS / "quiet" / "quiet_noon_2013_2015.csv"
# Reference scans outside the noon list (the Figure 4 scan), same columns.
REFERENCE_PATH = CONFIGS / "quiet" / "reference_days.csv"
# Phase III noon days, 2024-2026 (MWAX correlator), same columns (24 Dec 2026).
PHASE3_PATH = CONFIGS / "quiet" / "quiet_noon_phase3_2024_2026.csv"
RADIO_PATH = CONFIGS / "quiet" / "quiet_noon_radio.csv"
# MWAX correlator (Phase III) from this obsid on (2021). Phase II is not in the catalogue.
MWAX_FIRST_OBSID = 1_300_000_000


def is_mwax(obsid) -> bool:
    """MWAX data: one MS per coarse channel (<obsid>_ch101.ms), Sun at 0.25 s / 160 kHz raw."""
    return int(obsid) >= MWAX_FIRST_OBSID

STATES = ("ok", "poor", "fail", "skip", "stale")

# Read-only mode (controller --dry-run): State and write_json change nothing on disk.
# A dry run used to write job ids "dry..." into the real state files, which the
# next tick then waited on (22 Dec 2026).
READONLY = False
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
    # Phase III: GOES- and radio-quiet, within 30 min of noon, calibrator within 24 h
    # (configs/quiet/README.md). None for Phase I days (no such cut in that list).
    quiet: bool | None = None

    @property
    def year(self) -> int:
        return int(self.start[:4])

    @property
    def date(self) -> str:
        return self.start[:10]


def pairs_from_channels(ch: list[int], mwax: bool = False) -> list[str]:
    """Consecutive coarse channels form a pair, as ASVO names the MS (ch84-85).
    MWAX conversions have one MS per coarse channel (ch101): then each channel is its own "pair"."""
    ch = sorted(ch)
    if mwax:
        return [str(c) for c in ch]
    out, i = [], 0
    while i < len(ch):
        if i + 1 < len(ch) and ch[i + 1] == ch[i] + 1:
            out.append(f"{ch[i]}-{ch[i + 1]}")
            i += 2
        else:
            out.append(f"{ch[i]}-{ch[i]}")
            i += 1
    return out


def _ends(pair: str) -> tuple[int, int]:
    """'84-85' -> (84, 85); an MWAX single channel '101' -> (101, 101)."""
    x = [int(v) for v in str(pair).split("-")]
    return x[0], x[-1]


def pair_mhz(pair: str) -> float:
    a, b = _ends(pair)
    return round(1.28 * (a + b) / 2, 2)


def pair_label(pair: str) -> str:
    return f"{pair_mhz(pair):.0f}"


def pair_channels(pair: str) -> list[int]:
    a, b = _ends(pair)
    return list(range(a, b + 1))


def _obsid(v: str | None) -> str | None:
    """Catalogue ids may be written as floats (1132966928.0)."""
    return str(int(float(v))) if v and v.strip() else None


def tag_prefix() -> str:
    """Prefix of P-AIRCARS run names and calibrator folders: recipe tag_prefix, default qs."""
    return str(recipe().get("tag_prefix", "qs"))


def job_prefix() -> str:
    """Prefix of Slurm job names: controller.yaml job_prefix, default qs."""
    return str(load_yaml(CONTROLLER_PATH).get("job_prefix", "qs"))


def _profile_rows() -> list[dict] | None:
    """Day rows of a profile with its own list (controller.yaml catalogue:, paths under
    configs/), or None for the quiet catalogue. Same columns as the quiet catalogue."""
    cat = load_yaml(CONTROLLER_PATH).get("catalogue")
    if not cat:
        return None
    rows: list[dict] = []
    for p in cat:
        rows += list(csv.DictReader(open(CONFIGS / p)))
    # The quiet pipeline's hand-off list (qs/activity.py), read only: days it has finished
    # (cleanup_ok) and found active. Their columns come from the quiet catalogue.
    h = load_yaml(CONTROLLER_PATH).get("handoff")
    hp = Path(str(h).format(user=user())).expanduser() if h else None
    if hp and hp.exists():
        quiet = {}
        for q in (CATALOGUE_PATH, REFERENCE_PATH, PHASE3_PATH):
            if q.exists():
                quiet.update({_obsid(r["obs_id"]): r for r in csv.DictReader(open(q))})
        for r in csv.DictReader(open(hp)):
            if r.get("cleanup_ok") == "true" and _obsid(r["obsid"]) in quiet:
                rows.append(quiet[_obsid(r["obsid"])])
    return rows


def load_catalogue(path: Path = CATALOGUE_PATH, max_dt_h: float | None = None) -> list[Day]:
    """Noon catalogue, then the reference scans (reference_days.csv). A profile with
    controller.yaml catalogue: reads its own list instead, with no quiet cut."""
    if max_dt_h is None:
        max_dt_h = recipe()["calibrators"]["max_dt_h"]
    days = []
    own = _profile_rows() if path == CATALOGUE_PATH else None
    if own is not None:
        seen: set[str] = set()
        for r in own:
            o = _obsid(r.get("obs_id"))
            if not o or o in seen or not r.get("channel_numbers_csv") or not r.get("duration"):
                continue      # rows without the observation's columns (not yet looked up) wait
            seen.add(o)
            ch = [int(x) for x in r["channel_numbers_csv"].split(",") if x.strip()]
            cal = _obsid(r.get("cal_obs_id"))
            dt = float(r["cal_dt_h"]) if r.get("cal_dt_h") else None
            if cal and (dt is None or abs(dt) > max_dt_h):
                cal = None
            d = Day(obsid=o, start=r["starttime_utc"], duration=int(float(r["duration"])),
                    channels=ch, cal=cal, cal_name=(r.get("cal_name") or None) if cal else None,
                    cal_dt_h=dt if cal else None, sun_alt=float(r.get("sun_alt") or 0))
            d.pairs = pairs_from_channels(ch, mwax=is_mwax(d.obsid))
            days.append(d)
        return days
    rows = list(csv.DictReader(open(path)))
    if path == CATALOGUE_PATH and REFERENCE_PATH.exists():
        rows += list(csv.DictReader(open(REFERENCE_PATH)))
    radio = {}
    if path == CATALOGUE_PATH and PHASE3_PATH.exists():
        rows += list(csv.DictReader(open(PHASE3_PATH)))
        if RADIO_PATH.exists():
            radio = {_obsid(r["obs_id"]): r.get("radio_quiet_scan_final") == "True"
                     for r in csv.DictReader(open(RADIO_PATH))}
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
            d.pairs = pairs_from_channels(ch, mwax=is_mwax(d.obsid))
            if is_mwax(d.obsid):
                d.quiet = (r.get("goes_quiet") == "True" and abs(float(r.get("ha_h") or 99)) <= 0.5
                           and d.cal is not None and radio.get(d.obsid, False))
            days.append(d)
    return days


def accepted_resolutions(obsid: str) -> list[tuple[float, float]]:
    """(integration s, channel kHz) a conversion of this observation may have.

    The recipe's resolution (data.time_res_s / freq_res_khz) for every observation.
    Another resolution only for the observations André names in controller.yaml
    resolution_exceptions: data already on the NAS that are not downloaded again
    (André, 21 December 2026: an exception per observation, not a general rule).
    """
    r = recipe()["data"]
    res = [(float(r["time_res_s"]), float(r["freq_res_khz"]))]
    if is_mwax(obsid):
        res = [tuple(float(x) for x in r["mwax"][role_of(obsid)]["resolution"])]
    exc = (controller_cfg().get("resolution_exceptions") or {}).get(str(obsid)) or []
    res += [(float(t), float(f)) for t, f in exc]
    return res


_SUN_IDS: set[str] = set()


def role_of(obsid) -> str:
    """'target' for a Sun observation of the catalogue, else 'calibrator'."""
    if not _SUN_IDS:
        _SUN_IDS.update(d.obsid for d in load_catalogue())
    return "target" if str(obsid) in _SUN_IDS else "calibrator"


def asvo_params(obsid) -> str:
    """ASVO conversion parameters: data.asvo_params, or data.mwax.<role>.asvo_params for MWAX."""
    r = recipe()["data"]
    return r["mwax"][role_of(obsid)]["asvo_params"] if is_mwax(obsid) else r["asvo_params"]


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
        if READONLY:
            return
        self.dir.mkdir(parents=True, exist_ok=True)
        for old in STATES:
            if old != s:
                (self.dir / f"{k}.{old}").unlink(missing_ok=True)
        tmp = self.dir / f".{k}.{s}.tmp"
        tmp.write_text(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {text}\n")
        tmp.rename(self.dir / f"{k}.{s}")

    def submitted(self, k: str, jobid: str) -> None:
        if READONLY:
            return
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / f"{k}.jobid").write_text(f"{jobid} {time.strftime('%Y-%m-%dT%H:%M:%S')}\n")
        for s in ("fail", "stale"):
            (self.dir / f"{k}.{s}").unlink(missing_ok=True)

    def attempts(self, k: str) -> int:
        p = self.dir / f"{k}.attempts"
        return int(p.read_text()) if p.exists() else 0

    def bump(self, k: str) -> int:
        n = self.attempts(k) + 1
        if READONLY:
            return n
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / f"{k}.attempts").write_text(str(n))
        return n

    def clear(self, k: str) -> None:
        if READONLY:
            return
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
    if READONLY:
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    # one temporary file per process: two jobs writing the same file at once crashed with a
    # shared name (19 Dec 2026, metrics.json.tmp not found)
    tmp = p.with_suffix(p.suffix + f".{os.getpid()}.{socket.gethostname()}.tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True, default=str))
    tmp.rename(p)


def rfi_summary(root: Path, obsid: str) -> dict:
    """Which pairs of a day ran with interference flagging (29 Dec 2026). pc_run records each run
    in metrics.json interference_flagging.<pair>; a pair without a record ran before the flagging
    existed (recipe paircars.rfi_flag, 29 Dec 2026), so without it. A day with both kinds is
    "mixed": its channels were not made with one method."""
    m = read_json(obs_dir(root, obsid) / "metrics.json") or {}
    rec = m.get("interference_flagging") or {}
    pairs = sorted((read_json(obs_dir(root, obsid) / "derive.json") or {}).get("pairs", {}), key=lambda x: int(x.split("-")[0]))
    done = [p for p in pairs if p in (m.get("paircars") or {}) or p in rec]
    on = [p for p in done if (rec.get(p) or {}).get("run_with_flagging")]
    off = [p for p in done if p not in on]
    return {"flagged": on, "not_flagged": off, "mixed": bool(on and off),
            "note": "pairs without a record ran before 29 Dec 2026, without interference flagging"}


def merge_metrics(root: Path, obsid: str, path: list[str], values: dict) -> None:
    """metrics.json[path[0]][path[1]]... .update(values); read and write under a lock,
    so jobs of different pairs finishing together do not lose each other's values."""
    p = obs_dir(root, obsid) / "metrics.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    # the lock file is in the home directory: POSIX locks there work across nodes, on the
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
