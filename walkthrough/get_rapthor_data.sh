#!/bin/bash
# Copy the data of the rapthor walkthrough from calculon to data/rapthor_walkthrough/ (about 250 MB).
# The raw and calibrated measurement sets are cut to 6 time steps on calculon first
# (scripts/calculon/rapthor_walkthrough_extract.sh); the run's sky models, gains, images and logs
# are copied whole, without rapthor's working copies of the data.
set -euo pipefail
cd "$(dirname "$0")/.."
B=data/rapthor_walkthrough; S=/scratch/andre_csillaghy
mkdir -p $B/raw $B/prep $B/run $B/extra/noatt $B/extra/rawB
ssh calculon "test -d $S/rapthor/walkthrough_extract/sun_raw_6steps.ms" || \
  ssh calculon "srun -M calc-cpu -p cpu-daily -n 1 -c 4 --mem 32G bash -lc 'source ~/mwa/mwa-env.sh; \
    singularity exec --bind /scratch --env OPENBLAS_NUM_THREADS=1 \$RAPTHOR_SIF bash ~/mwa-repo-scripts/rapthor_walkthrough_extract.sh'"
rsync -a --partial calculon:$S/rapthor/walkthrough_extract/ $B/raw/
rsync -a calculon:$S/rapthor/raw_1133149192_ch84/3c444_ggsm.skymodel calculon:$S/rapthor/raw_1133149192_ch84/dp3_3c444_ch84-85.h5 $B/prep/
rsync -a --partial --exclude tmp --exclude input --exclude pipelines --exclude overlay \
  --exclude 'init-*-pb.fits' --exclude init-psf.fits --exclude init-dirty.fits \
  calculon:$S/rapthor/1133149192_ch84_raw_A5/ $B/run/
rsync -a calculon:$S/rapthor/old/1133149192_ch84_raw_A5_noatt/images/ $B/extra/noatt/
rsync -a calculon:$S/rapthor/1133149192_ch84_raw_B/plots/field_overview_1.png \
  calculon:$S/rapthor/1133149192_ch84_raw_B/skymodels/calibrate_1/calibration_skymodel.txt $B/extra/rawB/
du -sh $B/*
echo RAPTHOR_DATA_OK
