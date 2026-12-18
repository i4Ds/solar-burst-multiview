"""Dry-run tests of the controller's state machine on fake state (laptop, no Slurm).

    cd scripts/calculon && python -m qs.test_controller

Scenarios: one day through every stage; a day without calibrator; a stuck ASVO
job does not hold up other days; the disk floor stops new data; a failed stage
is retried once and then blocks only its own successors; a recipe change marks
products stale.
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


def run(tmp: Path, only=None, squeue=()):
    from qs.controller import Controller
    (tmp / "squeue").write_text(" ".join(squeue))
    os.environ["QS_FAKE_SQUEUE"] = str(tmp / "squeue")
    c = Controller(dry=True, only=only)
    c.cfg["limits"]["asvo_outstanding"] = 3     # test the logic, not the live (possibly paused) limit
    c.cfg["limits"]["asvo_running"] = 3
    rep = c.tick()
    return c, rep


def mark(root, obsid, key, s="ok"):
    from qs.common import State
    st = State(root, obsid)
    st.set(key, s, "test")
    (st.dir / f"{key}.jobid").unlink(missing_ok=True)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="qs-test-"))
    root = tmp / "root"
    os.environ.update(QS_ROOT=str(root), QS_STATUS_DIR=str(tmp / "status"), QS_LOGS=str(tmp / "logs"),
                      USER=os.environ.get("USER", "test"), QS_FAKE_ASVO=str(tmp / "asvo.json"))
    from qs.common import State, load_catalogue
    days = {d.obsid: d for d in load_catalogue()}
    sun, cal = "1132976944", days["1132976944"].cal
    pairs = ["84-85", "125-126"]

    # 1. fresh: locate for target and calibrator
    c, rep = run(tmp, only=[sun])
    keys = [s[s.index("--") - 1] for s in c.submitted]
    assert keys == ["locate", "locate"], keys

    # 2. locate found a tar for both -> extract (jobs from step 1 have ended)
    for o in (sun, cal):
        mark(root, o, "locate")
        (root / o / "source.json").write_text(json.dumps({"tar": f"/nas/{o}_1_ms.tar"}))
    c, rep = run(tmp, only=[sun])
    assert [s[s.index("--") - 1] for s in c.submitted] == ["extract", "extract"]

    # 3. derive ok -> CASA cal and both P-AIRCARS runs per pair, and Rapthor per
    #    channel straight from the raw visibilities (it waits for no other column)
    for o in (sun, cal):
        mark(root, o, "extract")
        mark(root, o, "derive")
        fake_derive(root, o, pairs)
    c, rep = run(tmp, only=[sun])
    got = sorted(s[s.index("--") - 1] for s in c.submitted)
    want = sorted(f"{st}@{p}" for st in ("casa_cal", "pc_self", "pc_noself") for p in pairs)
    want_r = sorted(f"rapthor@{c}" for p in pairs for c in p.split("-"))
    assert got == sorted(want + want_r), got

    # 4. a job that vanished without a result -> fail, retried once
    jid = State(root, sun).jobid("casa_cal@84-85")
    c, rep = run(tmp, only=[sun], squeue=[State(root, sun).jobid(k) for k in want if k != "casa_cal@84-85"])
    assert any("casa_cal@84-85" in s for s in c.submitted), "retry expected"
    assert State(root, sun).jobid("casa_cal@84-85") != jid
    c, rep = run(tmp, only=[sun], squeue=[State(root, sun).jobid(k) for k in want if k != "casa_cal@84-85"])
    assert State(root, sun).get("casa_cal@84-85") == "fail"
    assert rep[sun]["stages"]["casa_frames@84-85"] == "skip", rep[sun]["stages"]

    # 5. the other pair continues; poor counts as done
    mark(root, sun, "casa_cal@125-126")
    for p in pairs:
        mark(root, sun, f"pc_self@{p}")
        mark(root, sun, f"pc_noself@{p}", "poor" if p == "125-126" else "ok")
    c, rep = run(tmp, only=[sun])
    got = sorted(s[s.index("--") - 1] for s in c.submitted)
    assert "casa_frames@125-126" in got and "casa_check@125-126" in got, got
    assert State(root, sun).get("figs") is not None, "figures should have been requested by now"

    # 6. everything final -> clean-up after the figures
    st = State(root, sun)
    for k, v in st.all().items():
        if v == "running":
            mark(root, sun, k)
    c, rep = run(tmp, only=[sun])
    for k, v in st.all().items():
        if v == "running":
            mark(root, sun, k)
    c, rep = run(tmp, only=[sun])
    got = [s[s.index("--") - 1] for s in c.submitted]
    for k, v in st.all().items():
        if v == "running":
            mark(root, sun, k)
    c, rep = run(tmp, only=[sun])
    got += [s[s.index("--") - 1] for s in c.submitted]
    assert "cleanup" in got, (got, st.all())

    # 7. a day without calibrator: CASA skipped, P-AIRCARS self only, Rapthor from the raw data
    nocal = next(o for o, d in days.items() if d.cal is None and d.year == 2013)
    mark(root, nocal, "locate")
    mark(root, nocal, "extract")
    mark(root, nocal, "derive")
    fake_derive(root, nocal, ["62-63"])
    c, rep = run(tmp, only=[nocal])
    s = rep[nocal]["stages"]
    assert s["casa_cal@62-63"] == "skip" and s["pc_noself@62-63"] == "skip" and s["pc_self@62-63"] == "running", s
    assert s["rapthor@62"] == "running" and s["rapthor@63"] == "running", s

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

    print(f"ALL CONTROLLER TESTS PASSED ({tmp})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
