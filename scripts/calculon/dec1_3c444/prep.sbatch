#!/bin/bash
# 1 December 2015 3C444 test: unpack one observation's pair MSs from its NAS tar
# and average them to 2 s (avg2s.py; an MS already at >= 2 s is copied).
#   sbatch -M calc-cpu --export=ALL,OBS=1132976944,TAR=/mnt/.../1132976944_1131375_ms.tar ~/mwa/dec1_3c444/prep.sbatch
# Products: $W/<OBS>_raw (tar contents), $W/<OBS>_2s (2 s MSs + metafits),
# $W/<OBS>_2s/avg_reports/*.json, and PREP_OK in $W/<OBS>_2s when all went well.
#SBATCH --job-name=dec1-3c444-prep
#SBATCH --partition=cpu-daily
#SBATCH --time=12:00:00
#SBATCH -n1 -c4 --mem=32G
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%j.log
set -uo pipefail
W=${W:-/scratch/$USER/test_allch_dec1_3c444}
: "${OBS:?set OBS}" "${TAR:?set TAR}"
R=$W/${OBS}_raw; A=$W/${OBS}_2s
ST=$HOME/mwa/dec1_3c444/status.md
log() { echo "- $(date '+%Y-%m-%d %H:%M') prep $OBS: $*" | tee -a "$ST"; }
mkdir -p "$R" "$A/avg_reports"
log "job $SLURM_JOB_ID on $(hostname), tar $TAR"
if ! ls -d "$R"/*.ms >/dev/null 2>&1; then
  tar -xf "$TAR" -C "$R" || { log "tar -xf failed (exit $?)"; exit 1; }
fi
nms=$(ls -d "$R"/*.ms | wc -l)
log "$nms MSs unpacked in $R: $(cd "$R" && ls -d *.ms | tr '\n' ' ')"
cp -a "$R"/*.metafits "$A"/ || { log "no metafits in the tar"; exit 1; }
source ~/paircars/env.sh >/dev/null 2>&1
cd "$A"   # CASA writes its log in the working directory
fail=0
for ms in "$R"/*.ms; do
  b=$(basename "$ms")
  [[ -f $A/avg_reports/${b%.ms}.json ]] && continue
  rm -rf "$A/$b"
  out=$(python "$HOME/mwa/dec1_3c444/avg2s.py" "$ms" "$A/$b" "$A/avg_reports/${b%.ms}.json" 2>&1 | tail -1)
  [[ -f $A/avg_reports/${b%.ms}.json ]] || { fail=1; log "FAILED $b: $out"; continue; }
  log "$out"
done
[[ $fail == 0 ]] && touch "$A/PREP_OK" && log "all $nms MSs ready in $A"
exit $fail
