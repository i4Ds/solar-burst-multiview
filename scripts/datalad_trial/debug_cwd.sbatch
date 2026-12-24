#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 4 --mem=24G --time=00:30:00
#SBATCH -J datalad-cwd
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/debug_cwd-%j.out
# Does WSClean crash because of the start folder? Same MS, two start folders.
T=/scratch/andre_csillaghy/datalad_trial; D=$T/quiet2015
SIF=$(readlink -f $D/containers/mwa-demo_cuda12.5.1.sif)
B=$(ls -d $D/1133236216/images/20151204/1133236216_target/calibrated_ms/target_1133236216_ch_76_*.ms)
find $B -name table.lock -delete
V() { singularity exec --env OPENBLAS_NUM_THREADS=1 -B /scratch $SIF wsclean -version > /dev/null 2>&1; echo "version from $PWD exit=$?"; }
W() { singularity exec --env OPENBLAS_NUM_THREADS=1 -B /scratch $SIF wsclean -name $1 -size 512 512 -scale 1amin \
      -weight briggs 0 -niter 2000 -mgain 0.85 -auto-threshold 3 -no-update-model-required -j 4 $B > $1.log 2>&1; echo "image from $PWD exit=$?"; }
cd $T/dbg; V; W $T/dbg/cwd_outside
find $B -name table.lock -delete
cd $D; V; W $T/dbg/cwd_dataset
cd $D/1133236216; V
date -Is > $T/status/cwd.done
