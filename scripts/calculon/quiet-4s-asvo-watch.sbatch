#!/bin/bash
# Wait until one 4 s Sun conversion is Ready, then download to the NAS.
# The login-node P-AIRCARS chain waits for the tar.
#
#   sbatch -M calc-cpu --export=ALL,SUNJOB=<id>,SUNOBS=<obsid> \
#     ~/mwa/quiet-4s-asvo-watch.sbatch
#
#SBATCH --job-name=q4s-asvo-watch
#SBATCH --partition=cpu-daily
#SBATCH --time=23:59:00
#SBATCH -n1 -c1 --mem=2G
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%j.log
#SBATCH --mail-type=END,FAIL
#SBATCH --mail-user=andre.csillaghy@fhnw.ch

set -euo pipefail
source "$HOME/mwa/mwa-env.sh"
export MWA_ASVO_API_KEY=$(<"$HOME/.config/mwa_asvo/api_key")
gs() { singularity exec -B /mnt/nas05/data02 "$MWA_DEMO_SIF" giant-squid "$@"; }

SUN_OBS="${SUNOBS:?set SUNOBS}"
SUN_JOB="${SUNJOB:?set SUNJOB}"
DL="$HOME/mwa/asvo-download-retry.sbatch"

job_state() {
  gs list "$1" 2>/dev/null | awk -F'|' -v id="$1" '$2 ~ id {gsub(/ /,"",$5); print $5}'
}

job_bytes() {
  gs list "$1" 2>/dev/null | python3 -c "
import sys
job=sys.argv[1]
for line in sys.stdin:
    if job not in line or 'Ready' not in line:
        continue
    parts=[p.strip() for p in line.split('|')]
    if len(parts)<6:
        continue
    tok=parts[5].split()
    if len(tok)<2:
        continue
    val=float(tok[0]); unit=tok[1].lower()
    mul={'gib':1024**3,'mib':1024**2,'tib':1024**4}.get(unit,1)
    print(int(val*mul*0.98))
    break
" "$1"
}

echo "$(date -Is) watching $SUN_JOB (Sun 4 s $SUN_OBS)"
for i in $(seq 1 90); do
  sun_st=$(job_state "$SUN_JOB" || true)
  echo "$(date -Is) attempt $i  Sun=$sun_st"
  if [[ "${sun_st:-}" == Ready ]]; then
    sun_b=$(job_bytes "$SUN_JOB")
    echo "bytes Sun=$sun_b"
    [[ -n $sun_b ]] || { echo "could not parse size"; exit 1; }
    sbatch -M calc-cpu --time=23:59:00 \
      --export=ALL,JOBID=$SUN_JOB,OBSID=$SUN_OBS,KIND=ms,BYTES=$sun_b \
      "$DL"
    echo WATCH_SUBMITTED_DOWNLOAD
    exit 0
  fi
  if echo "${sun_st:-}" | grep -qiE 'Error|Cancelled|Expired'; then
    echo "ASVO failed: Sun=$sun_st"
    exit 1
  fi
  sleep 900
done
echo "$(date -Is) still not Ready after 90 polls"
exit 1
