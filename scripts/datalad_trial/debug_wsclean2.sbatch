#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 4 --mem=24G --time=00:45:00
#SBATCH -J datalad-dbg2
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/debug_wsclean2-%j.out
# (a) WSClean on the original MS in the P-AIRCARS out folder (read only, output to dbg/)
# (b) same MS inside the dataset after `datalad unlock` (symlinks -> real files)
export PATH=$HOME/paircars/miniforge3/envs/datalad-trial/bin:$PATH
T=/scratch/andre_csillaghy/datalad_trial; D=$T/quiet2015; mkdir -p $T/dbg
SIF=$D/containers/mwa-demo_cuda12.5.1.sif
W() { singularity exec --env OPENBLAS_NUM_THREADS=1 -B /scratch $SIF wsclean -name $1 -size 512 512 -scale 1amin \
      -weight briggs 0 -niter 2000 -mgain 0.85 -auto-threshold 3 -no-update-model-required -j 4 $2 > $1.log 2>&1; echo "$1 exit=$?"; tail -3 $1.log; }
ORIG=$(ls -d /scratch/andre_csillaghy/paircars/out/1133236216_ch76-77_cenaflag/20151204/1133236216_target/calibrated_ms/target_1133236216_ch_76_*.ms)
W $T/dbg/orig $ORIG
cd $D/1133236216
find images -name table.lock -delete
MS=$(ls -d images/20151204/1133236216_target/calibrated_ms/target_1133236216_ch_76_*.ms)
datalad unlock $MS > /dev/null
W $T/dbg/unlocked $D/1133236216/$MS
date -Is > $T/status/debug2.done
