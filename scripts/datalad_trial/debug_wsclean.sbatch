#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 4 --mem=24G --time=00:30:00
#SBATCH -J datalad-dbg
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/debug_wsclean-%j.out
# Run the trial WSClean command outside DataLad to see its error. Writes to a temp folder only.
cd /scratch/andre_csillaghy/datalad_trial/quiet2015
MS=$(ls -d 1133236216/images/20151204/1133236216_target/calibrated_ms/target_1133236216_ch_76_*.ms)
ls -l $MS/table.dat $MS/table.f1 2>&1
mkdir -p /scratch/andre_csillaghy/datalad_trial/dbg
singularity exec --env OPENBLAS_NUM_THREADS=1 -B /scratch containers/mwa-demo_cuda12.5.1.sif \
  wsclean -name /scratch/andre_csillaghy/datalad_trial/dbg/ch76 -size 512 512 -scale 1amin -weight briggs 0 \
  -niter 2000 -mgain 0.85 -auto-threshold 3 -no-update-model-required -j 4 $MS 2>&1 | tail -30
echo "exit=${PIPESTATUS[0]}"
date -Is > /scratch/andre_csillaghy/datalad_trial/status/debug.done
