# Workflow framework prototypes (29 Dec 2026)

Laptop only. One quiet-Sun day as stub tasks that sleep and write small files:
locate → extract → derive → pc_run per pair → qa → figs → activity → cleanup.
Evaluation and results: `docs/workflow-framework-evaluation.md`.

| Folder | Framework | Shared limit | Retry with remedy |
|---|---|---|---|
| `airflow/dags/qs_day.py` | Airflow 3.4.1 | pool `paircars` (2 slots) | `retries=1`; no match → `AirflowFailException` |
| `prefect/flow.py` | Prefect 3.9.9 | global concurrency limit `paircars` | `retries=1` + `retry_condition_fn` |
| `snakemake/Snakefile` | Snakemake 9.27.2 | `--resources paircars=2` (per process) | `retries: 1`, memory × attempt; no match → fail marker |

`common/stubs.py` holds the stub stages and the fix-library rule (same as
`scripts/calculon/qs/fixes.py`), `common/fixes.yaml` two library entries.
Built-in failures: pair 069-070 runs out of memory on its first try (entry F2:
retry with twice the memory); pair 093-094 fails with an unknown message (no retry).

## Run

Each framework in its own venv (`python -m venv …; pip install <framework> pyyaml`).
Environment: `WF_WORK` (stub output), `WF_TIMELINE` (one JSON line per stage),
`WF_SLEEP` (seconds per stub P-AIRCARS run).

```bash
# Prefect: a server is needed for the shared limit
prefect server start --port 4299 &
export PREFECT_API_URL=http://127.0.0.1:4299/api
prefect gcl create paircars --limit 2
python prefect/flow.py Q1 quiet & python prefect/flow.py A1 active; wait
```

```bash
# Airflow: four services and a database (airflow standalone starts them, SQLite)
export AIRFLOW_HOME=… AIRFLOW__CORE__DAGS_FOLDER=$PWD/airflow/dags AIRFLOW__CORE__LOAD_EXAMPLES=False
airflow standalone &
airflow pools set paircars 2 "P-AIRCARS runs"
airflow dags unpause qs_day; airflow dags unpause as_day
airflow dags trigger qs_day -c '{"day": "Q1"}'; airflow dags trigger as_day -c '{"day": "A1"}'
```

```bash
# Snakemake: no server; two processes do not share --resources
snakemake -s snakemake/Snakefile -d q --cores 8 --resources paircars=2 --config day=Q1 --keep-going &
snakemake -s snakemake/Snakefile -d a --cores 8 --resources paircars=2 --config day=A1 --keep-going; wait
```

Figures: `python make_figures.py` (needs matplotlib) → `results/prototype_timelines.svg`,
`results/prototype_restart.svg`. Screenshots of the Airflow UI: `results/airflow_ui_*.jpg`.
