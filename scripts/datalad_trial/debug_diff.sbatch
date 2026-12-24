#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 1 --mem=2G --time=00:20:00
#SBATCH -J datalad-diff
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/debug_diff-%j.out
# Compare the original calibrated MS with the dataset copy: file list, types, sizes, content.
T=/scratch/andre_csillaghy/datalad_trial
A=$(ls -d /scratch/andre_csillaghy/paircars/out/1133236216_ch76-77_cenaflag/20151204/1133236216_target/calibrated_ms/target_1133236216_ch_76_*.ms)
B=$(ls -d $T/quiet2015/1133236216/images/20151204/1133236216_target/calibrated_ms/target_1133236216_ch_76_*.ms)
echo "== find -printf type size name (A vs B)"
diff <(cd $A && find . -printf '%y %s %p\n' | sort -k3) <(cd $B && find . -printf '%y %s %p\n' | sort -k3)
echo "== content diff"
diff -rq $A $B
echo "== symlinks in original"
find $A -type l -printf '%p -> %l\n' | head
date -Is > $T/status/diff.done
