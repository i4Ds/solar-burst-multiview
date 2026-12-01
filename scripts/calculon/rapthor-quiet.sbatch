#!/bin/bash
# Run rapthor (rapthor-mwa image) on one quiet-Sun MS, on a CPU node.
#
#   sbatch -M calc-cpu --export=ALL,RUN=1133149192_ch84_A,SRC_MS=/path/to/x.ms,CONF=$HOME/mwa-repo-scripts/rapthor \
#     ~/mwa-repo-scripts/rapthor-quiet.sbatch
#
# RUN     name of the run; the parset is $CONF/quiet_$RUN.parset and its dir_working
#         must be /scratch/$USER/rapthor/$RUN
# SRC_MS  calibrated MS (DATA column); copied into $D/input/ so the original is untouched
# CONF    directory holding the parset and the strategy file (configs/rapthor in the repo)
# SKY_SCALE, SKY_SIZE  pixel size and width of the WSClean starting model
#         (default 40asec, 1440 = 16 deg; use 30asec, 1920 at 160 MHz)
# Status: ~/overnight/rapthor_$RUN.md (Slurm mail does not arrive on calculon).
#SBATCH --job-name=rapthor
#SBATCH --partition=cpu-daily
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --mem=120G
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x-%j.out

set -euo pipefail
source "$HOME/mwa/mwa-env.sh"
: "${RUN:?}" "${SRC_MS:?}" "${CONF:?}"

D=/scratch/$USER/rapthor/$RUN
ST=$HOME/overnight/rapthor_$RUN.md
mkdir -p "$D/input" "$D/tmp" "$HOME/overnight"
note() { echo "- $(date '+%Y-%m-%d %H:%M') $*" >> "$ST"; }
echo "# rapthor $RUN, job $SLURM_JOB_ID on $(hostname)" > "$ST"
trap 'note "exited with code $? (log ~/mwa/logs/rapthor-$SLURM_JOB_ID.out, rapthor log $D/logs)"' EXIT

ms=$(basename "$SRC_MS")
[[ -d $D/input/$ms ]] || cp -a "$SRC_MS" "$D/input/"
cp "$CONF/quiet_$RUN.parset" "$D/run.parset"
cp "$CONF"/strategy_*.py "$D/"
note "input $SRC_MS copied"

export TMPDIR=$D/tmp
R() { singularity exec --env OPENBLAS_NUM_THREADS=1,TMPDIR="$TMPDIR" \
  --bind /scratch,/mnt/nas05 "$RAPTHOR_SIF" "$@"; }

# Starting sky model at MWA resolution (rapthor's own initial image is LOFAR-sized):
# 16 deg field, 40 arcsec cells, robust 0, multiscale, MWA primary beam.
# Writes init-sources.txt (apparent) and init-sources-pb.txt (true sky).
if [[ ! -f $D/skymodel/init-sources-pb.txt ]]; then
  mkdir -p "$D/skymodel"
  note "WSClean starting sky model"
  R wsclean -name "$D/skymodel/init" -size "${SKY_SIZE:-1440}" "${SKY_SIZE:-1440}" \
    -scale "${SKY_SCALE:-40asec}" \
    -weight briggs 0 -multiscale -mgain 0.8 -niter 50000 \
    -auto-threshold 3 -auto-mask 5 -pol I \
    -apply-primary-beam -mwa-path /opt -save-source-list \
    -j "$SLURM_CPUS_PER_TASK" -abs-mem 100 -temp-dir "$TMPDIR" \
    "$D/input/$ms"
fi
# Keep every component on the Sun (MS phase centre); elsewhere drop negative
# components and those where the beam is below 0.2.
read -r SUN_RA SUN_DEC < <(R python3 -I -c "from casacore.tables import table; import math; \
d = table('$D/input/$ms/FIELD', ack=False).getcol('PHASE_DIR')[0][0]; \
print(math.degrees(d[0]) % 360, math.degrees(d[1]))")
R python3 -I "$CONF/../rapthor_filter_skymodel.py" "$D/skymodel/init" \
  --keep-ra "$SUN_RA" --keep-dec "$SUN_DEC" --min-beam 0.2 | tee -a "$ST"
note "starting rapthor"
R rapthor "$D/run.parset"

note "rapthor finished; images:"
find "$D/images" -name "*.fits*" 2>/dev/null | sort >> "$ST" || true
