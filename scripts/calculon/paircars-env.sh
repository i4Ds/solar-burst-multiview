# P-AIRCARS on calculon. Source this; do not execute it.
# The conda env lives on $HOME (NFS, visible on every node). Beam files,
# udocker images, and job scratch live on BeeGFS.

export PAIRCARS_ROOT="${PAIRCARS_ROOT:-$HOME/paircars}"
export PAIRCARS_PREFIX="$PAIRCARS_ROOT/miniforge3"
export PAIRCARS_DATA="${PAIRCARS_DATA:-/scratch/$USER/paircars}"

# P-AIRCARS calls sinfo and sbatch with no cluster flag. cpu-daily exists
# only on calc-cpu. The GPU cluster is the default client cluster.
export SLURM_CLUSTERS="${SLURM_CLUSTERS:-calc-cpu}"

export PYTHONNOUSERSITE=1
unset PYTHONPATH

mkdir -p "$PAIRCARS_DATA/tmp" "$PAIRCARS_DATA/work" "$PAIRCARS_DATA/logs" "$PAIRCARS_DATA/out"
export TMPDIR="$PAIRCARS_DATA/tmp"
export TMP="$TMPDIR"
export TEMP="$TMPDIR"

# shellcheck disable=SC1091
source "$PAIRCARS_PREFIX/etc/profile.d/conda.sh"
# Which P-AIRCARS: PAIRCARS_VERSION=old|new|latest|pypi (see docs/calculon-paircars.md).
#   old   ~/paircars/P-AIRCARS           env paircars_env     tag calculon-old  (fa4aa91, 1 Oct 2026, + 4 patches)
#   new   ~/paircars/P-AIRCARS-upstream  env paircars_up_env  tag calculon-new  (ddd88cb, 6 Nov 2026, + 3 patches)
#   latest ~/paircars/P-AIRCARS-latest  env paircars_latest_env  branch calculon-latest of i4Ds/P-AIRCARS (upstream master + our open fixes)
#   pypi  PyPI 3.0.6                     env paircars
# Each env is an editable install of its own clone, and Slurm workers start with
# the master's Python, so the whole run follows this choice. PAIRCARS_ENV, if
# set, overrides it (older scripts use that).
if [ -n "${PAIRCARS_ENV:-}" ]; then
  case "$PAIRCARS_ENV" in
    paircars_env)    PAIRCARS_VERSION=old ;;
    paircars_up_env) PAIRCARS_VERSION=new ;;
    paircars_latest_env) PAIRCARS_VERSION=latest ;;
    paircars)        PAIRCARS_VERSION=pypi ;;
    *)               PAIRCARS_VERSION=custom ;;
  esac
else
  PAIRCARS_VERSION="${PAIRCARS_VERSION:-new}"
  case "$PAIRCARS_VERSION" in
    old)  PAIRCARS_ENV=paircars_env ;;
    new)  PAIRCARS_ENV=paircars_up_env ;;
    latest) PAIRCARS_ENV=paircars_latest_env ;;
    pypi) PAIRCARS_ENV=paircars ;;
    *)    echo "env.sh: PAIRCARS_VERSION must be old, new, latest or pypi (got '$PAIRCARS_VERSION')" >&2
          return 1 2>/dev/null || exit 1 ;;
  esac
fi
export PAIRCARS_VERSION PAIRCARS_ENV
conda activate "$PAIRCARS_ENV"

# Pass-through sinfo (see paircars-bin/sinfo): the site wrapper in /usr/local/bin
# adds --clusters=all and a fixed -O format that P-AIRCARS cannot parse.
export PATH="$PAIRCARS_ROOT/bin:$PATH"

# Postgres runs in udocker (proot) on the login node and is slow to accept
# connections; with Prefect's defaults (5 s connect, 10 s query) the server
# answered 500 (asyncpg TimeoutError) and P-AIRCARS runs aborted (9 Oct 2026).
export PREFECT_SERVER_DATABASE_CONNECTION_TIMEOUT=60
export PREFECT_SERVER_DATABASE_TIMEOUT=120
