#!/bin/bash
# 12 July 2014: CASA SuperUniform 10 s frames (all 24) from CORRECTED_DATA, per calibrator.
# Array: 0-3 3C444 x four bands, 4-7 Vir A.
#   sbatch -M calc-cpu ~/mwa/jul12/jul12-frames.sbatch
#SBATCH --job-name=j12-fr
#SBATCH --partition=cpu-daily
#SBATCH --time=08:00:00
#SBATCH -n1 -c8 --mem=48G
#SBATCH --array=0-7
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
BANDS=("108 84-85" "162 125-126" "217 169-170" "240 187-188")
TAGS=(3C444 VirA)
SUN=1089174016
i=${SLURM_ARRAY_TASK_ID}
TAG=${TAGS[$((i / 4))]}
read -r LABEL PAIR <<< "${BANDS[$((i % 4))]}"
Q=/scratch/$USER/mwa/quiet_noon
MS=$Q/$SUN/cal_$TAG/${SUN}_ch${PAIR}.ms
OUT=$Q/$SUN/casa_su_$TAG${SUFFIX:-}   # SUFFIX=_sunpc: Sun phase centre (default since 4 Dec 2026)
mkdir -p "$OUT/tmp-$LABEL"
export TMPDIR="$OUT/tmp-$LABEL" TMP="$OUT/tmp-$LABEL" TEMP="$OUT/tmp-$LABEL" OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$HOME/mwa/sharma2020"
cd "$OUT"
echo "node=$(hostname) sun=$SUN tag=$TAG label=$LABEL pair=$PAIR"
python "$HOME/mwa/sharma2020/quiet_noon_casa_snap.py" "$MS" "$OUT/${LABEL}MHz" \
  --metafits "$Q/$SUN/$SUN.metafits" --all-frames --int-s 10 --datacolumn corrected
echo "J12_FRAMES_OK $SUN $TAG $LABEL"
