"""Dry-run tests of the controller's state machine on fake state (laptop, no Slurm).

    cd scripts/calculon && python -m qs.test_controller

Scenarios: one day through every stage; a day without calibrator; a stuck ASVO
job does not hold up other days; a failed stage is retried once when the fix
library says so, and then blocks only its own successors; an unknown failure is
not retried; out of memory gets more memory; a recipe change marks products
stale; at most 3 ASVO jobs run on the account; every Ready ASVO job
is downloaded before its links expire.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def fake_derive(root: Path, obsid: str, pairs: list[str]) -> None:
    d = {"obsid": obsid, "metafits": f"{root}/{obsid}/raw/{obsid}.metafits", "datedir": "20151201",
         "mid": "2015-12-01T03:51:00", "sun": {"ra_deg": 247.0, "dec_deg": -21.8, "p_angle_deg": 16.2,
                                              "radius_arcsec": 970.0},
         "pairs": {p: {"trange": "2015/12/01/03:48:55~2015/12/01/03:53:34", "tres_s": 279, "refant": "Tile011",
                       "t_first": "2015-12-01T03:48:54.5", "t_last": "2015-12-01T03:53:34.5",
                       "resolution_ok": True, "no_rfi": True, "freq_mhz": [107.0]} for p in pairs}}
    (root / obsid).mkdir(parents=True, exist_ok=True)
    (root / obsid / "derive.json").write_text(json.dumps(d))
    (root / obsid / "raw").mkdir(exist_ok=True)


def run(tmp: Path, only=None, squeue=(), gate=None, ready_ahead=6, pause=False):
    from qs.controller import Controller
    (tmp / "squeue").write_text(" ".join(squeue))
    os.environ["QS_FAKE_SQUEUE"] = str(tmp / "squeue")
    c = Controller(dry=True, only=only)
    c.cfg["limits"]["asvo_outstanding"] = 3     # test the logic, not the live (possibly paused) limit
    c.cfg["limits"]["asvo_running"] = 3
    c.cfg["limits"]["days_active"] = 3
    c.cfg["limits"]["days_ready_ahead"] = ready_ahead
    c.cfg["pause"] = pause                      # live config may be paused
    c.cfg["skip_years"] = []
    c.cfg["rerun"] = []                         # live config may list rerun days
    if gate is not None:
        c.cfg["gate"] = gate
        c.cfg["done_elsewhere"] = []
    rep = c.tick()
    return c, rep


def mark(root, obsid, key, s="ok"):
    from qs.common import State
    st = State(root, obsid)
    st.set(key, s, "test")
    (st.dir / f"{key}.jobid").unlink(missing_ok=True)


def failed_day_check() -> None:
    """A day whose P-AIRCARS runs all fail is marked "failed": no figures, no clean-up, data
    kept, no days_active slot; resetting a run makes it an ordinary day again (1 Jan 2027).
    Runs under the profile in QS_PROFILE, on a fresh QS_ROOT."""
    from qs.common import State, load_catalogue
    root = Path(os.environ["QS_ROOT"])
    day = next(d for d in load_catalogue() if d.cal)
    sun, cal = day.obsid, day.cal
    pairs = ["84-85", "125-126"] if os.environ.get("QS_PROFILE", "quiet") != "active" else ["101", "125"]
    tmp = root.parent
    for o in (sun, cal):
        for k in ("locate", "extract", "derive"):
            mark(root, o, k)
        (root / o / "source.json").parent.mkdir(parents=True, exist_ok=True)
        (root / o / "source.json").write_text(json.dumps({"tar": f"/nas/{o}_1_ms.tar"}))
        fake_derive(root, o, pairs)
    os.environ["QS_FAKE_PC_RUNNING"] = "0"
    c, rep = run(tmp, only=[sun])
    runs = [k for k, v in rep[sun]["stages"].items() if k.startswith("pc_self@") and v == "running"]
    assert len(runs) == len(pairs), rep[sun]
    for k in runs:
        mark(root, sun, k, "fail")
        (State(root, sun).dir / f"{k}.attempts").write_text("9")      # retries used
    c, rep = run(tmp, only=[sun])
    subs = [" ".join(a) for a in c.submitted]
    assert rep[sun]["phase"] == "failed", rep[sun]
    assert not any(" figs" in a or "cleanup" in a for a in subs), subs
    assert State(root, sun).get("day_failed") == "fail" and (root / sun / "raw").exists()
    assert not c.started(sun), "a failed day takes no days_active slot"
    c, rep = run(tmp, only=[sun])                                           # stays failed, still nothing
    assert rep[sun]["phase"] == "failed" and not any(" figs" in " ".join(a) or "cleanup" in " ".join(a)
                                                    for a in c.submitted)
    for k in list(State(root, sun).dir.glob("pc_*")):                       # runs reset by hand
        k.unlink()
    c, rep = run(tmp, only=[sun])
    assert State(root, sun).get("day_failed") is None, "mark cleared after a reset"
    assert any("pc_self" in " ".join(a) for a in c.submitted), "runs submitted again"
    print(f"failed day OK ({os.environ.get('QS_PROFILE', 'quiet')}): marked failed, no figs/cleanup, data kept, reset works")


def default_identity() -> None:
    """Without QS_PROFILE the quiet pipeline is exactly as before the bursts profile
    (30 Dec 2026): config paths, run names, calibrator folders, job names, columns, list."""
    import csv
    import subprocess
    import sys
    from qs import common
    from qs.columns import COLUMNS, columns, paircars
    from qs.steps import pc_tag
    assert "QS_PROFILE" not in os.environ
    assert common.PROFILE == "quiet"
    assert common.RECIPE_PATH == common.CONFIGS / "quiet" / "recipe.yaml"
    assert common.CONTROLLER_PATH == common.CONFIGS / "quiet" / "controller.yaml"
    v = common.recipe()["version"]
    assert common.tag_prefix() == "qs" and common.job_prefix() == "qs"
    assert pc_tag("1132976944", "84-85", "self") == f"qs{v}_1132976944_ch84-85"
    assert f"{common.tag_prefix()}_1132966928_ch84-85" == "qs_1132966928_ch84-85"     # CALDIR
    assert columns() == COLUMNS == [paircars]
    n = sum(1 for p in (common.CATALOGUE_PATH, common.REFERENCE_PATH, common.PHASE3_PATH)
            for _ in csv.DictReader(open(p)))
    assert len(common.load_catalogue()) == n, (len(common.load_catalogue()), n)
    # the bursts profile, in its own process (the profile is read at import)
    code = ("from qs import common; from qs.columns import columns; from qs.steps import pc_tag; "
            "print(common.PROFILE, common.tag_prefix(), common.job_prefix(), pc_tag('1416628816','101','self'), "
            "[m.__name__ for m in columns()], len(common.load_catalogue()))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env=dict(os.environ, QS_PROFILE="active"), cwd=Path(__file__).resolve().parents[1]).stdout.split()
    assert out[:4] == ["active", "as", "as", "as1_1416628816_ch101"], out
    assert int(out[-1]) > 0, out
    print("default identity OK; bursts profile:", " ".join(out))


def main() -> int:
    default_identity()
    tmp = Path(tempfile.mkdtemp(prefix="qs-test-"))
    root = tmp / "root"
    os.environ.update(QS_ROOT=str(root), QS_STATUS_DIR=str(tmp / "status"), QS_LOGS=str(tmp / "logs"),
                      USER=os.environ.get("USER", "test"), QS_FAKE_ASVO=str(tmp / "asvo.json"))
    from qs.common import State, load_catalogue
    days = {d.obsid: d for d in load_catalogue()}
    sun, cal = "1132976944", days["1132976944"].cal
    pairs = ["84-85", "125-126"]

    # 0. every YAML file the controller reads must parse (a colon in fixes.yaml broke all ticks on 20 Dec)
    import yaml
    repo = Path(__file__).resolve().parents[3]
    for f in [repo / "configs/quiet/fixes.yaml", repo / "configs/quiet/recipe.yaml",
              repo / "configs/quiet/controller.yaml", repo / "configs/qa/limits.yaml"]:
        if f.exists():
            yaml.safe_load(f.read_text())
    from qs import fixes as _fx
    if hasattr(_fx, "load"):
        _fx.load()

    # 1. fresh: locate for target and calibrator
    c, rep = run(tmp, only=[sun])
    keys = [s[s.index("--") - 1] for s in c.submitted]
    assert all(a[a.index("-J") + 1].startswith("qs-") for a in c.submitted), "job names must stay qs-"
    assert keys == ["locate", "locate"], keys

    # 2. locate found a tar for both -> extract (jobs from step 1 have ended)
    for o in (sun, cal):
        mark(root, o, "locate")
        (root / o / "source.json").write_text(json.dumps({"tar": f"/nas/{o}_1_ms.tar"}))
    c, rep = run(tmp, only=[sun])
    assert [s[s.index("--") - 1] for s in c.submitted] == ["extract", "extract"]

    # 3. derive ok -> P-AIRCARS per pair (the only column); check and tests wait for it
    for o in (sun, cal):
        mark(root, o, "extract")
        mark(root, o, "derive")
        fake_derive(root, o, pairs)
    # at most limits.paircars_runs P-AIRCARS runs at once (one Prefect server)
    os.environ["QS_FAKE_PC_RUNNING"] = "8"
    c, rep = run(tmp, only=[sun])
    assert not any("pc_self" in " ".join(s) for s in c.submitted), "limit reached: no P-AIRCARS run"
    c.pc_running, c.cfg["limits"]["paircars_runs"] = 7, 8
    assert c.sbatch("999", "pc_self@1-2", "pc_run", ["true"]) and not c.sbatch("999", "pc_self@3-4", "pc_run", ["true"])
    os.environ["QS_FAKE_PC_RUNNING"] = "0"
    os.environ["QS_FAKE_PREFECT_DOWN"] = "1"
    c, rep = run(tmp, only=[sun])
    assert not any("pc_self" in " ".join(s) for s in c.submitted), "Prefect down: no P-AIRCARS run"
    del os.environ["QS_FAKE_PREFECT_DOWN"]
    c, rep = run(tmp, only=[sun])
    got = sorted(s[s.index("--") - 1] for s in c.submitted)
    want = sorted(f"pc_self@{p}" for p in pairs)
    assert got == want, got
    assert not any(k.startswith(("casa", "rapthor")) for k in rep[sun]["stages"]), rep[sun]["stages"]

    # 4. a job that vanished without a result -> fail; fix library F19 says retry, once
    k4 = "pc_self@84-85"
    jid = State(root, sun).jobid(k4)
    c, rep = run(tmp, only=[sun], squeue=[State(root, sun).jobid(k) for k in want if k != k4])
    assert any(k4 in s for s in c.submitted), "retry expected"
    assert any("F19" in l and "retry" in l for l in c.lines), c.lines
    assert State(root, sun).jobid(k4) != jid
    c, rep = run(tmp, only=[sun], squeue=[State(root, sun).jobid(k) for k in want if k != k4])
    assert State(root, sun).get(k4) == "fail"
    assert rep[sun]["stages"]["pc_qa@84-85"] == "skip", rep[sun]["stages"]

    # 5. the other pair: P-AIRCARS ok -> the cross-hand phase fit over the day (every first run
    #    is final; 84-85 failed), then the calibrator check, then the tests; poor counts as done
    mark(root, sun, "pc_self@125-126")
    c, rep = run(tmp, only=[sun])
    assert any(s[s.index("--") - 1] == "pc_xfit" for s in c.submitted), c.submitted
    assert not any("pc_check@125-126" in s for s in c.submitted), "check waits for the fit"
    mark(root, sun, "pc_xfit")
    (root / sun / "xfit.json").write_text(json.dumps({"applied": False, "reason": "P-AIRCARS fitted it"}))
    c, rep = run(tmp, only=[sun])
    assert rep[sun]["stages"]["pc_xp@125-126"] == "skip", rep[sun]["stages"]
    # 5b. the cross-hand phase checked on the Sun (F25) before the check and the tests;
    #     here the Sun cannot tell -> no rerun
    assert any(s[s.index("--") - 1] == "pc_xsun" for s in c.submitted), c.submitted
    assert not any("pc_check@125-126" in s for s in c.submitted), "check waits for the Sun check"
    mark(root, sun, "pc_xsun")
    (root / sun / "xsun.json").write_text(json.dumps({"rerun": [], "pairs": {"125-126": {"verdict": "not measurable"}}}))
    c, rep = run(tmp, only=[sun])
    assert any("pc_check@125-126" in s for s in c.submitted), c.submitted
    assert rep[sun]["stages"]["pc_xs@125-126"] == "skip", rep[sun]["stages"]
    mark(root, sun, "pc_check@125-126", "poor")
    c, rep = run(tmp, only=[sun])
    assert any("pc_qa@125-126" in s for s in c.submitted), c.submitted
    assert State(root, sun).get("figs") is not None, "figures should have been requested by now"

    # 6. everything final -> clean-up after the figures
    st = State(root, sun)
    got = []
    for _ in range(3):
        for k, v in st.all().items():
            if v == "running":
                mark(root, sun, k)
        c, rep = run(tmp, only=[sun])
        got += [s[s.index("--") - 1] for s in c.submitted]
    assert "cleanup" in got, (got, st.all())

    # 6b. wide calibrator channels: the fit was applied -> each pair runs again (pc_xp, counted
    #     as a P-AIRCARS run), and the check and tests wait for that second run
    xs = "1111376776"
    xc = days[xs].cal
    for o in (xs, xc):
        for k in ("locate", "extract", "derive"):
            mark(root, o, k)
        fake_derive(root, o, pairs)
    for p in pairs:
        mark(root, xs, f"pc_self@{p}")
    mark(root, xs, "pc_xfit")
    (root / xs / "xfit.json").write_text(json.dumps({"applied": True, "pairs": {p: {"max_dev_deg": 99} for p in pairs}}))
    c, rep = run(tmp, only=[xs])
    got = sorted(s[s.index("--") - 1] for s in c.submitted if s[s.index("--") - 1] != "figs")
    assert got == sorted(f"pc_xp@{p}" for p in pairs), got
    assert all(r[r.index("-J") + 1] == "qs-pc_xp" for r in c.submitted if "pc_xp@" in " ".join(r))
    assert c.pc_running == len(pairs), c.pc_running
    mark(root, xs, "pc_xp@84-85")
    c, rep = run(tmp, only=[xs], squeue=[State(root, xs).jobid("pc_xp@125-126")])
    got = [s[s.index("--") - 1] for s in c.submitted]
    assert not any(g.startswith(("pc_check", "pc_xsun")) for g in got), "the Sun check waits for every pair"
    mark(root, xs, "pc_xp@125-126")
    c, rep = run(tmp, only=[xs])
    got = [s[s.index("--") - 1] for s in c.submitted]
    assert "pc_xsun" in got and not any(g.startswith("pc_check") for g in got), got
    # the Sun says 84-85 has the wrong phase -> run again (pc_xs, a P-AIRCARS run); 125-126 goes on
    mark(root, xs, "pc_xsun")
    (root / xs / "xsun.json").write_text(json.dumps({"rerun": ["84-85"], "pairs": {
        "84-85": {"verdict": "rerun"}, "125-126": {"verdict": "confirmed"}}}))
    c, rep = run(tmp, only=[xs])
    got = [s[s.index("--") - 1] for s in c.submitted]
    assert "pc_xs@84-85" in got and "pc_check@125-126" in got and "pc_check@84-85" not in got, got
    assert all(r[r.index("-J") + 1] == "qs-pc_xs" for r in c.submitted if "pc_xs@" in " ".join(r))
    mark(root, xs, "pc_xs@84-85")
    c, rep = run(tmp, only=[xs])
    assert "pc_check@84-85" in [s[s.index("--") - 1] for s in c.submitted], c.submitted
    # a day held from the fit (pc_xfit marked skip by hand): checks on the first run
    hs = "1133581016"
    hc = days[hs].cal
    for o in (hs, hc):
        for k in ("locate", "extract", "derive"):
            mark(root, o, k)
        fake_derive(root, o, pairs)
    for p in pairs:
        mark(root, hs, f"pc_self@{p}")
    mark(root, hs, "pc_xfit", "skip")
    mark(root, hs, "pc_xsun", "skip")
    c, rep = run(tmp, only=[hs], gate=[hs])
    got = sorted(s[s.index("--") - 1] for s in c.submitted if s[s.index("--") - 1] != "figs")
    assert got == sorted(f"pc_check@{p}" for p in pairs), got
    assert all(rep[hs]["stages"][f"pc_xp@{p}"] == "skip" for p in pairs), rep[hs]["stages"]

    # 7. a day without calibrator: self-calibration only, no calibrator check
    nocal = next(o for o, d in days.items() if d.cal is None and d.year == 2013)
    mark(root, nocal, "locate")
    mark(root, nocal, "extract")
    mark(root, nocal, "derive")
    fake_derive(root, nocal, ["62-63"])
    c, rep = run(tmp, only=[nocal])
    s = rep[nocal]["stages"]
    assert s["pc_check@62-63"] == "skip" and s["pc_self@62-63"] == "running" and s["pc_qa@62-63"] == "waiting", s

    # 8. stuck ASVO for one day does not hold another
    a, b = "1133236216", "1133149192"
    for o in (a, days[a].cal):
        mark(root, o, "locate")
        (root / o / "source.json").write_text(json.dumps({"tar": None}))
    (tmp / "asvo.json").write_text(json.dumps({}))
    c, rep = run(tmp, only=[a, b])
    assert (root / a / "asvo.json").exists()
    assert any(s[s.index("--") - 1] == "locate" for s in c.submitted if b in s or days[b].cal in s)
    job = json.loads((root / a / "asvo.json").read_text())["job"]
    (tmp / "asvo.json").write_text(json.dumps({job: {"jobId": int(job), "obsid": int(a), "jobState": "Preprocessing",
                                                     "jobType": "Conversion", "files": []}}))
    c, rep = run(tmp, only=[a, b])
    assert rep[a]["phase"] == "data" and json.loads((root / a / "asvo.json").read_text())["state"] == "Preprocessing"

    # 8b. giant-squid 3 job list (API v2 keys); a job that ASVO stored without no_rfi is not used
    from qs.common import asvo_options
    assert asvo_options("output=ms,avg_time_res=0.5,no_rfi=true") == ["--output", "ms", "--avg-time-res", "0.5", "--no-rfi"]
    v3 = {"job_id": int(job), "obs_id": int(a), "job_state": "completed", "job_type": "conversion",
          "job_params": {"no_rfi": False, "avg_time_res": 0.5},
          "product": {"files": [{"size": 10, "url": f"https://x/{a}_{job}_ms.tar?Expires=9999999999"}]}}
    (tmp / "asvo.json").write_text(json.dumps({job: v3}))
    c, rep = run(tmp, only=[a, b])
    st8 = json.loads((root / a / "asvo.json").read_text())
    assert st8["state"] == "rejected" and st8["stored_params"]["no_rfi"] is False, st8
    assert not any("download" in " ".join(x) for x in c.submitted if a in x), "rejected job must not be downloaded"
    assert any("stored no_rfi=False" in l for l in c.lines), c.lines
    # the same job with no_rfi stored: ready, downloaded
    st8.update(state="Preprocessing"); st8.pop("stored_params")
    (root / a / "asvo.json").write_text(json.dumps(st8))
    v3["job_params"]["no_rfi"] = True
    (tmp / "asvo.json").write_text(json.dumps({job: v3}))
    c, rep = run(tmp, only=[a, b])
    assert json.loads((root / a / "asvo.json").read_text())["state"] == "Ready"
    assert any(x[x.index("--") - 1] == "download" for x in c.submitted if a in x), c.submitted

    # 9. recipe version change marks processing products stale, keeps data stages
    vf = State(root, sun).dir / "recipe_version"
    vf.write_text("0 old")
    c, rep = run(tmp, only=[sun])
    assert State(root, sun).get("locate") == "ok"
    assert any("stale" in l for l in c.lines), c.lines

    # 10. data on the NAS that do not match the recipe: held, never requested from ASVO
    h = next(o for o, d in days.items() if d.year == 2014 and d.cal)
    mark(root, h, "locate")
    (root / h / "source.json").write_text(json.dumps({"tar": None, "on_nas": [f"/nas/{h}_1_ms.tar"]}))
    c, rep = run(tmp, only=[h])
    assert not (root / h / "asvo.json").exists(), "held day must not go to ASVO"
    assert not any(h in " ".join(x) for x in c.submitted), c.submitted

    # 11. at most 3 ASVO jobs running on the account, whoever submitted them;
    #     nothing submitted when the account list cannot be read
    n = next(o for o, d in days.items() if d.year == 2015 and d.cal and o not in (a, b, sun)
             and not (root / o / "asvo.json").exists())
    for o in (n, days[n].cal):
        mark(root, o, "locate")
        (root / o / "source.json").write_text(json.dumps({"tar": None}))
    others = {str(900 + i): {"jobId": 900 + i, "obsid": 1, "jobState": st, "files": []}
              for i, st in enumerate(["Queued", "Processing", "Preprocessing", "Ready", "Error"])}
    (tmp / "asvo.json").write_text(json.dumps(others))
    c, rep = run(tmp, only=[n])
    assert not (root / n / "asvo.json").exists(), "3 jobs running: no new ASVO request"
    assert any("3 job(s) running (limit 3)" in l for l in (Path(c.cfg["status_dir"]) / "status.md").read_text().splitlines())
    (tmp / "asvo.json").write_text("UNREADABLE")
    c, rep = run(tmp, only=[n])
    assert not (root / n / "asvo.json").exists(), "account unreadable: no new ASVO request"
    del others["900"]
    (tmp / "asvo.json").write_text(json.dumps(others))
    c, rep = run(tmp, only=[n])
    assert (root / n / "asvo.json").exists(), "2 running: one new request allowed"

    # 12. a failure no library entry matches: not retried, listed as a new problem
    st7 = State(root, nocal)
    st7.set("pc_self@62-63", "fail", "job 4242 rc 1 3.0 min log /nonexistent/x_%j.log")
    (st7.dir / "pc_self@62-63.jobid").unlink(missing_ok=True)
    c, rep = run(tmp, only=[nocal])
    assert not any("pc_self@62-63" in s for s in c.submitted), "unknown failure must not be retried"
    assert rep[nocal]["stages"]["pc_self@62-63"] == "fail"
    fx = (Path(c.cfg["status_dir"]) / "fixes.md").read_text()
    assert "## New problems" in fx and nocal in fx, fx

    # 13. out of memory (F2): retried once with twice the memory, and P-AIRCARS --mem_frac 0.20
    o13 = next(o for o, d in days.items() if d.cal is None and d.year == 2013 and o != nocal)
    for k in ("locate", "extract", "derive"):
        mark(root, o13, k)
    fake_derive(root, o13, ["62-63"])
    log = tmp / "logs" / "oom_%j.log"
    (tmp / "logs" / "oom_77.log").write_text("slurmstepd: error: Detected 1 oom-kill event(s)")
    st13 = State(root, o13)
    st13.set("pc_self@62-63", "fail", f"job 77 rc 1 9.0 min log {log}")
    st13.bump("pc_self@62-63")
    c, rep = run(tmp, only=[o13])
    sub = [s for s in c.submitted if "pc_self@62-63" in s]
    assert sub and "--mem=16G" in sub[0], sub   # pc_run 8G (29 Dec 2026), doubled
    from qs.steps import _pc_options
    assert "--mem_frac 0.2" in _pc_options(root, o13, "pc_self@62-63"), _pc_options(root, o13, "pc_self@62-63")

    # 14. fetch ahead is independent of processing: 3 days processing, 2 downloaded and
    #     waiting; the days after them still get their ASVO requests
    used = {sun, cal, nocal, o13}
    q = [d for d in days.values() if d.cal and d.obsid not in used and d.cal not in used][:8]
    assert len({d.cal for d in q}) == len(q), "test needs distinct calibrators"
    for d in q[:3]:                                        # processing
        for o in (d.obsid, d.cal):
            for k in ("locate", "extract", "derive"):
                mark(root, o, k)
            fake_derive(root, o, ["84-85"])
    for d in q[3:5]:                                       # downloaded, waiting
        for o in (d.obsid, d.cal):
            mark(root, o, "locate")
            (root / o).mkdir(parents=True, exist_ok=True)
            (root / o / "source.json").write_text(json.dumps({"tar": f"{root}/{o}/x_ms.tar"}))
    c, rep = run(tmp, only=None, gate=[d.obsid for d in q])
    assert all(rep[d.obsid]["phase"] == "ready" for d in q[3:5]), {d.obsid: rep[d.obsid]["phase"] for d in q}
    assert rep[q[5].obsid]["phase"] == "fetching", rep[q[5].obsid]
    # with days_ready_ahead reached, no new requests
    c, rep = run(tmp, only=None, gate=[d.obsid for d in q], ready_ahead=2)
    assert rep[q[5].obsid]["phase"] == "queued", rep[q[5].obsid]
    # the 3 started days count wherever they are in the queue: ready days placed before
    # them do not start (F26, 28 Dec 2026: 45 days extracted with days_active 3)
    c, rep = run(tmp, only=None, gate=[d.obsid for d in q[3:5] + q[:3] + q[5:]])
    assert all(rep[d.obsid]["phase"] == "ready" for d in q[3:5]), {d.obsid: rep[d.obsid]["phase"] for d in q}
    ext = [s for s in c.submitted if "extract" in s]
    assert not ext, ext

    # 15. validation runs: a finished run is tested, an unfinished one waits; a new
    #     code version tests it again
    import time as _t
    pb = tmp / "paircars"
    os.environ["QS_PAIRCARS_BASE"] = str(pb)
    import qs.steps
    qs.steps.P = pb
    for tag, closed in (("1132976944_ch84-85", True), ("1132976944_ch125-126", False)):
        (pb / "out" / tag).mkdir(parents=True)
        w = pb / "work" / tag
        w.mkdir(parents=True)
        lg = w / "main_paircars_1.log"
        lg.write_text("...\nClosing clusters...\nCluster closed.\n" if closed else "Imaging...\n")
        os.utime(lg, (_t.time() - 3600, _t.time() - 3600))
    from qs import controller as ctl
    commit = ctl.BIN / "COMMIT"
    had = commit.read_text() if commit.exists() else None
    try:
        commit.write_text("aaa\n")
        c = __import__("qs.controller", fromlist=["Controller"]).Controller(dry=True)
        c.cfg["validate"] = [{"label": "t", "runs": ["1132976944_ch*"]}]
        c.cfg["gate"] = []      # validation only, no days
        c.r["status"] = "gate"  # the installed recipe may be continuous (26 Dec 2026)
        c.tick()
        sub = [x[x.index("--") - 1] for x in c.submitted]
        assert sub == ["qa@1132976944_ch84-85"], sub
        assert any("Validation t: 2 runs" in l and "run not finished 1" in l for l in c.validation), c.validation
        mark(root, "_validate_t", "qa@1132976944_ch84-85")
        c = ctl.Controller(dry=True)
        c.cfg["validate"] = [{"label": "t", "runs": ["1132976944_ch*"]}]
        c.cfg["gate"] = []      # validation only, no days
        c.r["status"] = "gate"  # the installed recipe may be continuous (26 Dec 2026)
        c.tick()
        assert not c.submitted, c.submitted
        commit.write_text("bbb\n")
        c = ctl.Controller(dry=True)
        c.cfg["validate"] = [{"label": "t", "runs": ["1132976944_ch*"]}]
        c.cfg["gate"] = []      # validation only, no days
        c.r["status"] = "gate"  # the installed recipe may be continuous (26 Dec 2026)
        c.tick()
        assert [x[x.index("--") - 1] for x in c.submitted] == ["qa@1132976944_ch84-85"], c.submitted
    finally:
        if had is None:
            commit.unlink(missing_ok=True)
        else:
            commit.write_text(had)

    # 16. every Ready ASVO job is downloaded before its links expire, also when its day is
    #     not visited by the queue this tick (André, 28 Dec 2026); a failed download is
    #     resubmitted; links ending soon are listed; an expired job is set aside and requested again
    import time as _t
    x = next(o for o in sorted(days) if o not in (sun, cal, a, b, days[a].cal, days[b].cal) and days[o].cal)
    (root / x).mkdir(parents=True, exist_ok=True)
    (root / x / "asvo.json").write_text(json.dumps({"job": "7777777", "params": "no_rfi=true", "state": "Preprocessing"}))
    def v3x(exp):
        return {"7777777": {"job_id": 7777777, "obs_id": int(x), "job_state": "completed", "job_type": "conversion",
                            "job_params": {"no_rfi": True},
                            "product": {"files": [{"size": 10, "url": f"https://x/{x}_7777777_ms.tar?Expires={exp}"}]}}}
    (tmp / "asvo.json").write_text(json.dumps(v3x(int(_t.time()) + 6 * 86400)))
    c, rep = run(tmp, only=[sun])            # x is not in the queue
    assert any(s[s.index("--") - 1] == "download" for s in c.submitted if x in s), c.submitted
    assert not c.asvo_warn
    mark(root, x, "download", "fail")         # the download job failed: resubmitted
    c, rep = run(tmp, only=[sun])
    assert any(s[s.index("--") - 1] == "download" for s in c.submitted if x in s), c.submitted
    assert any("download failed" in l and x in l for l in c.lines), c.lines
    (tmp / "asvo.json").write_text(json.dumps(v3x(int(_t.time()) + 3600)))   # running, links end in 1 h
    c, rep = run(tmp, only=[sun], squeue=[State(root, x).jobid("download")])
    assert c.asvo_warn and x in c.asvo_warn[0], c.asvo_warn
    assert "links ending soon" in (tmp / "status" / "status.md").read_text()
    mark(root, x, "download", "fail")
    (tmp / "asvo.json").write_text(json.dumps(v3x(int(_t.time()) - 60)))     # expired before the download
    c, rep = run(tmp, only=[sun])
    assert not (root / x / "asvo.json").exists() and (root / x / "asvo.expired-7777777.json").exists()
    assert any("expired before its download" in l for l in c.lines), c.lines
    assert State(root, x).get("download") is None

    # 12. read-only tick (--dry-run) changes no file, even with an empty queue that
    #     makes every running stage look dead and with work it would submit
    #     (22 Dec 2026: a dry run wrote "dry..." job ids into the real state).
    from qs import common
    from qs.controller import Controller

    def snapshot():
        return {p: (p.stat().st_mtime_ns, p.stat().st_size, p.read_bytes()) for p in tmp.rglob("*") if p.is_file()}

    (tmp / "squeue").write_text("")
    before = snapshot()
    try:
        c = Controller(dry=True, readonly=True)
        c.cfg["limits"]["asvo_outstanding"] = 3
        c.cfg["limits"]["asvo_running"] = 3
        c.tick()
    finally:
        common.READONLY = False
    after = snapshot()
    changed = sorted(str(p) for p in before.keys() | after.keys() if before.get(p) != after.get(p))
    assert not changed, f"read-only tick changed files: {changed[:10]}"
    assert c.submitted, "read-only tick should still report what it would submit"

    # Pause: only days with P-AIRCARS work begun stay in the queue.
    from qs.controller import Controller
    cp = Controller(dry=True)
    cp.cfg["rerun"] = []
    q0 = cp.queue()
    cp.cfg["pause"] = True
    begun = {d.obsid for d in q0 if cp.in_progress(d.obsid)}
    assert {d.obsid for d in cp.queue()} == begun, "pause keeps only days in progress"
    print(f"pause: {len(begun)} of {len(q0)} days kept")
    # Reruns pass the pause and go first.
    some = next(d.obsid for d in cp.days if d.obsid not in begun)
    cp.cfg["rerun"] = [some]
    q2 = [d.obsid for d in cp.queue()]
    assert q2[0] == some and set(q2) == begun | {some}, "a rerun day passes the pause, first in the queue"
    # ... and skip_years, for the listed day only.
    yr = next(d for d in cp.days if d.obsid not in begun)
    cp.cfg["skip_years"] = [yr.year]
    cp.cfg["rerun"] = [yr.obsid]
    q3 = [d.obsid for d in cp.queue()]
    assert q3[0] == yr.obsid, "a rerun day passes skip_years"
    assert not any(cp.by_id[o].year == yr.year and o != yr.obsid and o not in begun for o in q3), \
        "other days of a skipped year stay out"

    review_tests(tmp)
    print(f"ALL CONTROLLER TESTS PASSED ({tmp})")
    return 0


def review_tests(tmp: Path) -> None:
    """Quiet-Sun session's review of the bursts profile (30 Dec 2026)."""
    import fcntl
    import subprocess
    import sys
    import threading
    from qs.controller import Controller
    jobs = tmp / "squeue_jobs"
    os.environ["QS_FAKE_SQUEUE_JOBS"] = str(jobs)
    os.environ["QS_FAKE_PC_RUNNING"] = "0"
    (tmp / "squeue").write_text("")
    os.environ["QS_FAKE_SQUEUE"] = str(tmp / "squeue")

    def can_submit(lines, profile=None):
        jobs.write_text("".join(f"{100 + i} {n} 1\n" for i, n in enumerate(lines)))
        if profile is None:
            c = Controller(dry=True)
            return c.sbatch("1000000001", "pc_self@84-85", "pc_run", ["true"]) is not None
        code = ("from qs.controller import Controller; c = Controller(dry=True); "
                "print(c.sbatch('1000000001', 'pc_self@101', 'pc_run', ['true']) is not None)")
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                             env=dict(os.environ, QS_PROFILE=profile, QS_ROOT=str(tmp / "aroot")),
                             cwd=Path(__file__).resolve().parents[1]).stdout.split()
        return out[-1] == "True"

    # 1. slot split 5 quiet / 3 bursts, 8 in all
    assert not can_submit(["qs-pc_self"] * 5), "quiet must stop at 5"
    assert can_submit(["qs-pc_self"] * 4)
    assert can_submit(["as-pc_self"] * 3), "3 bursts runs leave room for quiet"
    assert not can_submit(["as-pc_self"] * 3, "active"), "bursts must stop at 3"
    assert can_submit(["as-pc_self"] * 2 + ["qs-pc_self"] * 5, "active")
    assert not can_submit(["as-pc_self"] * 2 + ["qs-pc_xp"] * 6, "active"), "8 in all"
    assert not can_submit(["qs-pc_self"] * 4 + ["as-pc_xs"] * 4), "8 in all"
    # within one tick: the bursts profile submits at most 3 (30 Dec 2026 it submitted 8)
    jobs.write_text("")
    code = ("from qs.controller import Controller; c = Controller(dry=True); "
            "print(sum(c.sbatch('1000000001', f'pc_self@{p}', 'pc_run', ['true']) is not None for p in range(8)))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env=dict(os.environ, QS_PROFILE="active", QS_ROOT=str(tmp / "aroot")),
                         cwd=Path(__file__).resolve().parents[1]).stdout.split()
    assert out[-1] == "3", out
    c = Controller(dry=True)
    n = sum(c.sbatch("1000000001", f"pc_self@{p}", "pc_run", ["true"]) is not None for p in range(8))
    assert n == 5, n
    jobs.write_text("")
    print("slot split OK: quiet 5, bursts 3, 8 in all, also within one tick")

    # failed day, both profiles, each in its own process and root
    for prof in ("quiet", "active"):
        r = tmp / f"froot_{prof}"
        out = subprocess.run([sys.executable, "-c", "import qs.test_controller as t; t.failed_day_check()"],
                             capture_output=True, text=True,
                             env=dict(os.environ, QS_PROFILE=prof, QS_ROOT=str(r)),
                             cwd=Path(__file__).resolve().parents[1])
        assert out.returncode == 0, out.stdout[-2000:] + out.stderr[-3000:]
        print(out.stdout.strip().splitlines()[-1])

    # 2. the ASVO submission waits for the shared lock
    lock = tmp / "asvo.lock"
    os.environ["QS_ASVO_LOCK"] = str(lock)
    (tmp / "asvo.json").write_text(json.dumps({}))
    ob = "1416654416"
    c = Controller(dry=True)
    c.cfg["limits"].update(asvo_running=3, asvo_outstanding=99)
    c.disk_ok = lambda: True
    (c.root / ob).mkdir(parents=True, exist_ok=True)
    done = []
    with open(lock, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        th = threading.Thread(target=lambda: done.append(c.asvo_step(ob)))
        th.start()
        th.join(2)
        assert not done, "asvo_step must wait for the lock"
    th.join(10)
    assert done == ["waiting"] and (c.root / ob / "asvo.json").exists(), done
    print("ASVO lock OK: submission waits while the other pipeline holds it")

    # 3. a Ready 0.25 s job of the bursts pipeline for a finished quiet day: the quiet
    #    controller neither downloads it nor changes the day
    from qs.common import State
    ob = "1416628816"
    root = c.root
    st = State(root, ob)
    for k in ("locate", "download", "extract", "derive", "figs", "cleanup"):
        mark(root, ob, k)
    (root / ob / "asvo.json").write_text(json.dumps({"job": "1157676", "state": "downloaded",
                                                     "params": "avg_time_res=0.5"}))
    before = {p.name: p.read_text() for p in st.dir.iterdir()} | {"asvo": (root / ob / "asvo.json").read_text()}
    (tmp / "asvo.json").write_text(json.dumps({"1199999": {
        "jobId": 1199999, "obsid": int(ob), "jobState": "Ready",
        "files": [{"fileSize": 1, "fileUrl": "https://example.invalid/x.tar"}],
        "params": {"avg_time_res": 0.25, "no_rfi": True}}}))
    c2 = Controller(dry=True, only=[ob])        # the day forced into the queue, pause or not
    c2.cfg["pause"] = False
    c2.cfg["skip_years"] = []
    c2.cfg["rerun"] = []
    c2.tick()
    assert ob in [d.obsid for d in c2.queue()]
    after = {p.name: p.read_text() for p in st.dir.iterdir()} | {"asvo": (root / ob / "asvo.json").read_text()}
    assert before == after, "quiet day changed"
    assert not [a for a in c2.submitted if ob in a], [a for a in c2.submitted if ob in a]
    print("quiet ignores the bursts job OK")
    for k in ("QS_FAKE_SQUEUE_JOBS", "QS_ASVO_LOCK"):
        os.environ.pop(k, None)


if __name__ == "__main__":
    raise SystemExit(main())
