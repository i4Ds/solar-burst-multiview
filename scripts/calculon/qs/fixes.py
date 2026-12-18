"""The fix library at work (configs/quiet/fixes.yaml).

When a stage fails, the controller calls `on_fail`. It reads what the failure
left behind (the state marker, the stage log, the P-AIRCARS main log, the Slurm
end state), finds the library entries whose symptom matches, and decides:

- retry: an entry with action `retry` or `more` whose limit is not used up.
  For `more`, the larger resources are written to <state>/<key>.override.json,
  which the controller (sbatch) and pc_run read on the next submission.
- no retry: matched entries with action `none`, or no entry at all. A failure
  no entry matches is a new problem, listed in ~/qs/fixes.md for André.

After the tests of a pair (pc_qa), `on_tests` records which entries the failed
tests point to, for the page and fixes.md.

Every decision is kept in <state>/<key>.fixes.json, so a failure is looked at
once and each entry is applied at most `limit` times.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

import yaml

from qs.common import CONFIGS, State, read_json, write_json

LIB_FILE = CONFIGS / "quiet" / "fixes.yaml"


def library() -> list[dict]:
    return yaml.safe_load(LIB_FILE.read_text())


def _slurm_state(job: str) -> str:
    if not job or not job.isdigit():
        return ""
    try:
        out = subprocess.run(["sacct", "-M", "calc-cpu", "-j", job, "-n", "-X", "-o", "State"],
                             capture_output=True, text=True, timeout=60).stdout
    except Exception:  # noqa: BLE001
        return ""
    return out.split()[0] if out.split() else ""


def _texts(marker: str, paircars_work: Path | None) -> str:
    """What a failure left behind: the marker text, the stage log and the newest
    P-AIRCARS main log (last 2 MB of each)."""
    parts = [marker]
    m = re.search(r"job (\S+) .*log (\S+)", marker)
    if m:
        log = Path(m.group(2).replace("%j", m.group(1)))
        if log.exists():
            parts.append(log.read_bytes()[-2_000_000:].decode(errors="replace"))
    if paircars_work and paircars_work.exists():
        logs = sorted(paircars_work.glob("main_paircars_*.log"), key=lambda p: p.stat().st_mtime)
        if logs:
            parts.append(logs[-1].read_bytes()[-2_000_000:].decode(errors="replace"))
    return "\n".join(parts)


def match(text: str, slurm: str, tests: set[str] | None = None) -> list[dict]:
    hits = []
    for e in library():
        sym = e.get("symptom") or {}
        why = []
        for pat in sym.get("log", []):
            if re.search(pat, text):
                why.append(f"log: {pat}")
        if slurm and slurm.rstrip("+") in sym.get("slurm", []):
            why.append(f"slurm: {slurm}")
        if tests:
            t = sorted(tests & set(sym.get("tests", [])))
            if t:
                why.append("tests: " + ", ".join(t))
        if why:
            hits.append({**e, "why": why})
    return hits


def on_fail(st: State, key: str, paircars_work: Path | None = None, dry: bool = False) -> dict:
    """Look at one failed stage once. Returns the record, with `retry` True or False."""
    rec_file = st.dir / f"{key}.fixes.json"
    rec = read_json(rec_file) or {"applied": {}, "seen": []}
    marker = st.text(key, "fail")
    stamp = str((st.dir / f"{key}.fail").stat().st_mtime) if (st.dir / f"{key}.fail").exists() else marker
    if stamp in rec["seen"]:
        return rec            # this failure was already decided
    job = (re.search(r"job (\S+)", marker) or [None, ""])[1]
    slurm = "" if dry else _slurm_state(job)
    hits = match(_texts(marker, paircars_work), slurm)
    retry = False
    applied = []
    for h in hits:
        if h.get("action") not in ("retry", "more"):
            continue
        n = rec["applied"].get(h["id"], 0)
        if n >= h.get("limit", 1):
            continue
        rec["applied"][h["id"]] = n + 1
        applied.append(h["id"])
        retry = True
        if h["action"] == "more":
            ov = read_json(st.dir / f"{key}.override.json") or {}
            for k, v in (h.get("more") or {}).items():
                ov[k] = v
            write_json(st.dir / f"{key}.override.json", ov)
    rec["seen"].append(stamp)
    rec["last"] = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "marker": marker[:300], "slurm": slurm,
                   "matched": [{"id": h["id"], "title": h["title"], "why": h["why"]} for h in hits],
                   "applied": applied, "retry": retry, "new_problem": not hits}
    rec["retry"] = retry
    write_json(rec_file, rec)
    return {**rec, "fresh": True}      # decided in this call (the caller notes it once)


def on_tests(st: State, key: str, rows: list[dict]) -> list[dict]:
    """Entries the failed tests of one pair point to (recorded, no action)."""
    failed = {r["id"] for r in rows if r["status"] in ("fail", "error")}
    hits = match("", "", failed)
    write_json(st.dir / f"{key}.fixes.json", {"tests": sorted(failed),
                                              "matched": [{"id": h["id"], "title": h["title"], "why": h["why"]}
                                                          for h in hits]})
    return hits


def write_report(root: Path, out: Path) -> None:
    """~/qs/fixes.md: every entry, where it was applied or matched, and the new problems."""
    lib = library()
    used: dict[str, list[str]] = {e["id"]: [] for e in lib}
    new = []
    for f in sorted(root.glob("*/state/*.fixes.json")):
        obsid, key = f.parent.parent.name, f.name[: -len(".fixes.json")]
        r = read_json(f)
        for m in (r.get("last") or {}).get("matched", []) + r.get("matched", []):
            used.setdefault(m["id"], []).append(f"{obsid} {key}")
        last = r.get("last") or {}
        if last.get("new_problem"):
            new.append(f"| {obsid} | {key} | {last.get('slurm') or ''} | {last.get('marker', '')[:120]} |")
    rows = [f"# Fix library, {time.strftime('%Y-%m-%d %H:%M')}", "",
            "Entries of configs/quiet/fixes.yaml and where they were seen.", "",
            "| Id | Title | Kind | Action | Seen at |", "|---|---|---|---|---|"]
    for e in lib:
        where = used.get(e["id"], [])
        rows.append(f"| {e['id']} | {e['title']} | {e['kind']} | {e.get('action', 'none')} | "
                    f"{len(where)}: {', '.join(where[:6])}{' …' if len(where) > 6 else ''} |" if where else
                    f"| {e['id']} | {e['title']} | {e['kind']} | {e.get('action', 'none')} | – |")
    rows += ["", "## New problems", "", "Failures no entry matches. They are not retried; add an entry, or fix by hand.", ""]
    rows += (["| obsid | stage | Slurm | marker |", "|---|---|---|---|"] + new) if new else ["None."]
    out.write_text("\n".join(rows) + "\n")


if __name__ == "__main__":   # python -m qs.fixes <text>: which entries match
    import sys
    print(json.dumps([{"id": h["id"], "why": h["why"]} for h in match(" ".join(sys.argv[1:]), "")], indent=1))
