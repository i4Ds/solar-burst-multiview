#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 1 --mem=2G --time=01:00:00
#SBATCH -J rocrate-build
#SBATCH -o /scratch/andre_csillaghy/rocrate_trial/logs/build-%j.out
# RO-Crate trial: catalogue of the 4 Dec 2015 run. Reads data, writes only under rocrate_trial/.
T=/scratch/andre_csillaghy/rocrate_trial; S=$T/status
rm -f $S/build.*; mkdir -p $T/1133236216_extra $S
t0=$(date +%s)
$HOME/paircars/miniforge3/bin/conda list -p $HOME/paircars/miniforge3/envs/paircars_kf_env > $T/1133236216_extra/paircars_kf_env_packages.txt 2>&1
rm -rf $T/crate_1133236216
python3 $T/scripts/crate.py build $T/scripts/1133236216.json $T/crate_1133236216 > $S/build.txt 2>&1
echo "exit=$? seconds=$(( $(date +%s)-t0 ))" >> $S/build.txt
du -sh $T/crate_1133236216 >> $S/build.txt
date -Is > $S/build.done
