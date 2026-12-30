#!/bin/bash
# Bursts pipeline controller loop (30 Dec 2026): the quiet-Sun controller (qs/controller.py)
# with QS_PROFILE=active (configs/active), its own code copy (~/mwa/active/bin), state root
# (/scratch/$USER/active), status (~/active) and job names (as-*). One tick every TICK
# minutes; resubmits itself before the wall time; singleton, so never two at once.
#
#   sbatch -M calc-cpu ~/mwa/active/bin/qs/as-controller.sbatch   (install-active.sh --start)
#   touch ~/active/STOP                                           (stop gracefully)
#SBATCH --job-name=as-controller
#SBATCH --partition=cpu-daily
#SBATCH -n1 -c1 --mem=4G
#SBATCH --time=23:50:00
#SBATCH --dependency=singleton
#SBATCH --output=/home2/andre_csillaghy/active/logs/controller_%j.log
set -uo pipefail
export QS_PROFILE=active
export QS_BIN=$HOME/mwa/active/bin          # the stage jobs (qs-stage.sbatch) inherit this
export QS_LOCKS=$HOME/active/locks
TICK=${TICK:-10}
STOPFILE=$HOME/active/STOP
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
unset PAIRCARS_ENV
export PAIRCARS_VERSION=$(grep -A40 '^paircars:' "$QS_BIN/configs/active/recipe.yaml" | sed -n 's/^  version: *\([a-z]*\).*/\1/p' | head -1)
source "$HOME/paircars/env.sh" >/dev/null 2>&1
export PYTHONPATH=$QS_BIN
cd "$QS_BIN" || exit 1
t_end=$(( $(date +%s) + 23 * 3600 ))
[[ -f $STOPFILE ]] || sbatch -M calc-cpu "$QS_BIN/qs/as-controller.sbatch" >/dev/null
while (( $(date +%s) < t_end )); do
  [[ -f $STOPFILE ]] && { echo "$(date '+%F %T') STOP file present, exiting"; scancel -M calc-cpu -n as-controller -t PENDING; exit 0; }
  python -m qs.controller || echo "$(date '+%F %T') tick failed"
  sleep $(( TICK * 60 ))
done
echo "$(date '+%F %T') wall time reached; the queued controller continues"
