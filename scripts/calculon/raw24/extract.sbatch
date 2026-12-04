#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 08:00:00
#SBATCH -J raw24-extract
#SBATCH -o /home2/andre_csillaghy/mwa/logs/%x_%j.log
# 3 December 2015, rapthor at all 24 coarse channels: every coarse-channel pair of the
# Sun scan 1133149192 and of its calibrator 3C444 1133161488, from the ASVO tars of
# 2 December 2026 on the NAS (jobs 1131517 and 1131518, no AOFlagger), into
# /scratch/$USER/rapthor/raw24/data/<obsid>_ch<pair>/. Status ~/overnight/raw24.md.
set -euo pipefail
A=/mnt/nas05/data02/MWA_data/data/mwa_data2
P=/scratch/$USER/rapthor/raw24/data
ST=$HOME/overnight/raw24.md
note() { echo "- $(date '+%Y-%m-%d %H:%M') $*" >> "$ST"; }
trap 'rc=$?; note "extract job $SLURM_JOB_ID exited with code $rc"' EXIT
PAIRS=(62-63 69-70 76-77 84-85 93-94 103-104 113-114 125-126 139-140 153-154 169-170 187-188)
mkdir -p "$P"
for spec in 1133161488:1131518 1133149192:1131517; do
  obs=${spec%%:*}; job=${spec##*:}; tar=$A/${obs}_${job}_ms.tar
  tmp=$P/.extract_$obs; mkdir -p "$tmp"; cd "$tmp"
  want=("./$obs.metafits"); for p in "${PAIRS[@]}"; do [[ -d $P/${obs}_ch$p/${obs}_ch$p.ms ]] || want+=("./${obs}_ch$p.ms"); done
  note "extracting ${#want[@]} members of $tar"
  [[ ${#want[@]} -gt 1 ]] && tar -xf "$tar" "${want[@]}"
  for p in "${PAIRS[@]}"; do
    d=$P/${obs}_ch$p; mkdir -p "$d"
    [[ -d $tmp/${obs}_ch$p.ms ]] && mv "$tmp/${obs}_ch$p.ms" "$d/"
    cp -n "$tmp/$obs.metafits" "$d/"
  done
  cd "$P"; rm -rf "$tmp"
  note "$obs: $(ls -d "$P"/${obs}_ch*/*.ms | wc -l) MS"
done
echo EXTRACT24_OK
