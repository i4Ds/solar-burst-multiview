#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -J sep30-ch125-025s
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=24G
#SBATCH --time=23:59:00
#SBATCH -o /scratch/andre_csillaghy/sep30_burst/logs/%x_%j.log
# 30 Sep 2022 (1348547272), channel 125 (160 MHz): P-AIRCARS burst mode, one Stokes I map per
# native 0.25 s step over the whole 296 s observation (André, 1 Jan 2027: "Yes, all 1184").
# The MS already on calculon (local Birli, --no-rfi, 0.25 s, 10 kHz averaged to 160 kHz);
# calibrator 3C444 1348574416 from ASVO job 1115925 (--no-rfi).
# Steps: copy MS + metafits into the P-AIRCARS data folder; flag narrow interference lines as the
# bursts pipeline does (sun_rfi_flag.py, which also does P-AIRCARS's flag reset); P-AIRCARS "new"
# (calculon-new, calibrator-flag fix) through burst_series.sh, with --keep_calibrated_ms for the
# taper test afterwards. Status: /scratch/andre_csillaghy/sep30_burst/status.md
set -uo pipefail
R=/scratch/andre_csillaghy/sep30_burst
BIN=$R/bin
ST=$R/status.md
log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" >> "$ST"; }
SUN=1348547272; CAL=1348574416; TAG=1348547272_ch125_025s_burst
SRC=/scratch/andre_csillaghy/mwa/events/1348547272
P=/scratch/andre_csillaghy/paircars
D=$P/data/$TAG
log "job $SLURM_JOB_ID started on $(hostname)"
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
log "P-AIRCARS $PAIRCARS_VERSION ($PAIRCARS_ENV)"
if [[ ! -f $D/.copied ]]; then
  rm -rf "$D"; mkdir -p "$D"
  cp -a "$SRC/1348547272_ch125_0.25s.ms" "$SRC/1348547272.metafits" "$D/" && touch "$D/.copied" \
    || { log "COPY FAILED"; exit 1; }
  log "copied MS to $D"
  PYTHONPATH=$BIN OPENBLAS_NUM_THREADS=2 python -u "$BIN/sun_rfi_flag.py" "$D/1348547272_ch125_0.25s.ms" \
    "$R/rfi_ch125" --apply >> "$R/logs/rfi_ch125.log" 2>&1 || { log "INTERFERENCE FLAGGING FAILED (logs/rfi_ch125.log)"; exit 1; }
  log "interference flagging: $(grep -c INTERFERENCE "$R/logs/rfi_ch125.log") channels ($R/rfi_ch125.json)"
fi
export NO_NOTIFY=1 SUN CAL TAG LABEL=burst025 DATEDIR=20220930 SILENT_MIN=120
export SRC_MS=$D/1348547272_ch125_0.25s.ms METAFITS=$D/1348547272.metafits
export CALDIR=$P/data/1348574416_1115925
export TRANGE='2022/09/30/04:27:34~2022/09/30/04:32:30' TRES=0.25
export PC_OPTIONS="--pol I --no_polcal --cpu_frac 0.05 --mem_frac 0.10 --cluster --partition cpu-daily --max_worker 1 --walltime 23:59:00 --keep_calibrated_ms"
log "burst_series.sh: $TRANGE, $TRES s, $PC_OPTIONS"
bash "$BIN/burst_series.sh" >> "$R/logs/burst_series.log" 2>&1
log "burst_series.sh ended rc=$?; its status: $HOME/overnight/${TAG}_burst025.md"
tail -4 "$HOME/overnight/${TAG}_burst025.md" >> "$ST" 2>/dev/null
log "END"
