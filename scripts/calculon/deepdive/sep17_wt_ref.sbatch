#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 23:59:00
#SBATCH -J sep17-wt-ref
#SBATCH -o /home2/andre_csillaghy/qs/logs/%x_%j.log
# Deep dive 17 September 2014, reference run for the walkthrough (deep-dive template, step 2).
# The quiet-Sun pipeline removed its work files and the 2 s Sun data at clean-up, so:
#  1. extract 1094959208_ch139-140.ms (177.9 / 179.2 MHz, 0.5 s / 40 kHz, ASVO job 1152282, AOFlagger off)
#     from the tar on the NAS into the deep-dive folder (kept on scratch);
#  2. take an own copy of the pipeline's Hyd A data for that pair;
#  3. run P-AIRCARS exactly as the pipeline did (recipe v2 options, --mem_frac 0.20 as the pipeline's out-of-memory retry for this pair, same time range, 10 s,
#     P-AIRCARS "new"), plus --keep_backup --make_msplot so every intermediate file stays.
# Status: ~/qs/deepdive_sep17.md (last line WT_REF_OK or WT_REF_FAILED).
set -uo pipefail
SUN=1094959208; CAL=1094949488; PAIR=139-140
DD=/scratch/$USER/qs/deepdive/$SUN/wt
TAR=/mnt/nas05/data02/MWA_data/data/mwa_data2/${SUN}_1152282_ms.tar
P=/scratch/$USER/paircars
TAG=wt_${SUN}_ch$PAIR
ST=$HOME/qs/deepdive_sep17.md
say() { echo "- $(date '+%F %H:%M') $*" | tee -a "$ST"; }

mkdir -p "$DD/sun" "$DD/cal"
if [[ ! -d $DD/sun/${SUN}_ch$PAIR.ms ]]; then
  say "extracting ${SUN}_ch$PAIR.ms from $(basename $TAR)"
  cd "$DD/sun" && tar -xf "$TAR" "./$SUN.metafits" "./${SUN}_ch$PAIR.ms" || { say "WT_REF_FAILED extraction"; exit 1; }
fi
if [[ ! -d $DD/cal/${CAL}_ch$PAIR.ms ]]; then
  cp -a "$P/data/qs_${CAL}_ch$PAIR/${CAL}_ch$PAIR.ms" "$P/data/qs_${CAL}_ch$PAIR/$CAL.metafits" "$DD/cal/" \
    || { say "WT_REF_FAILED calibrator copy"; exit 1; }
fi
say "data ready: $(du -sh $DD/sun/${SUN}_ch$PAIR.ms | cut -f1) Sun, $(du -sh $DD/cal/${CAL}_ch$PAIR.ms | cut -f1) Hyd A"

JD=/scratch/$USER/qs/jobs/${SLURM_JOB_ID}_$TAG; mkdir -p "$JD"
cp ~/mwa/qs/bin/burst_series.sh ~/mwa/qs/bin/paircars_submit.py "$JD/"
export PAIRCARS_ENV=paircars_up_env PAIRCARS_VERSION=new
NO_NOTIFY=1 SUN=$SUN CAL=$CAL CALDIR=$DD/cal \
SRC_MS=$DD/sun/${SUN}_ch$PAIR.ms METAFITS=$DD/sun/$SUN.metafits \
TAG=$TAG LABEL=qs TRANGE="2014/09/17/03:20:00~2014/09/17/03:24:39" TRES=10 DATEDIR=20140917 SILENT_MIN=120 \
PC_OPTIONS="--do_forcereset_weightflag --pol IQUV --cpu_frac 0.05 --mem_frac 0.20 --cluster --partition cpu-daily --max_worker 1 --walltime 23:59:00 --keep_calibrated_ms --keep_backup --make_msplot" \
  bash "$JD/burst_series.sh"
res=$(grep -h "P-AIRCARS: " ~/overnight/${TAG}_qs.md | tail -1)
say "P-AIRCARS ${res#*P-AIRCARS: }"
if [[ ( $res == *": Successful"* || $res == *"successfully executed"* ) && $res != *Unsuccessful* ]]; then say "work files in $P/work/$TAG, products in $P/out/$TAG; WT_REF_OK"
else say "WT_REF_FAILED (see ~/overnight/${TAG}_qs.md)"; exit 1; fi
