"""Airflow 3 prototype: one day's stage graph with stub tasks.

Two DAGs from one factory: qs_day (quiet-Sun profile) and as_day (active-Sun
profile). A run gets its day in the run conf: airflow dags trigger qs_day -c '{"day": "Q1"}'.

- Fan-out: the pairs come from derive at run time; a mapped task group runs
  pc_run then qa for each pair (dynamic task mapping).
- Retry with remedy: pc_run has retries=1. On failure it asks the fix library:
  a matching entry writes the larger memory to the override file and lets
  Airflow retry; no match raises AirflowFailException, which ends the task
  without a retry.
- Shared limit: every pc_run runs in the pool "paircars" (2 slots), which all
  DAGs of the installation share.
- A failed pair does not stop the day: figs runs with trigger rule all_done.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import timedelta
from pathlib import Path

from airflow.exceptions import AirflowFailException
from airflow.sdk import dag, get_current_context, task, task_group

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import stubs  # noqa: E402

os.environ["WF_FRAMEWORK"] = "airflow"


def _day() -> str:
    return get_current_context()["params"]["day"]


def make(dag_id: str, profile: str):
    @dag(dag_id=dag_id, schedule=None, catchup=False, params={"day": "Q1"}, tags=[profile],
         default_args={"retry_delay": timedelta(seconds=1)})
    def day_graph():
        @task
        def locate():
            return stubs.locate(_day())

        @task
        def extract(_src):
            return stubs.extract(_day())

        @task
        def derive(_raw):
            return stubs.derive(_day())

        @task(pool="paircars", retries=1)
        def pc_run(pair: str):
            day = _day()
            ti = get_current_context()["ti"]
            f = stubs.work_dir(day) / "state" / f"pc_run@{pair}.override.json"
            ov = json.loads(f.read_text()) if f.exists() else {}
            try:
                stubs.pc_run(day, pair, attempt=ti.try_number, mem_gb=4 * ov.get("mem_factor", 1))
            except stubs.StageFailed as e:
                d = stubs.fix_decision(e.log, ov.get("applied"))
                print(f"fix library for {day} {pair}: {d}")
                if not d["retry"]:
                    raise AirflowFailException(f"no retry: {e.log}") from e
                ov["mem_factor"] = ov.get("mem_factor", 1) * d["more"].get("mem", 1)
                ov["applied"] = d["applied"]
                f.write_text(json.dumps(ov))
                raise
            return pair

        @task
        def qa(pair: str):
            return stubs.qa(_day(), pair)

        @task_group
        def per_pair(pair: str):
            qa(pc_run(pair))

        @task(trigger_rule="all_done")
        def figs():
            ti = get_current_context()["ti"]
            return stubs.figs(_day(), {"qa": ti.xcom_pull(task_ids="per_pair.qa")})

        @task
        def activity(_f):
            return stubs.activity(_day())

        @task
        def cleanup(_a):
            return stubs.cleanup(_day())

        pairs = derive(extract(locate()))
        chains = per_pair.expand(pair=pairs)
        f = figs()
        chains >> f
        cleanup(activity(f))

    return day_graph()


qs_day = make("qs_day", "quiet")
as_day = make("as_day", "active")
