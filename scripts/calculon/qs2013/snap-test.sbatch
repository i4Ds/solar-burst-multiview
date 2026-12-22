#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 8 --mem=32G -t 02:00:00 -J qs2013-snap
#SBATCH -o /scratch/andre_csillaghy/paircars/logs/%x_%j.log
# 1 December 2015 Sun (1132976944), 10 s from mid-scan, imaged before any self-calibration with
# the bandpass of: Cen A the same day (-2.8 h), Cen A 8 Dec (+7 d), Hyd A 17 Sep 2014 (-440 d),
# Cen A 27 Aug 2014 (-461 d), and no bandpass. Copy of the data; the originals are not touched.
set -euo pipefail
O=/scratch/$USER/qs2013_snap; mkdir -p $O
SUN=/scratch/$USER/qs/1132976944/raw
B=/scratch/$USER/paircars/out
CODE=$(dirname "$0"); [[ -f $CODE/snap_cal.py ]] || CODE=~/mwa/qs2013
source ~/paircars/env.sh >/dev/null 2>&1
declare -A CAL=(
  [near]="qs2_1132976944_ch%s/20151201/calibrators/caltables/calibrator_1132966928_ch_%s.bcal"
  [d7]="qs2_1133581016_ch%s/20151208/calibrators/caltables/calibrator_1133571896_ch_%s.bcal"
  [d440]="qs2_1094959208_ch%s/20140917/calibrators/caltables/calibrator_1094949488_ch_%s.bcal"
  [d461]="qs2_1093148224_ch%s/20140827/calibrators/caltables/calibrator_1093159024_ch_%s.bcal"
  [none]="")
for pr in ${PAIRS:-84-85 169-170}; do
  lo=${pr%-*}; hi=${pr#*-}
  for k in near d7 d440 d461 none; do
    ms=$O/sun_${k}_ch$pr.ms
    if [[ -n ${CAL[$k]} ]]; then
      python $CODE/snap_cal.py $SUN/1132976944_ch$pr.ms $ms 10 \
        $B/$(printf "${CAL[$k]}" $pr $lo) $B/$(printf "${CAL[$k]}" $pr $hi)
    else
      python $CODE/snap_cal.py $SUN/1132976944_ch$pr.ms $ms 10
    fi
    singularity exec -B /scratch ~/mwa/images/mwa-demo_cuda12.5.1.sif env OPENBLAS_NUM_THREADS=1 \
      wsclean -name $O/sun_${k}_ch$pr -size 1024 1024 -scale 0.5amin -weight briggs 0 \
        -niter 3000 -mgain 0.85 -auto-threshold 3 -pol I -j 8 -no-update-model-required $ms
    rm -rf $ms
  done
done
python $CODE/snap_metrics.py $O > $O/metrics.csv
cat $O/metrics.csv
touch $O/SNAP_OK
