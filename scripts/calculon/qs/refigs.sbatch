#!/bin/bash
# Redo the pipeline figures (python -m qs.figs) of finished days, e.g. after a figure
# change. A figure that fails keeps its previous version.
#   sbatch -M calc-cpu ~/mwa/qs/bin/qs/refigs.sbatch <obsid> [<obsid> ...]
#   ONLY="25_pc_aia24_maps 27_pc_movie" sbatch ...   redoes only these figures
#SBATCH --job-name=qs-refigs
#SBATCH --partition=cpu-daily
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --output=/home2/%u/qs/logs/refigs-%j.out
set -uo pipefail
QS_BIN=${QS_BIN:-$HOME/mwa/qs/bin}
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
export PYTHONPATH=$QS_BIN MPLBACKEND=Agg
cd "$QS_BIN" || exit 1
ROOT=/scratch/$USER/qs
for o in "$@"; do
  echo "== $o $(date +%F_%T)"
  python -m qs.figs "$ROOT" "$o" ${ONLY:-} 2>&1 | grep -v "^ *warnings.warn" | tail -5
done
echo "REFIGS_DONE $(date +%F_%T)"
