#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 2 --mem=8G -t 2:00:00 -J polskip-qa
#SBATCH -o /scratch/andre_csillaghy/polfix_test/qa_check_%j.log
# S01/S04/S05 with the new selfcal.py (skipped marker / disk warning) on the 24 channels
# of 18 Dec 2024, into a private folder: the gallery's qa/ is untouched.
set -uo pipefail
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
S=$HOME/mwa/polfix/qa_src; rm -rf $S; mkdir -p $S
cp -a $HOME/mwa/qs/bin/solarburst $HOME/mwa/qs/bin/configs $S/
cp $HOME/mwa/polfix/selfcal_new.py $S/solarburst/qa/tests/selfcal.py
export PYTHONPATH=$S QA_CONFIGS=$S/configs/qa
O=/scratch/$USER/polfix_test/qa_check; rm -rf $O
TAGS=$(ls /scratch/$USER/paircars/out | grep -E '^qs2_1418529616_ch[0-9]+$')
cd $S && python -m solarburst.qa run $TAGS --base /scratch/$USER/paircars --only S01,S04,S05 --out $O > $O.txt 2>&1
echo "exit $?" >> $O.txt
