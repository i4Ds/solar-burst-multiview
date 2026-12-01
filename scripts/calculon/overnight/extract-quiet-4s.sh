#!/bin/bash
# Extract the four Figure 4 coarse-channel pairs from one ASVO tar.
#   OBS=1133149792 JOB=... bash extract-quiet-4s.sh
set -euo pipefail
DL=/mnt/nas05/data02/MWA_data/data/mwa_data2
W="${W:-/scratch/$USER/mwa/quiet2015}"
OBS="${OBS:?set OBS}"
JOB="${JOB:?set JOB}"
PAIRS=(84-85 125-126 169-170 187-188)
tar="$DL/${OBS}_${JOB}_ms.tar"
[[ -f $tar ]] || { echo "missing $tar"; exit 1; }
dest="$W/$OBS"
mkdir -p "$dest"
cd "$dest"
if [[ ! -f $dest/${OBS}.metafits ]]; then
  tar -xf "$tar" "./${OBS}.metafits" 2>/dev/null || tar -xf "$tar" "${OBS}.metafits"
fi
for pair in "${PAIRS[@]}"; do
  ms=${OBS}_ch${pair}.ms
  if [[ -d $dest/$ms ]]; then
    echo "skip $ms"
    continue
  fi
  echo "extract $ms"
  tar -xf "$tar" "./$ms" 2>/dev/null || tar -xf "$tar" "$ms"
done
echo EXTRACT_OK
ls -d "$dest"/*.ms
