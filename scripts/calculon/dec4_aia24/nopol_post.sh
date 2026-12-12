#!/bin/bash
# Crop the no-polcal 24-channel AIA-time images into npz (one per frequency).
source ~/paircars/env.sh
O=/scratch/andre_csillaghy/paircars/out
N=/scratch/andre_csillaghy/paircars/iquv_npz/aia24_nopol; mkdir -p $N
for d in $O/1133236216_ch*_aia10s_nopol; do
  f=$(ls -d $d/20151204/1133236216_target/imagedir_*_stokesI/final_hpcs 2>/dev/null | head -1)
  [[ -n $f ]] && python ~/mwa/paircars_iquv/iquv_crop.py $f $N dec4
done
echo POST_OK
