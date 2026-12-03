#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 06:00:00
#SBATCH -J dec4-extract24
#SBATCH -o /home2/andre_csillaghy/mwa/logs/%x_%j.log
# 4 December 2015: the eight coarse-channel pairs not yet on scratch, Sun 1133236216 and
# Cen A 1133236576, from the ASVO tars on the NAS (160 kHz, 0.5 s) into the P-AIRCARS data dirs.
set -euo pipefail
A=/mnt/nas05/data02/MWA_data/data/mwa_data2
P=/scratch/$USER/paircars/data
PAIRS=(62-63 69-70 76-77 93-94 103-104 113-114 139-140 153-154)
for spec in 1133236216:1124591 1133236576:1124592; do
  obs=${spec%%:*}; job=${spec##*:}; tar=$A/${obs}_${job}_ms.tar
  tmp=$P/.extract_$obs; mkdir -p "$tmp"; cd "$tmp"
  want=("./$obs.metafits"); for p in "${PAIRS[@]}"; do [[ -d $P/${obs}_ch$p/${obs}_ch$p.ms ]] || want+=("./${obs}_ch$p.ms"); done
  [[ ${#want[@]} -gt 1 ]] && tar -xf "$tar" "${want[@]}"
  for p in "${PAIRS[@]}"; do
    d=$P/${obs}_ch$p; mkdir -p "$d"
    [[ -d $tmp/${obs}_ch$p.ms ]] && mv "$tmp/${obs}_ch$p.ms" "$d/"
    cp -n "$tmp/$obs.metafits" "$d/"
    echo "$obs ch$p: $(ls "$d")"
  done
  rm -rf "$tmp"
done
echo EXTRACT24_OK
