#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 2 --mem 8G -t 12:00:00 -J flagchk
# Waits on calculon (no SSH needed) until P-AIRCARS run TAG has passed its flag reset
# ("Spliting selfcal" in its main log), then counts the flags of the Cen A and Sun copies it uses.
#   sbatch --export=ALL,TAG=cenaonly_1133149192_ch93-94,CALMS=/scratch/$USER/qs/cenaonly_test/cal/1133139776_ch93-94.ms flagcheck_wait.sbatch
set -uo pipefail
P=/scratch/$USER/paircars; OUT=$HOME/qs_flagspec
until grep -qs "Starting task: Spliting selfcal" $P/work/$TAG/main_paircars_*.log; do sleep 120; done
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new; source "$HOME/paircars/env.sh" >/dev/null 2>&1
grep -h "Resetting\|Restoring flags" $P/work/$TAG/main_paircars_*.log | cut -c1-200 > $OUT/${TAG}_log_lines.txt
python ~/qs_flagspec.py $CALMS $OUT/${TAG}_cal.json
for ms in $P/data/$TAG/*.ms; do python ~/qs_flagspec.py $ms $OUT/${TAG}_sun.json; done
echo FLAGCHECK_DONE
