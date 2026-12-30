#!/bin/bash
# Phase III test (30 Dec 2026): is the P-AIRCARS result on Phase III data a calibration fault?
# One 10 s slice (the first P-AIRCARS frame) of two days, four channels each:
#   7 Oct 2025 (1443844816, flux in one spot) and 21 Nov 2024 (1416196816, normal disk).
# Per task: extract the channel MS from the NAS tar, then p3test.py prep / vis / byname / tables,
# then WSClean images of raw, calibrator-only, calibrator renumbered by antenna name,
# the same with short baselines only, and with the P-AIRCARS self-cal tables.
# Results stay in /scratch/$USER/qs-cmp/p3test/<obsid>_ch<ch>/; status in ../status.txt.
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -J p3test
#SBATCH -n 1
#SBATCH -c 8
#SBATCH --mem=48G
#SBATCH -t 08:00:00
#SBATCH --array=0-7
#SBATCH -o /scratch/andre_csillaghy/qs-cmp/p3test/logs/%x_%A_%a.log
set -euo pipefail

ROOT=/scratch/$USER/qs-cmp/p3test
BIN=$ROOT/bin
NAS=/mnt/nas05/data02/MWA_data/data/mwa_data2
days=(1443844816 1443844816 1443844816 1443844816 1416196816 1416196816 1416196816 1416196816)
tars=(1443844816_1157309_ms.tar 1443844816_1157309_ms.tar 1443844816_1157309_ms.tar 1443844816_1157309_ms.tar
      1416196816_1157647_ms.tar 1416196816_1157647_ms.tar 1416196816_1157647_ms.tar 1416196816_1157647_ms.tar)
chans=(69 120 177 210 69 120 177 210)
i=$SLURM_ARRAY_TASK_ID
obs=${days[$i]}; ch=${chans[$i]}; tarf=$NAS/${tars[$i]}
W=$ROOT/${obs}_ch${ch}
mkdir -p "$W"
cd "$W"
st() { echo "$(date +%F_%T) ${obs}_ch${ch} $*" >> "$ROOT/status.txt"; }
trap 'st "FAILED at line $LINENO"' ERR EXIT
st "start on $(hostname)"

if [[ ! -d ${obs}_ch${ch}.ms ]]; then
  tar -xf "$tarf" "./${obs}_ch${ch}.ms" "./${obs}.metafits"
fi
st "extracted"

source ~/paircars/env.sh >/dev/null 2>&1
for step in prep vis byname tables; do
  [[ -s step_$step.ok ]] && continue
  python "$BIN/p3test.py" $step "$obs" "$ch" "$W" > "log_$step.txt" 2>&1
  st "$step ok"; touch step_$step.ok
done

source "$HOME/mwa/mwa-env.sh"
sunpos=$(python -c "import json;print(json.load(open('info.json'))['sun'])")
export OPENBLAS_NUM_THREADS=1
run() { singularity exec -B /scratch --env OPENBLAS_NUM_THREADS=1 "$MWA_DEMO_SIF" "$@"; }
common=(-pol I -weight briggs 0 -shift $sunpos -j 8 -no-update-model-required)
clean=(-niter 20000 -mgain 0.85 -auto-threshold 3 -auto-mask 5 -multiscale)
mkdir -p img
run wsclean -name img/raw_dirty -size 512 512 -scale 20asec "${common[@]}" -niter 0 raw.ms > log_wsc_raw.txt 2>&1
st "image raw ok"
run wsclean -name img/cal -size 512 512 -scale 20asec "${common[@]}" "${clean[@]}" -data-column CORRECTED_DATA cal.ms > log_wsc_cal.txt 2>&1
st "image cal ok"
run wsclean -name img/byname -size 512 512 -scale 20asec "${common[@]}" "${clean[@]}" -data-column CORRECTED_DATA cal_byname.ms > log_wsc_byname.txt 2>&1
st "image byname ok"
run wsclean -name img/byname_short -size 256 256 -scale 40asec "${common[@]}" "${clean[@]}" -maxuv-l 300 -data-column CORRECTED_DATA cal_byname.ms > log_wsc_short.txt 2>&1
st "image byname_short ok"
col=CORRECTED_DATA; python -c "import json,sys;sys.exit(0 if json.load(open('info.json'))['selfcal'] else 1)" || col=DATA
run wsclean -name img/self -size 512 512 -scale 20asec "${common[@]}" "${clean[@]}" -data-column $col self.ms > log_wsc_self.txt 2>&1
st "image self ok"

# Keep only small products; the MS copies go.
rm -rf "${obs}_ch${ch}.ms" raw.ms cal.ms cal_byname.ms self.ms
trap - EXIT
st "DONE"
