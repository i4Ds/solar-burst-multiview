#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 23:59:00
#SBATCH -J jul12-wt-ref
#SBATCH -o /home2/andre_csillaghy/qs/logs/%x_%j.log
# Deep dive 12 July 2014, reference run for the walkthrough (deep-dive template, step 2).
# The quiet-Sun pipeline removed its work files and the 2 s Sun data at clean-up, so:
#  1. extract 1089174016_ch169-170.ms (216.31 / 217.59 MHz, 2 s / 40 kHz, ASVO job 1152009)
#     from the tar on the NAS into the deep-dive folder (kept on scratch);
#  2. take an own copy of the pipeline's Vir A data for that pair;
#  3. run P-AIRCARS exactly as the pipeline did (recipe v2 options, same time range, 10 s,
#     P-AIRCARS "new"), plus --keep_backup --make_msplot so every intermediate file stays.
# Status: ~/qs/deepdive_jul12.md (last line WT_REF_OK or WT_REF_FAILED).
set -uo pipefail
SUN=1089174016; CAL=1089193288; PAIR=169-170
DD=/scratch/$USER/qs/deepdive/$SUN/wt
TAR=/mnt/nas05/data02/MWA_data/data/mwa_data2/${SUN}_1152009_ms.tar
P=/scratch/$USER/paircars
TAG=wt_${SUN}_ch$PAIR
ST=$HOME/qs/deepdive_jul12.md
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
say "data ready: $(du -sh $DD/sun/${SUN}_ch$PAIR.ms | cut -f1) Sun, $(du -sh $DD/cal/${CAL}_ch$PAIR.ms | cut -f1) Vir A"

JD=/scratch/$USER/qs/jobs/${SLURM_JOB_ID}_$TAG; mkdir -p "$JD"
cp ~/mwa/qs/bin/burst_series.sh ~/mwa/qs/bin/paircars_submit.py "$JD/"
export PAIRCARS_ENV=paircars_up_env PAIRCARS_VERSION=new
NO_NOTIFY=1 SUN=$SUN CAL=$CAL CALDIR=$DD/cal \
SRC_MS=$DD/sun/${SUN}_ch$PAIR.ms METAFITS=$DD/sun/$SUN.metafits \
TAG=$TAG LABEL=qs TRANGE="2014/07/12/04:20:09~2014/07/12/04:23:53" TRES=10 DATEDIR=20140712 SILENT_MIN=120 \
PC_OPTIONS="--do_forcereset_weightflag --pol IQUV --cpu_frac 0.05 --mem_frac 0.10 --cluster --partition cpu-daily --max_worker 1 --walltime 23:59:00 --keep_calibrated_ms --keep_backup --make_msplot" \
  bash "$JD/burst_series.sh"
res=$(grep -h "P-AIRCARS: " ~/overnight/${TAG}_qs.md | tail -1)
say "P-AIRCARS ${res#*P-AIRCARS: }"
if [[ $res == *Successful* ]]; then say "work files in $P/work/$TAG, products in $P/out/$TAG; WT_REF_OK"
else say "WT_REF_FAILED (see ~/overnight/${TAG}_qs.md)"; exit 1; fi
