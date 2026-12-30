#!/bin/bash
# Extract the Sun (1443844816) and calibrator (1443868424) channel MSs of 7 Oct 2025 from the NAS.
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -J p3fix-x
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=4G
#SBATCH -t 04:00:00
#SBATCH -o /scratch/andre_csillaghy/qs-cmp/p3fix/logs/%x_%j.log
set -euo pipefail
R=/scratch/$USER/qs-cmp/p3fix/root
NAS=/mnt/nas05/data02/MWA_data/data/mwa_data2
for spec in "1443844816 1443844816_1157309_ms.tar" "1443868424 1443868424_1157310_ms.tar"; do
  set -- $spec
  mkdir -p $R/$1/raw $R/$1/state
  cd $R/$1/raw
  tar -xf $NAS/$2 ./$1.metafits ./$1_ch69.ms ./$1_ch120.ms ./$1_ch177.ms ./$1_ch210.ms
done
cp /scratch/$USER/qs/1443844816/derive.json $R/1443844816/
echo "$(date +%F_%T) extracted" >> /scratch/$USER/qs-cmp/p3fix/status.txt
