# Workflow frameworks for the quiet-Sun and bursts pipelines (29 Dec 2026)

André, 29 Dec 2026: "test the usability of airflow for structuring all the work
that we have been done for this pipeline? is this framework useful? or any other
framework?"

## Answer

**Keep our controller.** Airflow works, but it does not fit calculon. The other
frameworks do not fit better. Each one needs either a server running all the time
or a main process that must stay alive for the whole run. Our controller needs
neither, and that is why it survives a dropped VPN and the 23:59 Slurm limit.
A framework would replace about 300 of our ~2,600 lines (the part that walks the
stages). It would not replace the rest: the ASVO rules, the NAS rules, the queue
order, the disk limits and the fix library.

Three things are worth taking from the frameworks. They are listed under
[What to take from the frameworks](#what-to-take-from-the-frameworks).

## What the pipeline does today

One Slurm job, `qs-controller`, runs a short "tick" every 10 minutes and resubmits
itself before its wall time. A tick reads the state files of every observation
(`/scratch/…/qs/<obsid>/state`), moves each one forward as far as possible, submits
Slurm jobs, writes `~/qs/status.md`, and exits. It never waits for anything.
The real work runs in separate Slurm jobs, so a controller that ends kills nothing.

| Work | How it is limited | Code |
|---|---|---|
| ASVO requests | at most 3 jobs on the account, any origin; never data already on the NAS; `no_rfi` checked in what ASVO stored | `controller.py` `asvo_step` |
| ASVO downloads | at most 3 at once; every tick downloads Ready jobs before their links expire (7 days) | `asvo_sweep` |
| NAS tar extraction | at most 2 per active day; stops below 10 TB free | `data_ready` |
| P-AIRCARS run per channel pair | at most 8 at once (one Prefect server, 22 at once failed on 19 Dec); none while the Prefect server does not answer | `sbatch`, `prefect_ok` |
| Cross-hand phase: `pc_xfit` (once per day, after every pair's first run), then `pc_xp` per pair only if a fit was made; `pc_xsun` (once per day), then `pc_xs` per pair only if the angle is above the limit | a day-wide step between two per-pair steps | `columns/paircars.py` |
| Tests (solarburst.qa), figures, clean-up | after the runs of a day are final | `columns/paircars.py`, `process` |
| Solar activity | inside the clean-up job: `activity.json` per day (noise storm, bursts in two pairs); an error never blocks the clean-up | `activity.py`, `steps.py` `cleanup` |
| Hand-off to the active-Sun pipeline | every tick rewrites `active_handoff.csv` from all `activity.json`; the bursts pipeline reads it | `activity.py` `handoff`, end of `tick` |
| Retry | only when a fix-library entry matches the failure; an unknown failure is listed for André | `fixes.py`, `configs/quiet/fixes.yaml` |
| New recipe version | finished products marked stale and redone; data kept | `stale_check` |
| Days at once | 3 days being processed, 6 downloaded ahead; Phase III days interleaved | `queue`, `tick` |

The full day graph is: locate → extract → derive → pc_self per pair → pc_xfit
(day) → pc_xp per pair (if fitted) → pc_xsun (day) → pc_xs per pair (if needed) →
pc_check, pc_qa per pair → figs → clean-up (with activity) → hand-off list (each tick).

The bursts pipeline (`docs/active-sun-pipeline.md`) is the same controller with a
second set of settings. Both must share the ASVO limit and the P-AIRCARS slots.

## The candidates

Versions are the newest on PyPI or GitHub on 29 Dec 2026.

| | Airflow | Prefect | Snakemake | Nextflow | Dagster | Our controller |
|---|---|---|---|---|---|---|
| Version, licence | 3.4.1, Apache 2.0 | 3.9.9, Apache 2.0 | 9.27.2, MIT | 26.10.9, Apache 2.0 | 1.13.35, Apache 2.0 | in this repo |
| What must run all the time | 4 services (API server, scheduler, DAG processor, triggerer) and a database; SQLite only for tests | a server and a database (P-AIRCARS already runs one on calculon) | the main `snakemake` process, for the whole run | the main `nextflow` process (Java 17+), for the whole run | a daemon, a web server and a database | nothing: one 10-minute tick in a Slurm job |
| Slurm | no Slurm executor in Airflow; a community package (`airflow-provider-slurm` 0.1.0) or our own sbatch task | none built in; P-AIRCARS uses Dask (`dask-jobqueue`) | official plugin (`snakemake-executor-plugin-slurm` 2.8.0) | built in | community package (`dagster-slurm`) | `sbatch -M calc-cpu`, our code |
| Without root on calculon | yes (pip), but the services need a host that stays up | yes; the existing server lives on the login node | yes | yes, if Java 17 is there (not checked) | yes, same issue as Airflow | yes, running now |
| Survives a dropped VPN | yes, if the services run on calculon | yes, if the server runs on calculon | yes, if the main process runs in a Slurm job | same as Snakemake | same as Airflow | yes |
| Survives the 23:59 wall time | only if the services live outside Slurm (login node) | same | the main process dies; on restart, jobs that were going run again (test below) | same; `-resume` reuses finished tasks | same as Airflow | yes: each tick is short; Slurm jobs are separate |
| Pairs known only after derive | yes (dynamic task mapping) | yes (plain Python) | yes (checkpoints) | yes (channels) | yes (dynamic outputs) | yes (`derive.json`) |
| Retry only when the fix library says so | yes: the task decides, `AirflowFailException` stops retries | yes: `retry_condition_fn` | no: every failure is retried; we must write a "fail" output ourselves to stop it | partly: `errorStrategy` can look at the exit code, not at the logs | yes, with our own code | yes |
| Limit shared by two pipelines | yes (pools) | yes (global concurrency limits on the server) | no: `--resources` counts inside one process | no: `maxForks` counts inside one run | yes (tag limits) | yes (counts the Slurm queue) |
| Long waits outside the cluster (ASVO conversion takes hours to days) | sensors in the triggerer | a polling task or a scheduled flow | not a fit: a waiting job holds a slot | not a fit | sensors | a check in each tick |
| Containers for CSCS (Podman) | not its concern | not its concern | Apptainer/Singularity, not Podman | Podman built in | not its concern | site settings, planned in `docs/pipeline-product-proposal.md` |
| Provenance | DAG versions (since 3.0), task logs | flow-run history | `--report`, reruns when code or parameters change | trace and report files, resume cache | asset lineage | recipe version and hash, `COMMIT`, state files |

Not prototyped: Nextflow (no Java on the laptop; Groovy language; same main-process
problem as Snakemake) and Dagster (same service problem as Airflow). Parsl
(2026.12.14, Apache 2.0) is a Python library that submits to Slurm itself; it also
needs a main process that stays alive, and it has no shared limits. CWL/Toil was
not looked at in depth; it shares the main-process problem.

## Prototypes

`prototypes/workflow/` has one stub day in Airflow, Prefect and Snakemake
(README there). Stub stages only sleep. Two failures are built in:

- Pair 069-070 runs out of memory on its first try. The fix library (F2) says:
  retry once with twice the memory. It then succeeds.
- Pair 093-094 fails with an unknown message. It must not be retried, and the day
  must still finish (other pairs, figures, activity, clean-up).

A quiet day (Q1) and an active day (A1) run at the same time, with one limit of
2 P-AIRCARS runs for both.

The stubs are simpler than the real graph: they have no cross-hand phase steps
(pc_xfit/pc_xp/pc_xsun/pc_xs), activity is a stage of its own instead of part of
the clean-up, and there is no hand-off list. What these add is judged from the
documentation under [The real graph in a framework](#the-real-graph-in-a-framework).

![Timelines of the three prototypes](../prototypes/workflow/results/prototype_timelines.svg)

*Each bar is one stage. Hatched red: a failed try. Bottom: P-AIRCARS runs at once.*

- **Airflow** and **Prefect** kept the shared limit: never more than 2 runs.
- **Snakemake** ran 4 at once. Each `snakemake` process has its own limit, so two
  pipelines in two processes do not share it. One process for both pipelines
  would share it, but then both pipelines stop and start together.
- All three retried 069-070 with more memory and did not retry 093-094.
- Airflow waits 1–2 s between tasks (its scheduler). For jobs of hours this does
  not matter.

![Airflow graph of the stub day Q1](../prototypes/workflow/results/airflow_ui_graph.jpg)

*Airflow's own graph of day Q1: the pair group shows "failed" (pair 093-094), the
day goes on and ends "success".*

### Restart test

Each framework was killed while the pair runs were going, and started again.
This is what happens on calculon at the 23:59 wall time, or when the login node
restarts.

![Restart test](../prototypes/workflow/results/prototype_restart.svg)

- **Airflow** kept every finished stage. But the killed try counted as a try:
  pair 069-070 then ran out of memory, the fix library asked for its retry, and
  Airflow refused it (`retries=1` used up). The pair failed. In our controller a
  killed controller kills no job, so this cannot happen.
- **Prefect** ran locate, extract and derive again (results are not cached
  unless set up). The killed flow run still shows "Running" on the server.
- **Snakemake** kept locate, extract and derive. The pair runs that were going
  ran again, also one that had just finished. On calculon this would be a P-AIRCARS
  run of up to 24 h done twice. Not tested on Slurm.

### What it took

| | Airflow | Prefect | Snakemake |
|---|---|---|---|
| Install (pip, laptop) | 100 s, 138 packages, 282 MB | 90 s, 106 packages, 209 MB | 92 s, 61 packages, 229 MB (with the Slurm plugin) |
| Services started | 4 + SQLite (`airflow standalone`) | 1 server + SQLite | none |
| Lines for the stub day (no comments) | 81 | 80 | 71 |
| Day status when one pair failed | "success" | "Completed" | done (we wrote a "fail" file) |
| Surprises | a killed try uses up a retry; login (or a setting) needed for the UI | a pair that failed leaves its test "NotReady", and reading its result raised an error that failed the whole day until we checked the state first | a matching retry can only be stopped by writing a fake output; limits not shared |

All three call a failed pair a successful day. Our controller writes the pair as
`fail` and the page shows it. In a framework we would have to add that ourselves.

### The real graph in a framework

- **Day-wide step between per-pair steps, with optional reruns** (pc_xfit then pc_xp
  only where a fit was made; pc_xsun then pc_xs only above the angle limit).
  Prefect: plain Python `if`. Snakemake: one more checkpoint per day-wide step,
  and the reruns as inputs chosen after it. Airflow: a second mapping over the pairs
  after each day-wide task, with a skip inside the task; it works, but the graph
  doubles and "skipped" must be told apart from "failed". Our controller does it with
  the `needs` functions it has now.
- **Activity inside the clean-up, never blocking it.** Any framework: a step whose
  errors are caught, as now.
- **Hand-off list to the bursts pipeline.** This is where Airflow is better than
  the others: an "asset" (a file it tracks) can start a run of the other pipeline
  when it changes. Prefect can do the same with events. Snakemake and Nextflow
  have nothing for this. Our controller rewrites `active_handoff.csv` each tick and
  the other controller reads it; that is simple and needs nothing running.

None of this changes the answer.

## Why the controller fits calculon

1. **No service to keep alive.** Airflow, Prefect and Dagster need a server and a
   database running for months. On calculon that means the login node. The one we
   have (P-AIRCARS's Prefect with Postgres in udocker) stopped working on
   9 Oct (database timeouts), 15–20 Oct (Postgres hung after a /scratch error) and
   19 Dec (500 errors with 22 runs) (`docs/calculon-paircars.md`). A second such
   service would add the same risk.
2. **No main process.** Snakemake and Nextflow keep the whole run in one process.
   On calculon it must live in a Slurm job, which ends at 23:59. The restart test
   shows the cost: work done again.
3. **Waiting is free.** ASVO conversions take hours to days; download links end
   after 7 days. A tick checks them and exits. Frameworks are built for tasks that
   run, not for waiting on a service outside the cluster.
4. **Most of our code is rules, not plumbing.** Of ~2,600 lines
   (`controller.py`, `steps.py`, `common.py`, `fixes.py`, `activity.py`, `columns/`), about 300
   walk the stage graph. The rest is ASVO, NAS, disk, queue order, recipe
   versions and the fix library. All of it would stay, inside the framework.

## What to take from the frameworks

1. **A drawn stage graph.** Airflow's graph is the clearest thing it offers. Our
   stages are already a list with `needs` (`qs/columns`). A small script can draw
   that list for the page and for the product docs. Example, made from the state
   files of 18 Dec 2024 (read only, copied from calculon):
   `prototypes/workflow/stage_graph.py`.

   ![Stage graph of 18 Dec 2024](../prototypes/workflow/results/stage_graph_1418529616.svg)
2. **A failed part shown as failed.** Keep what we have: a day with a failed pair is
   shown as such on the page. None of the frameworks does this by default.
3. **A run report.** Snakemake's `--report` and Nextflow's trace file list, per
   task, the code version, inputs, time and memory. Our state folder has all of
   this; one `report.json` per day, written at clean-up, would make it as easy to
   read. This fits the versioned product (release, P-AIRCARS commit and lock-file
   hash per product).

## If André still wants a framework: cost

| | Work | What stays ours | Running cost on calculon |
|---|---|---|---|
| Airflow | 2–3 weeks: DAG per day, our own sbatch task with a sensor that polls `sacct`, an ASVO sensor, pools for both pipelines, port the fix library | ASVO, NAS, disk, queue order, recipe versions, fix library | 4 services and a Postgres on the login node, for months; a second Prefect-like risk |
| Prefect | about 2 weeks, reusing P-AIRCARS's server | same | the existing server gets more load (it failed at 22 runs) |
| Snakemake | about 1 week for the per-day chain | the controller still runs the queue, ASVO and limits; two systems | none, but restarts redo running work |

None of them would let us delete the controller. Each would add a second system to
keep working.

## Not done

- Nothing was installed or run on calculon. The calculon rows of the table come
  from the documentation and from `docs/calculon-paircars.md`, not from tests.
- Java 17 on calculon (for Nextflow) was not checked.
- The Snakemake Slurm plugin's behaviour on restart was tested only with local jobs.
- The cross-hand phase steps and the hand-off were not prototyped (see above).
