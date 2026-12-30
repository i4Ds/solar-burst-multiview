#!/bin/bash
# One stage of the quiet-Sun pipeline. Submitted by the controller with
#   sbatch -M calc-cpu -p cpu-daily -c N --mem M --time T -J qs-<stage> -o <log> \
#     qs-stage.sbatch <root> <obsid> <state-key> -- <command...>
# Resources come from configs/quiet/controller.yaml; the command from the column
# modules (qs/columns/*.py) or the data stages (qs/controller.py).
set -uo pipefail
QS_BIN=${QS_BIN:-$HOME/mwa/qs/bin}
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
# P-AIRCARS version: always the recipe's (paircars.version), never one inherited
# from the submitting shell. env.sh exports PAIRCARS_ENV and sbatch passes the
# environment on, so an old value would otherwise follow every job (19 Dec 2026:
# the first gate runs used the old version this way).
unset PAIRCARS_ENV
export PAIRCARS_VERSION=$(grep -A40 '^paircars:' "$QS_BIN/configs/${QS_PROFILE:-quiet}/recipe.yaml" | sed -n 's/^  version: *\([a-z]*\).*/\1/p' | head -1)
source "$HOME/paircars/env.sh" >/dev/null 2>&1
export PYTHONPATH=$QS_BIN OPENBLAS_NUM_THREADS=${OPENBLAS_NUM_THREADS:-1}
export QS_LOG=${QS_LOG:-}
cd "$QS_BIN" || exit 1
echo "node $(hostname) job ${SLURM_JOB_ID:-} $(date '+%F %T')"
python -m qs.run "$@"
