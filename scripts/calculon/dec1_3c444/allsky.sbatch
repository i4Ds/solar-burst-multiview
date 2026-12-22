#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 8 --mem=48G -t 02:00:00 -J allsky-3c444
#SBATCH -o /scratch/andre_csillaghy/paircars/logs/%x_%j.log
# Wide dirty images (half the sky) of the 3C444 data calibrated with the Cen A bandpass.
set -euo pipefail
O=/scratch/$USER/dec1_3c444_allsky; mkdir -p $O
A=/scratch/$USER/test_allch_dec1_3c444/1132988648_2s; C=/scratch/$USER/dec1_3c444_cena_bcal
source ~/paircars/env.sh >/dev/null 2>&1
for pr in ${PAIRS:-84-85 139-140 169-170 187-188}; do
  python ~/mwa/dec1_3c444/calcopy.py $A/1132988648_ch$pr.ms $O/3c444_cenacal_ch$pr.ms $C
  singularity exec -B /scratch ~/mwa/images/mwa-demo_cuda12.5.1.sif env OPENBLAS_NUM_THREADS=1 \
    wsclean -name $O/3c444_ch$pr -size 2048 2048 -scale 0.09 -maxuv-l 400 -weight natural \
      -niter 0 -pol I -gridder wgridder -j 8 -no-update-model-required $O/3c444_cenacal_ch$pr.ms
done
touch $O/ALLSKY_OK
