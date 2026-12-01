#!/bin/bash
# Extract the four Figure 4 pairs from the 4 s ASVO tar of 3 December noon.
# Calibrator 3C444 (1133161488) is already extracted from job 1113527.
#   SUNJOB=<asvo> bash extract-dec3noon-4s.sh
set -euo pipefail
DL=/mnt/nas05/data02/MWA_data/data/mwa_data2
W=/scratch/$USER/mwa/quiet2015
SUN=1133149792
SUNJOB="${SUNJOB:?set SUNJOB to the 4 s ASVO job id}"
PAIRS=(84-85 125-126 169-170 187-188)

tar="$DL/${SUN}_${SUNJOB}_ms.tar"
[[ -f $tar ]] || { echo "missing $tar"; exit 1; }
dest="$W/$SUN"
mkdir -p "$dest"
cd "$dest"
if [[ ! -f $dest/${SUN}.metafits ]]; then
  tar -xf "$tar" "./${SUN}.metafits" 2>/dev/null || tar -xf "$tar" "${SUN}.metafits"
fi
for pair in "${PAIRS[@]}"; do
  ms=${SUN}_ch${pair}.ms
  if [[ -d $dest/$ms ]]; then
    echo "skip $ms"
    continue
  fi
  echo "extract $ms"
  tar -xf "$tar" "./$ms" 2>/dev/null || tar -xf "$tar" "$ms"
done
echo EXTRACT_OK
ls -d "$dest"/*.ms "$W/1133161488"/*.ms
