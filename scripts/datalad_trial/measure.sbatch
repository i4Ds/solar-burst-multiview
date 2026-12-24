#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 1 --mem=2G --time=02:00:00
#SBATCH -J datalad-measure
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/measure-%j.out
# DataLad trial, step 2: files and bytes per item (4 Dec 2015 run) and in both NAS folders.
# Read-only: only find/stat. Output: status/measure.tsv, status/nas.tsv, status/nas_dec4.txt
set -uo pipefail
S=/scratch/andre_csillaghy/datalad_trial/status
P=/scratch/andre_csillaghy/paircars
NAS=/mnt/nas05/data02/MWA_data/data
echo -e "item\tfiles\tbytes" > $S/measure.tsv
for d in $P/data/1133236216_ch76-77_cenaflag/1133236216_ch76-77.ms \
         $P/data/1133236576_ch76-77_rfiflag_cenaflag \
         $P/out/1133236216_ch76-77_cenaflag \
         $P/work/*1133236216_ch76-77_cenaflag*; do
  [[ -e $d ]] || continue
  n=$(find "$d" -type f | wc -l); b=$(find "$d" -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}')
  echo -e "$d\t$n\t$b" >> $S/measure.tsv
done
# per file type inside the run output
find $P/out/1133236216_ch76-77_cenaflag -type f -printf '%s %f\n' | awk '{n=split($2,a,"."); e=(n>1)?a[n]:"none"; c[e]++; s[e]+=$1} END{for(e in c) print "out_ext_"e"\t"c[e]"\t"s[e]}' >> $S/measure.tsv
echo -e "folder\tentries\tfiles_total\tbytes_total\ttars\ttar_bytes" > $S/nas.tsv
for f in mwa_data mwa_data2; do
  e=$(ls $NAS/$f | wc -l)
  read nf nb < <(find $NAS/$f -type f -printf '%s\n' | awk '{s+=$1;n++} END{print n+0, s+0}')
  read nt tb < <(find $NAS/$f -type f -name '*.tar' -printf '%s\n' | awk '{s+=$1;n++} END{print n+0, s+0}')
  echo -e "$f\t$e\t$nf\t$nb\t$nt\t$tb" >> $S/nas.tsv
done
find $NAS -maxdepth 3 -name '11332362*' -o -maxdepth 3 -name '11332365*' | xargs -r ls -ld > $S/nas_dec4.txt
date -Is > $S/measure.done
