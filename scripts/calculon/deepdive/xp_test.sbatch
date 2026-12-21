#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 2 --mem 16G -t 24:00:00 -J xptest
# Deep dive 26 March 2015: rerun pair 153-154 (195-197 MHz) with a replaced cross-hand phase.
#   sbatch xp_test.sbatch <variant: smooth|cena>
# The pipeline's own run of this pair is left untouched; the test writes to out/xp<variant>_1111376776_ch153-154.
set -uo pipefail
V=$1; PAIR=153-154; SUN=1111376776; CAL=1111367952
R=/scratch/$USER/qs/xptest; P=/scratch/$USER/paircars
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
mkdir -p $R/raw $R/cal_$V
# the pair from the NAS tars (once; both variants share it)
exec 9>$R/extract.lock; flock 9
NAS=/mnt/nas05/data02/MWA_data/data/mwa_data2
[ -d $R/raw/${SUN}_ch$PAIR.ms ] || tar -xf $NAS/${SUN}_1125020_ms.tar -C $R/raw ./${SUN}_ch$PAIR.ms ./${SUN}.metafits
[ -d $R/raw/${CAL}_ch$PAIR.ms ] || tar -xf $NAS/${CAL}_1125021_ms.tar -C $R/raw ./${CAL}_ch$PAIR.ms ./${CAL}.metafits
flock -u 9
TAG=xp${V}_${SUN}_ch$PAIR
rm -rf $P/out/$TAG $P/work/$TAG
python ~/qs/xp_tables.py $P/out/qs2_${SUN}_ch$PAIR/20150326/calibrators/caltables $P/out/$TAG/20150326/calibrators/caltables $V 153 154 || exit 1
# calibrator MS in its own folder (P-AIRCARS writes next to it)
rm -rf $R/cal_$V/*; cp -a $R/raw/${CAL}_ch$PAIR.ms $R/raw/${CAL}.metafits $R/cal_$V/
OPTS="--do_forcereset_weightflag --pol IQUV --cpu_frac 0.05 --mem_frac 0.10 --cluster --partition cpu-daily --max_worker 1 --walltime 23:59:00 --keep_calibrated_ms"   # recipe paircars.options, 21 Dec 2026
J=/scratch/$USER/qs/jobs/${SLURM_JOB_ID}_$TAG; mkdir -p $J
cp -p ~/mwa/qs/bin/burst_series.sh ~/mwa/qs/bin/paircars_submit.py $J/
env NO_NOTIFY=1 SUN=$SUN SRC_MS=$R/raw/${SUN}_ch$PAIR.ms METAFITS=$R/raw/${SUN}.metafits TAG=$TAG LABEL=qs \
    TRANGE=2015/03/26/03:46:08~2015/03/26/03:50:49 TRES=10 DATEDIR=20150326 PC_OPTIONS="$OPTS" SILENT_MIN=120 \
    CAL=$CAL CALDIR=$R/cal_$V EXTRA="" bash $J/burst_series.sh
grep "P-AIRCARS:" ~/overnight/${TAG}_qs.md | tail -1
python ~/qs/iquv_mean.py "$P/out/$TAG/20150326/${SUN}_target/imagedir_*_qs/final_hpcs/time_*_pol_IQUV_pbcor_HPC.fits" xp$V ~/qs/deepdive_maps
grep -h "Searching for existing\|Crosshand phase tables\|crossphasecal(" $P/out/$TAG/20150326/*.log $P/work/$TAG/*/*.log 2>/dev/null | head
echo XPTEST_DONE $V
