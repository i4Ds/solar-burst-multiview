#!/bin/bash
# Quiet-Sun controller loop: one tick every TICK minutes, then resubmits itself
# before the wall time. --dependency=singleton (same job name) guarantees that
# never two controllers run. scrontab is disabled on calculon, so this job is
# what keeps the pipeline going while the laptop is closed.
#
#   sbatch -M calc-cpu ~/mwa/qs/bin/qs/qs-controller.sbatch       (install.sh does this)
#   scancel -M calc-cpu -n qs-controller                           (stop it)
#
# Stop it gracefully: touch ~/qs/STOP (the loop exits and does not resubmit).
#SBATCH --job-name=qs-controller
#SBATCH --partition=cpu-daily
#SBATCH -n1 -c1 --mem=4G
#SBATCH --time=23:50:00
#SBATCH --dependency=singleton
#SBATCH --output=/home2/andre_csillaghy/qs/logs/controller_%j.log
set -uo pipefail
QS_BIN=${QS_BIN:-$HOME/mwa/qs/bin}
TICK=${TICK:-10}
STOPFILE=$HOME/qs/STOP
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
# P-AIRCARS version: always the recipe's (paircars.version), never one inherited
# from the submitting shell. env.sh exports PAIRCARS_ENV and sbatch passes the
# environment on, so an old value would otherwise follow every job (19 Dec 2026:
# the first gate runs used the old version this way).
unset PAIRCARS_ENV
export PAIRCARS_VERSION=$(grep -A40 '^paircars:' "$QS_BIN/configs/quiet/recipe.yaml" | sed -n 's/^  version: *\([a-z]*\).*/\1/p' | head -1)
source "$HOME/paircars/env.sh" >/dev/null 2>&1
export PYTHONPATH=$QS_BIN
cd "$QS_BIN" || exit 1
t_end=$(( $(date +%s) + 23 * 3600 ))
# The next controller is queued now and starts when this one ends (singleton).
[[ -f $STOPFILE ]] || sbatch -M calc-cpu "$QS_BIN/qs/qs-controller.sbatch" >/dev/null
while (( $(date +%s) < t_end )); do
  [[ -f $STOPFILE ]] && { echo "$(date '+%F %T') STOP file present, exiting"; scancel -M calc-cpu -n qs-controller -t PENDING; exit 0; }
  python -m qs.controller || echo "$(date '+%F %T') tick failed"
  sleep $(( TICK * 60 ))
done
echo "$(date '+%F %T') wall time reached; the queued controller continues"
