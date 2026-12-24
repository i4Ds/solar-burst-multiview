#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 2 --mem=16G -t 23:59:00 -J qs2013-full
#SBATCH -o /scratch/andre_csillaghy/paircars/logs/%x_%A_%a.log
# Full P-AIRCARS test for the 2013 calibrators (docs/qs-2013-calibrators.md), 1 December 2015
# Sun 1132976944, recipe v2 options (configs/quiet/recipe.yaml), one variant and one pair per job:
#   VARIANT=near   Sun data divided by the Cen A bandpass of the same day (-2.8 h), then
#                  P-AIRCARS --no_basic_cal (control: same calibrator as the existing qs2 run,
#                  applied the way the far ones are)
#   VARIANT=d7     ... Cen A 8 Dec 2015 (+7 days)
#   VARIANT=d440   ... Hyd A 17 Sep 2014 (-440 days, the gap the Nov 2013 days have to 2014)
#   VARIANT=none   raw Sun data, P-AIRCARS --no_basic_cal (self-calibration only)
# P-AIRCARS refuses a calibrator more than 24 h from the target (master_flow.py,
# abs(cal_obsid - target_obsid) < 24*3600), so the far bandpass is applied before P-AIRCARS.
# Submit as one array, 12 tasks (4 variants x 3 pairs), at most 4 P-AIRCARS runs at once
# (the quiet-Sun controller runs its own; they share one Prefect server):
#   rm -rf /scratch/$USER/qs2013_full/{near,d7,d440}   # partial copies from 427439
#   sbatch --array=0-11%4 ~/mwa/qs2013/full-test.sbatch
# or one task: sbatch --export=ALL,VARIANT=d7,PAIR=84-85 ~/mwa/qs2013/full-test.sbatch
set -euo pipefail
VARIANTS=(near d7 d440 none); PAIRS=(84-85 125-126 169-170)
if [[ -n ${SLURM_ARRAY_TASK_ID:-} ]]; then
  VARIANT=${VARIANTS[$((SLURM_ARRAY_TASK_ID / 3))]}; PAIR=${PAIRS[$((SLURM_ARRAY_TASK_ID % 3))]}
fi
: "${VARIANT:?}" "${PAIR:?}"
echo "variant $VARIANT pair $PAIR"
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new   # recipe v2: paircars.version new
lo=${PAIR%-*}; hi=${PAIR#*-}
SUNOBS=1132976944
Q=/scratch/$USER/qs/$SUNOBS
B=/scratch/$USER/paircars/out
CODE=~/mwa/qs2013
declare -A CAL=(
  [near]="qs2_1132976944_ch%s/20151201/calibrators/caltables/calibrator_1132966928_ch_%s.bcal"
  [d7]="qs2_1133581016_ch%s/20151208/calibrators/caltables/calibrator_1133571896_ch_%s.bcal"
  [d440]="qs2_1094959208_ch%s/20140917/calibrators/caltables/calibrator_1094949488_ch_%s.bcal"
  [none]="")
O=/scratch/$USER/qs2013_full/$VARIANT; mkdir -p $O
MS=$O/${SUNOBS}_ch$PAIR.ms
source ~/paircars/env.sh >/dev/null 2>&1
# Input: the raw pair MS, or, once the controller's cleanup step has removed it (it did on
# 22 Dec 2026, 15:45), the full-scan uncalibrated copy that VARIANT=none made from it.
RAW=$Q/raw/${SUNOBS}_ch$PAIR.ms
[[ -d $RAW ]] || RAW=/scratch/$USER/qs2013_full/none/${SUNOBS}_ch$PAIR.ms
# Write to $MS.tmp and rename when done, so a killed run never leaves an uncalibrated
# copy at $MS that a rerun would take as ready (427439 left such copies; delete them first).
if [[ ! -d $MS ]]; then
  rm -rf $MS.tmp
  if [[ -n ${CAL[$VARIANT]} ]]; then
    python $CODE/snap_cal.py $RAW $MS.tmp 1e6 \
      $B/$(printf "${CAL[$VARIANT]}" $PAIR $lo) $B/$(printf "${CAL[$VARIANT]}" $PAIR $hi)
  else
    python $CODE/snap_cal.py $RAW $MS.tmp 1e6
  fi
  mv $MS.tmp $MS
fi
TRANGE=$(python -c "import json;print(json.load(open('$Q/derive.json'))['pairs']['$PAIR']['trange'])")
OPTS=$(python -c "import yaml;print(' '.join(yaml.safe_load(open('$HOME/mwa/qs/bin/configs/quiet/recipe.yaml'))['paircars']['options'].split()))")
jd=/scratch/$USER/qs/jobs/${SLURM_JOB_ID}_qs2013_$VARIANT; mkdir -p $jd
cp ~/mwa/qs/bin/burst_series.sh ~/mwa/qs/bin/paircars_submit.py $jd/
# burst_series.sh must stop at upstream's end line "pipeline is successfully executed". Before
# the fix of 24 Dec 2026 it waited only for "P-AIRCARS execution is finished", restarted finished
# runs, and the restart imaged without solutions over the good images (427973/427978: 3 of 12).
grep -q "pipeline is successfully executed" $jd/burst_series.sh || { echo "burst_series.sh lacks the upstream end line"; exit 1; }
env NO_NOTIFY=1 SUN=$SUNOBS SRC_MS=$MS METAFITS=$Q/raw/$SUNOBS.metafits \
  TAG=qs2013_${VARIANT}_ch$PAIR LABEL=qs TRANGE="$TRANGE" TRES=10 DATEDIR=20151201 \
  PC_OPTIONS="$OPTS" CAL= CALDIR= EXTRA=--no_basic_cal SILENT_MIN=120 \
  bash $jd/burst_series.sh
echo "QS2013_FULL_DONE $VARIANT $PAIR"
