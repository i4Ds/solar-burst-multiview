#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 4 --mem=24G --time=00:30:00
#SBATCH -J datalad-lock
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/debug_lock-%j.out
# Plain copies of the original MS (no DataLad): with and without its table.lock files.
T=/scratch/andre_csillaghy/datalad_trial; D=$T/quiet2015
SIF=$(readlink -f $D/containers/mwa-demo_cuda12.5.1.sif)
A=$(ls -d /scratch/andre_csillaghy/paircars/out/1133236216_ch76-77_cenaflag/20151204/1133236216_target/calibrated_ms/target_1133236216_ch_76_*.ms)
rm -rf $T/dbg/withlock.ms $T/dbg/nolock.ms
cp -a $A $T/dbg/withlock.ms; cp -a $A $T/dbg/nolock.ms; find $T/dbg/nolock.ms -name table.lock -delete
W() { singularity exec --env OPENBLAS_NUM_THREADS=1 -B /scratch $SIF wsclean -name $T/dbg/$1 -size 512 512 -scale 1amin \
      -weight briggs 0 -niter 2000 -mgain 0.85 -auto-threshold 3 -no-update-model-required -j 4 $2 > $T/dbg/$1.log 2>&1; echo "$1 exit=$?"; }
W img_withlock $T/dbg/withlock.ms
W img_nolock $T/dbg/nolock.ms
date -Is > $T/status/lock.done
