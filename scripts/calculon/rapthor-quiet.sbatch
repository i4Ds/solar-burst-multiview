#!/bin/bash
# Run rapthor (rapthor-mwa image) on one quiet-Sun MS, on a CPU node.
#
#   sbatch -M calc-cpu --export=ALL,RUN=1133149192_ch84_A,SRC_MS=/path/to/x.ms,CONF=$HOME/mwa-repo-scripts/rapthor \
#     ~/mwa-repo-scripts/rapthor-quiet.sbatch
#
# RUN     name of the run; the parset is $CONF/quiet_$RUN.parset and its dir_working
#         must be /scratch/$USER/rapthor/$RUN
# SRC_MS  calibrated MS (DATA column); copied into $D/input/ so the original is untouched
# CONF    directory holding the parset and the strategy file (configs/rapthor in the repo)
# Status: ~/overnight/rapthor_$RUN.md (Slurm mail does not arrive on calculon).
#SBATCH --job-name=rapthor
#SBATCH --partition=cpu-daily
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --mem=120G
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x-%j.out

set -euo pipefail
source "$HOME/mwa/mwa-env.sh"
: "${RUN:?}" "${SRC_MS:?}" "${CONF:?}"

D=/scratch/$USER/rapthor/$RUN
ST=$HOME/overnight/rapthor_$RUN.md
mkdir -p "$D/input" "$D/tmp" "$HOME/overnight"
note() { echo "- $(date '+%Y-%m-%d %H:%M') $*" >> "$ST"; }
echo "# rapthor $RUN, job $SLURM_JOB_ID on $(hostname)" > "$ST"
trap 'note "exited with code $? (log ~/mwa/logs/rapthor-$SLURM_JOB_ID.out, rapthor log $D/logs)"' EXIT

ms=$(basename "$SRC_MS")
[[ -d $D/input/$ms ]] || cp -a "$SRC_MS" "$D/input/"
cp "$CONF/quiet_$RUN.parset" "$D/run.parset"
cp "$CONF"/strategy_*.py "$D/"
note "input $SRC_MS copied; starting rapthor"

export TMPDIR=$D/tmp
singularity exec --env OPENBLAS_NUM_THREADS=1,TMPDIR="$TMPDIR" \
  --bind /scratch,/mnt/nas05 "$RAPTHOR_SIF" rapthor "$D/run.parset"

note "rapthor finished; images:"
find "$D/images" -name "*.fits" 2>/dev/null | sort >> "$ST" || true
