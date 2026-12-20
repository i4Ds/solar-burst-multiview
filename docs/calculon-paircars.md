# P-AIRCARS on calculon

Self-calibration runs on the CPU cluster (`calc-cpu`, partition `cpu-daily`).
This is not the Apptainer/Singularity stack in `docs/calculon-mwa.md`.

P-AIRCARS is installed in developer mode
([upstream instructions](https://p-aircars.readthedocs.io/en/latest/install_paircars.html#install-p-aircars-in-developer-mode)):
a clone at `~/paircars/P-AIRCARS` (commit `fa4aa91`, 1 Oct 2026, version
3.0.7), installed editable (`pip install -e ".[dev]"`) into
`~/paircars/miniforge3/envs/paircars_env`. That env was created with the
documented command (Python 3.10, GCC 14 compilers, cmake, pkg-config) by
`scripts/calculon/paircars-dev-install.sbatch` on `calc-cpu` (16 min,
6 Oct 2026). `env.sh` activates it; `PAIRCARS_ENV=paircars` selects the older
PyPI 3.0.6 env, which is kept. With `-e`, a `git pull` in the clone takes
effect without reinstalling.

## Two versions side by side: old and new

Since 3 Dec 2026 a second, newer P-AIRCARS is installed next to the one above.
Neither replaces the other; `env.sh` picks one per shell or script:

| `PAIRCARS_VERSION` | Clone | Env | Git tag |
|---|---|---|---|
| `old` | `~/paircars/P-AIRCARS`, branch `calculon-fixes` | `paircars_env` | `calculon-old`: `fa4aa91` (1 Oct) + 4 patches |
| `new` (default since 17 Dec 2026) | `~/paircars/P-AIRCARS-upstream`, branch `calculon-upstream` | `paircars_up_env` | `calculon-new`: upstream `ddd88cb` (6 Nov) + 6 patches |
| `pypi` | none (PyPI 3.0.6) | `paircars` | none |

```bash
PAIRCARS_VERSION=new source ~/paircars/env.sh   # or old, pypi
paircars-version                                 # prints env, clone, commit, tag
```

Each env is an editable install of its own clone. P-AIRCARS starts its Slurm
workers with the master's Python (`sys.executable`) and clears `PYTHONPATH` in
its job scripts, so a whole run, workers included, uses the version chosen when
`run-mwa-paircars` was started. A run already in the queue keeps its version.
`PAIRCARS_ENV=<env name>` still works and overrides `PAIRCARS_VERSION`
(`scripts/calculon/paircars_iquv/iquv_series.sh` uses it).

The new clone carries our patches `6877129`, `395cdff` and `9cb1f67`, rebased
(`f8a5d63`, `fd52fd4`, `8323c74`), and since 17 Dec 2026 a fourth, `bb30cde`: the
post-calibration flagging of the calibrator keeps the flags already set (`restore_flag=False`).
Without it, the first Cen A bandpass round removed every flag, hand-set interference channels
and broken tiles included (walkthrough B3.4); for 4 Dec 2015 this made 98.56 MHz 27 % too bright.
Runs started before 17 Dec 2026 12:50 CET lack it. The state before is tagged
`calculon-new-20261217-before-keepflag`. The same change for upstream waits in
[paircars-upstream.md](paircars-upstream.md) (PR 3, not sent). A fifth patch, `f49ba16` (18 Dec 2026), makes `get_timeranges` build the self-calibration snapshot
times once instead of once per time step (5 ranges instead of 2900 for 4 Dec 2015). Results do not change;
on calculon the call takes 11 s, mostly opening the file. The state before is tagged
`calculon-new-20261218-before-timeranges`; upstream draft in PR 4. A sixth, `8315e5a` (installed 19 Dec 2026), makes `flag_badants` flag a broken tile on every baseline, as first or second antenna; before, a tile kept 10–85 % of its baselines (test D04). The state before is tagged `calculon-new-20261219-before-badants`; upstream draft in PR 5. `1dd4535` (Prefect config path) is fixed
upstream and was dropped. Upstream between the two also fixed the GIF error at the
end of primary-beam correction, reworked the Slurm code (new datadir/configdir
layout), and downloads the interpolated beam files from Zenodo instead of making
them locally. Both envs have Prefect 3.4.9 and share the one Prefect server.
The full-Stokes runs of 3–4 Dec 2026 used `new`. It became the default on
17 Dec 2026, after two weeks of science runs on it; the 30 Sep 2022 reference
rerun against the `old` results was not done. Not taken: upstream `cb89ca6`
(17 Dec, removes the automatic uv-taper; without the new `--uvtaper_lambda` no
taper is applied, so beams would change). As pushed it does not compile
(`IndentationError` in `do_imaging.py`, `TabError` in `utils/imaging.py`).

**Going back.** If `new` breaks: `PAIRCARS_VERSION=old` for one shell or script,
or change the default in `env.sh` back to `old` (line `PAIRCARS_VERSION:-new`). Nothing has to be reinstalled. If a clone itself
gets damaged (a bad `git pull`, a broken rebase): `git -C <clone> reset --hard
calculon-old` (or `calculon-new`); with `-e` installs that is all it takes.
`env.sh` before the switch was added: `~/paircars/env.sh.before-20261204`.

Beam files and udocker images go to `/scratch/$USER/paircars`
(`--datadir`). The login node is Ubuntu 24.04.
CPU nodes are Rocky Linux 9.8. Upstream tests Ubuntu 22/24 and CentOS 7 only.
The 1 Oct init job showed that `casatools` and udocker run on Rocky.

## Slurm setup: init on the login node

Following the [Slurm page](https://p-aircars.readthedocs.io/en/latest/slurm.html),
`init-paircars-setup` runs on the login node (`calc-m-001`), not in a job: it
starts the Prefect server and its PostgreSQL (udocker, proot engine) there,
and they keep running for the worker jobs. Done on 6 Oct 2026:

```bash
source ~/paircars/env.sh
setsid nohup init-paircars-setup --init --configdir /scratch/$USER/paircars/meta \
  --emails andre.csillaghy@fhnw.ch > /scratch/$USER/paircars/logs/init-login-<date>.out 2>&1 &
```

`fa4aa91` names the data flag `--configdir`; the docs and P-AIRCARS's own test say `--datadir`, which `upstream/cli-docs` restores (with `--configdir` as alias).
`--init` only downloads files missing from
`/scratch/$USER/paircars/meta/paircarspipe_data`. `setsid nohup` keeps the
servers alive after the ssh session closes.

| Service | Where | Port |
|---|---|---|
| Prefect server (API and dashboard) | `calc-m-001`, `0.0.0.0` | 4260 |
| PostgreSQL in udocker | `calc-m-001` | 5260 |

Workers reach Prefect at `http://calc-m-001:4260/api`. Checked from
`calc-c-001`: ping, ports 4260 and 5260 open, `/api/health` returns `true`.

`~/paircars/env.sh` points `SLURM_CLUSTERS` at `calc-cpu`. P-AIRCARS calls
`sbatch` and `sinfo` with no cluster flag, and `cpu-daily` is not on the GPU
cluster. `sinfo` then lists `cpu-debug` (1 h) and `cpu-daily` (1 day) on
`calc-c-001`…`007`.

**Postgres recovery race.** The first login-node init failed with "Server did
not respond within 3 minutes": `server.log` showed `CannotConnectNowError …
Consistent recovery state has not been yet reached`. The database left by the
1 Oct init job (killed at job end) was still in crash recovery when Prefect
started. Once Postgres had recovered, restarting only Prefect worked:

```bash
source ~/paircars/env.sh
setsid nohup python -u -c 'from paircars.utils.prefect_setup_utils import start_prefect_server; start_prefect_server(4260, 5260, scheduler_name="slurm")' \
  > /scratch/$USER/paircars/logs/prefect-start-<date>.out 2>&1 &
```

`start_prefect_server` always stops and restarts Postgres first (a clean stop
now, so no recovery). Logs: `…/paircarspipe_data/$USER/postgres.log` and
`…/paircarspipe_data/$USER/prefect_slurm/prefect_home/server.log`.

**Second server from a compute node (19 Dec 2026).** `run-mwa-paircars` started
inside a Slurm job checks `0.0.0.0:4260` on that node, finds nothing, and starts a
new server and Postgres there, rewriting `prefect.config.npy` (its `NODE_URL`
then names the compute node). Submit from jobs only through
`scripts/calculon/overnight/paircars_submit.py`. `/api/health` stays `true` when
Postgres is down; a query shows it: `curl -X POST -H Content-Type:application/json
-d '{"limit":1}' http://calc-m-001:4260/api/flows/filter` gives 500.

### Is it up?

```bash
ssh calculon 'ss -ltn | grep -E ":(4260|5260)\b"; curl -s http://calc-m-001:4260/api/health'
```

Dashboard from the Mac: `ssh -N -L 4260:localhost:4260 calculon`, then
<http://localhost:4260/dashboard>.

**Database timeouts (9 Oct).** Postgres in udocker/proot is slow to accept
connections. With Prefect's defaults (5 s connect, 10 s query) the server
answered `500 Internal Server Error` (`asyncpg` `TimeoutError` in `server.log`,
"canceling statement" in `postgres.log`), and two P-AIRCARS runs aborted at the
first subflow. `env.sh` now sets `PREFECT_SERVER_DATABASE_CONNECTION_TIMEOUT=60`
and `PREFECT_SERVER_DATABASE_TIMEOUT=120`; the server must be restarted for them
to apply (`stop_prefect_server` then `start_prefect_server`, as above, after
`source ~/paircars/env.sh`).

After a login-node reboot both services are gone; rerun the `start_prefect_server`
line above.

**Postgres hung after a /scratch I/O error (15–20 Oct).** On 15 Oct 19:32 UTC
`postgres.log` shows `could not read file "global/pg_filenode.map": Remote I/O
error` (BeeGFS). Postgres kept its port open but stopped accepting work: `ss -ltn`
showed Recv-Q 2001 on :5260 (backlog 2000) while `api/health` still said `true`.
The next P-AIRCARS run (20 Oct) died about 10 min in with `httpx.ReadTimeout` in
`create_flow_run`, before touching any data. Restarting with `start_prefect_server`
(above) fixed it. Check for this before a run: a full Recv-Q on 5260, or the last
`postgres.log` lines being errors rather than checkpoints.

## A run

From the login node, with absolute paths. In the git version the target is a
directory of measurement sets, with the metafits and calibrator given by flag:

```bash
source ~/paircars/env.sh
run-mwa-paircars /full/path/to/target_ms_dir \
  --target_metafits /full/path/to/<obsid>.metafits \
  --cal_datadir /full/path/to/cal_ms_dir --cal_metafits /full/path/to/<calid>.metafits \
  --workdir /scratch/$USER/paircars/work/<obsid> \
  --outdir /scratch/$USER/paircars/out/<obsid> \
  --cluster --partition cpu-daily --max_worker 4 --walltime 12:00:00
```

Two calculon specifics:

* `/usr/local/bin/sinfo` is a site wrapper that adds `--clusters=all` and a
  fixed `-O` format; P-AIRCARS's `sinfo -h -p <part> -o "%c %m"` then fails
  ("Invalid job format specification"). `env.sh` puts `~/paircars/bin`
  first on `PATH`, where `sinfo` just runs `/usr/bin/sinfo`
  (`scripts/calculon/paircars-bin/sinfo`).
* Each worker job asks for `--cpu_frac` × `--mem_frac` of a node, 0.8 by
  default. A `cpu-daily` node has 384 CPUs and 750 GB, so the default is
  307 CPUs and 586 GB per worker. Use `--cpu_frac 0.05 --mem_frac 0.05`
  (19 CPUs, 37 GB) for one coarse channel.

### Local patches to P-AIRCARS (`fa4aa91`)

The clone `~/paircars/P-AIRCARS` carries four commits on branch
`calculon-fixes` (`git log fa4aa91..calculon-fixes`; mirrored in the Mac clone
`~/Projects/P-AIRCARS`). They are not upstream; André decides what to send.

General Slurm problems (any cluster, polarisation calibration on or off):

* **`1dd4535` Prefect config path.** `submit_slurm_master_flow`
  (`paircars/clusterutils/slurm_cluster.py`) reads `prefect.config.npy` from
  `~/.paircarspipe/prefect_slurm`. Every writer of that file uses
  `<datadir>/<user>/prefect_slurm`. Test on 8 Oct, unpatched code and the old
  directory moved aside: submission fails with `FileNotFoundError: …
  /.paircarspipe/prefect_slurm/prefect.config.npy`. On our install the stale
  file from the 1 Oct init (PyPI 3.0.6, run inside a job on `calc-c-001`) was
  still there, so instead of failing the master job was sent to
  `calc-c-001:4260`. The old directory is kept as
  `~/.paircarspipe/prefect_slurm.from-20261001-init`.
* **`9cb1f67` CPU accounting on Slurm workers.** Every task calls
  `get_worker_cpu_time` on the dask workers, but `CPUAccountingPlugin`, which
  sets `cpu_accounting_monitor`, is only registered for local clusters. On
  Slurm every subflow (basiccal, selfcal, applysol) failed at its first task
  with `AttributeError: 'Worker' object has no attribute
  'cpu_accounting_monitor'`, logged as "Error in spliting …" (run
  `20261006075631629`). The patch registers the plugin on both Slurm clients and
  makes `get_worker_cpu_time` return 0 if it is missing.

Calibration subflows (first only with `--no_polcal`; second on any rerun with missing crossphase tables):

* **`6877129`** `selfcal_subflow` (`paircars/pipeline/flows.py`) never set
  `selfcal_leakage`. A successful self-calibration then ended in
  `UnboundLocalError`, and the pipeline imaged with the calibrator solutions
  only (run `20261007043048979`). The patch sets it to `[]`.
* **`395cdff`** On a rerun, `basic_cal_subflow` reused existing calibrator
  tables only if a crossphase (`.kcrosscal`) table existed for every channel;
  those are only made with polcal (and probably missing with polcal too when
  no calibrator gives a crossphase solution; untested). It then found nothing to do, reported
  failure, and the master flow went on "solely using self-calibration". The
  patch requires crossphase tables only with polcal, and counts a channel as
  done only when all required tables exist.

Not patched: the GIF step at the end of primary-beam correction fails ("all
input arrays must have the same shape", PNGs of different sizes) and the task
then reports "Primary beam correction is failed" although the corrected FITS,
HPC FITS and PNGs are written.

Upstream write-up for André: `docs/paircars-upstream.md`.

* Compute nodes cannot reach the remote logger ("Internet connection is not
  available for remote logging"), so progress emails may not arrive.

Useful for burst work: `--timerange`, `--freqrange`, `--image_timeres`, and
`--do_forcereset_weightflag`. ASVO/AOFlagger flags and zero weights cut out
solar bursts (see `src/solarburst/reflag.py`).

`--timerange` must lie inside the unflagged data. The first and last seconds of
an observation are flagged (quack time). If the range reaches into them, imaging
stops with "Please provide valid time range between …", produces no images, and
the run ends "Unsuccessful" after calibration has finished. For 1348547272 the
valid range is 04:27:41–04:32:23.

Workers are separate `cpu-daily` jobs; the master asks Slurm for at most
8 CPUs and 16 GB. Do not start a second run of the same observation while
one is in the queue.

## First working run: 2022-09-30 burst, 7 Oct 2026

Target 1348547272 ch112 (143.4 MHz), calibrator 3C444 (1348574416) ch112,
`--do_forcereset_weightflag --timerange 2022/09/30/04:28:30~2022/09/30/04:29:02
--image_timeres 4 --pol I --no_polcal --keep_calibrated_ms --cpu_frac 0.05
--mem_frac 0.05 --max_worker 1`. Calibration on 3C444 took 16 min,
self-calibration 8 min, applying and imaging about 15 min.

At 04:28:44, primary-beam corrected Stokes I, beam 2.5′ × 1.3′:

| | peak (Jy/beam) | off-Sun rms | peak/rms | peak position |
|---|---|---|---|---|
| 3C444 only (run `20261007043048979`) | 4.9e5 | 7.0e3 | 70 | (+331″, +101″) |
| 3C444 + self-cal (run `20261007142908205`) | 1.13e6 | 3.6e3 | 312 | (+306″, +101″) |

Products: `/scratch/$USER/paircars/out/1348547272/20220930/1348547272_target/`
(`imagedir_…_basiccal_only` and `calibrated_ms_basiccal_only` are the 3C444-only
run). Comparison with hyperdrive + wsclean:
`figures/flare20220930/paircars_vs_hyperdrive_042844.png`.
