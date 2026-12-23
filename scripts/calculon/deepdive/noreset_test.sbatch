#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 2 --mem 16G -t 24:00:00 -J noreset
# 3 Dec 2015 test (23 Dec 2026): pair 93-94 without --do_forcereset_weightflag and with .reset markers, so P-AIRCARS keeps
# the archive flags of Sun and Cen A (edge/centre channels, broken tiles). Everything else as the
# pipeline's successful run qs2_1133149192_ch93-94 (recipe options, mem_frac 0.20 from F2).
# The pipeline's own run is left untouched; the test writes to out/noreset_1133149192_ch93-94.
#   sbatch noreset_test.sbatch
set -uo pipefail
PAIR=93-94; SUN=1133149192; CAL=1133139776; DATEDIR=20151203
TRANGE=2015/12/03/03:39:43~2015/12/03/03:44:24
R=/scratch/$USER/qs/noreset_test; P=/scratch/$USER/paircars
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
mkdir -p $R/raw $R/cal
NAS=/mnt/nas05/data02/MWA_data/data/mwa_data2
[ -d $R/raw/${SUN}_ch$PAIR.ms ] || tar -xf $NAS/${SUN}_1124500_ms.tar -C $R/raw ./${SUN}_ch$PAIR.ms ./${SUN}.metafits
[ -d $R/raw/${CAL}_ch$PAIR.ms ] || tar -xf $NAS/${CAL}_1124501_ms.tar -C $R/raw ./${CAL}_ch$PAIR.ms ./${CAL}.metafits
TAG=noreset_${SUN}_ch$PAIR
rm -rf $P/out/$TAG $P/work/$TAG $P/data/$TAG $R/sun $R/cal/*
# fresh copies: P-AIRCARS writes into its inputs
mkdir -p $R/sun; cp -a $R/raw/${SUN}_ch$PAIR.ms $R/sun/; cp -a $R/raw/${CAL}_ch$PAIR.ms $R/raw/${CAL}.metafits $R/cal/
# without the option P-AIRCARS still clears the flags of a file that has no .reset marker
# (casatasks.reset_weights_and_flags); the marker keeps them, as in the 4 Dec 2015 test (ch77_flag_cena.py)
touch $R/sun/${SUN}_ch$PAIR.ms/.reset $R/cal/${CAL}_ch$PAIR.ms/.reset
# the one change: no --do_forcereset_weightflag (+ the .reset markers above) (recipe paircars.options of 23 Dec 2026 otherwise, mem_frac 0.20 as the F2 retry)
OPTS="--pol IQUV --cpu_frac 0.05 --mem_frac 0.20 --cluster --partition cpu-daily --max_worker 1 --walltime 23:59:00 --keep_calibrated_ms"
J=/scratch/$USER/qs/jobs/${SLURM_JOB_ID}_$TAG; mkdir -p $J
cp -p ~/mwa/qs/bin/burst_series.sh ~/mwa/qs/bin/paircars_submit.py $J/
env NO_NOTIFY=1 SUN=$SUN SRC_MS=$R/sun/${SUN}_ch$PAIR.ms METAFITS=$R/raw/${SUN}.metafits TAG=$TAG LABEL=qs \
    TRANGE=$TRANGE TRES=10 DATEDIR=$DATEDIR PC_OPTIONS="$OPTS" SILENT_MIN=120 \
    CAL=$CAL CALDIR=$R/cal EXTRA="" bash $J/burst_series.sh
grep "P-AIRCARS:" ~/overnight/${TAG}_qs.md | tail -1
# the same tests as the pipeline (pc_qa)
BIN=$HOME/mwa/qs/bin
env QA_CONFIGS=$BIN/configs/qa PYTHONPATH=$BIN python -m solarburst.qa run $TAG --base $P --out $R/qa
python ~/qs/iquv_mean.py "$P/out/$TAG/$DATEDIR/${SUN}_target/imagedir_*_qs/final_hpcs/time_*_pol_IQUV_pbcor_HPC.fits" noreset ~/qs/deepdive_maps
python ~/qs/iquv_mean.py "$P/out/qs2_${SUN}_ch$PAIR/$DATEDIR/${SUN}_target/imagedir_*_qs/final_hpcs/time_*_pol_IQUV_pbcor_HPC.fits" reset ~/qs/deepdive_maps
echo NORESET_DONE
