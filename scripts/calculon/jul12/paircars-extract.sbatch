#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 06:00:00
#SBATCH -J jul12-paircars-extract
#SBATCH -o /home2/andre_csillaghy/mwa/logs/%x_%j.log
# 12 July 2014: Vir A (1089193288) calibrator MS for all 12 coarse-channel pairs into the
# P-AIRCARS data dirs, one per pair (MS + metafits). The four pairs already extracted for the
# CASA calibration are copied from quiet_noon; the other eight come from the ASVO tar on the NAS.
set -euo pipefail
CAL=1089193288
TAR=/mnt/nas05/data02/MWA_data/data/mwa_data2/${CAL}_1133176_ms.tar
Q=/scratch/$USER/mwa/quiet_noon/$CAL
P=/scratch/$USER/paircars/data
PAIRS=(62-63 69-70 76-77 84-85 93-94 103-104 113-114 125-126 139-140 153-154 169-170 187-188)
tmp=$P/.extract_$CAL; mkdir -p "$tmp"; cd "$tmp"
want=("./$CAL.metafits")
for p in "${PAIRS[@]}"; do
  [[ -d $P/${CAL}_ch$p/${CAL}_ch$p.ms || -d $Q/${CAL}_ch$p.ms ]] || want+=("./${CAL}_ch$p.ms")
done
tar -xf "$TAR" "${want[@]}"
for p in "${PAIRS[@]}"; do
  d=$P/${CAL}_ch$p; mkdir -p "$d"
  if [[ ! -d $d/${CAL}_ch$p.ms ]]; then
    if [[ -d $tmp/${CAL}_ch$p.ms ]]; then mv "$tmp/${CAL}_ch$p.ms" "$d/"
    else cp -a "$Q/${CAL}_ch$p.ms" "$d/"; fi
  fi
  cp -n "$tmp/$CAL.metafits" "$d/"
  echo "$CAL ch$p: $(ls "$d")"
done
rm -rf "$tmp"
echo JUL12_EXTRACT_OK
