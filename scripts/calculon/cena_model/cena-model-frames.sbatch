#!/bin/bash
# CASA SuperUniform 0.5 s frames from CORRECTED_DATA after the model-based Cen A bandpass.
# Array 0-7: 1 Dec x four bands, then 4 Dec x four bands. START/STOP select frames
# (default: a 6-frame test at mid-scan).
#   sbatch -M calc-cpu --export=ALL,START=0,STOP=592 ~/mwa/cena_model/cena-model-frames.sbatch
#SBATCH --job-name=cm-fr
#SBATCH --partition=cpu-daily
#SBATCH --time=23:59:00
#SBATCH -n1 -c8 --mem=48G
#SBATCH --array=0-7
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
BANDS=("108 84-85" "162 125-126" "217 169-170" "240 187-188")
SUNS=(1132976944 1133236216)
i=${SLURM_ARRAY_TASK_ID}
SUN=${SUNS[$((i / 4))]}
read -r LABEL PAIR <<< "${BANDS[$((i % 4))]}"
Q=/scratch/$USER/mwa/quiet_noon
MS=$Q/$SUN/cal_model/${SUN}_ch${PAIR}_0p5s.ms
OUT=$Q/$SUN/casa_su_model
mkdir -p "$OUT/tmp-$LABEL"
export TMPDIR="$OUT/tmp-$LABEL" TMP="$OUT/tmp-$LABEL" TEMP="$OUT/tmp-$LABEL" OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$HOME/mwa/sharma2020"
cd "$OUT"
echo "node=$(hostname) sun=$SUN label=$LABEL pair=$PAIR"
python "$HOME/mwa/sharma2020/quiet_noon_casa_snap.py" "$MS" "$OUT/${LABEL}MHz" \
  --metafits "$Q/$SUN/$SUN.metafits" --all-frames \
  --start "${START:-286}" --stop "${STOP:-292}" --int-s 0.5 --datacolumn corrected
echo "CM_FRAMES_OK $SUN $LABEL"
