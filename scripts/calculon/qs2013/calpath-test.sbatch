#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 2 --mem=8G -t 23:59:00 -J qs2013-calpath
#SBATCH -o /scratch/andre_csillaghy/paircars/logs/%x_%A_%a.log
# 2013 calibrator test, second form (docs/qs-2013-calibrators.md), 1 December 2015 Sun 1132976944:
# the calibrator goes through P-AIRCARS's own calibrator step, exactly as in the quiet-Sun
# controller (qs/steps.py: --cal_datadir/--cal_metafits, no --no_basic_cal), only the calibrator
# date changes. P-AIRCARS refuses a calibrator more than 24 h away, so this runs the private copy
# made by paircars-calmax-setup.sbatch (env paircars_qs2013_env, limit 1000 days).
#   VARIANT=near   Cen A 1132966928, same day (-2.8 h): control, must reproduce qs2_1132976944_ch<pair>
#   VARIANT=d7     Cen A 1133571896, +7 days
#   VARIANT=d440   Hyd A 1094949488, -440 days (the gap the Nov 2013 days have to 2014)
# The first form (bandpass applied outside P-AIRCARS, then --no_basic_cal) lost every tile beyond
# 1 km in self-calibration whatever the calibrator, see the doc.
#   sbatch --array=0-8%4 ~/mwa/qs2013/calpath-test.sbatch
set -euo pipefail
VARIANTS=(near d7 d440); PAIRS=(84-85 125-126 169-170)
if [[ -n ${SLURM_ARRAY_TASK_ID:-} ]]; then
  VARIANT=${VARIANTS[$((SLURM_ARRAY_TASK_ID / 3))]}; PAIR=${PAIRS[$((SLURM_ARRAY_TASK_ID % 3))]}
fi
: "${VARIANT:?}" "${PAIR:?}"
echo "variant $VARIANT pair $PAIR"
declare -A CALOBS=([near]=1132966928 [d7]=1133571896 [d440]=1094949488)
CAL=${CALOBS[$VARIANT]}
SUNOBS=1132976944
Q=/scratch/$USER/qs/$SUNOBS
P=/scratch/$USER/paircars
CALDIR=$P/data/qs_${CAL}_ch$PAIR
[[ -d $CALDIR/${CAL}_ch$PAIR.ms && -f $CALDIR/$CAL.metafits ]] || { echo "no calibrator data in $CALDIR"; exit 1; }
# Sun input: the raw pair MS is gone (controller cleanup, 22 Dec 2026); the uncalibrated full-scan
# copy made from it by full-test.sbatch VARIANT=none is the same data.
RAW=$Q/raw/${SUNOBS}_ch$PAIR.ms
[[ -d $RAW ]] || RAW=/scratch/$USER/qs2013_full/none/${SUNOBS}_ch$PAIR.ms
# run from /scratch: in the home folder, ~/paircars would shadow the package for "python -"
cd /scratch/$USER/qs2013_full
export PAIRCARS_ENV=paircars_qs2013_env
source ~/paircars/env.sh >/dev/null 2>&1
python - <<'E'
import inspect, paircars, paircars.pipeline.master_flow as m
assert "/P-AIRCARS-qs2013/" in paircars.__file__, paircars.__file__
assert "1000 * 24 * 3600" in inspect.getsource(m)
print("private P-AIRCARS:", paircars.__file__)
E
echo "run-mwa-masterflow: $(command -v run-mwa-masterflow)"
TRANGE=$(python -c "import json;print(json.load(open('$Q/derive.json'))['pairs']['$PAIR']['trange'])")
OPTS=$(python -c "import yaml;print(' '.join(yaml.safe_load(open('$HOME/mwa/qs/bin/configs/quiet/recipe.yaml'))['paircars']['options'].split()))")
jd=/scratch/$USER/qs/jobs/${SLURM_JOB_ID}_qs2013cal_$VARIANT; mkdir -p $jd
cp ~/mwa/qs/bin/burst_series.sh ~/mwa/qs/bin/paircars_submit.py $jd/
# burst_series.sh must stop at upstream's end line (fixed on 24 Dec 2026); refuse an old copy
grep -q "pipeline is successfully executed" $jd/burst_series.sh || { echo "burst_series.sh lacks the upstream end line"; exit 1; }
env NO_NOTIFY=1 SUN=$SUNOBS SRC_MS=$RAW METAFITS=$Q/raw/$SUNOBS.metafits \
  TAG=qs2013cal_${VARIANT}_ch$PAIR LABEL=qs TRANGE="$TRANGE" TRES=10 DATEDIR=20151201 \
  PC_OPTIONS="$OPTS" CAL=$CAL CALDIR=$CALDIR EXTRA= SILENT_MIN=120 \
  bash $jd/burst_series.sh
# proof that the far calibrator was used, not dropped
ls $P/out/qs2013cal_${VARIANT}_ch$PAIR/20151201/calibrators/caltables/ 2>/dev/null | grep "calibrator_$CAL" \
  || echo "WARNING: no calibrator_$CAL tables in the output"
echo "QS2013_CALPATH_DONE $VARIANT $PAIR"
