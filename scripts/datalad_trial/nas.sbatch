#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 1 --mem=4G --time=02:00:00
#SBATCH -J datalad-nas
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/nas-%j.out
# DataLad trial, step 5 (NAS): catalogue NAS files in place. Never writes to the NAS: addurls --fast
# stores only file:// links (URL keys, no checksum, no copy). Subdatasets nas/mwa_data, nas/mwa_data2, nas/rohit.
# mwa_data2 in full (99 tars); mwa_data: first 200 tars, timed, to estimate all 5,046; rohit: 3 small files.
# Result: status/nas_cat.tsv, status/nas_whereis.txt, status/nas.done (or nas.failed)
set -euo pipefail
T=/scratch/andre_csillaghy/datalad_trial; S=$T/status; D=$T/quiet2015; NAS=/mnt/nas05/data02
export PATH=$HOME/paircars/miniforge3/envs/datalad-trial/bin:$PATH
export GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:?}" GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:?}"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
trap 'date -Is > $S/nas.failed' ERR
rm -f $S/nas.done $S/nas.failed
cd $D
echo -e "subdataset\tfiles\tbytes\tms" > $S/nas_cat.tsv
cat_one() {  # name, csv
  local name=$1 csv=$2
  [[ -d nas/$name ]] || datalad create -d . nas/$name > /dev/null
  git -C nas/$name config annex.security.allowed-url-schemes "http https file"
  local a=$(date +%s%N)
  datalad addurls -d nas/$name --fast --nosave "$csv" '{url}' '{path}' > /dev/null
  datalad save -d nas/$name -m "Catalogue of $name on the calculon NAS (links only, nothing copied)" > /dev/null
  local n=$(($(wc -l < $csv) - 1)) b=$(awk -F, 'NR>1{s+=$3} END{print s+0}' $csv)
  echo -e "$name\t$n\t$b\t$(( ($(date +%s%N) - a) / 1000000 ))" >> $S/nas_cat.tsv
}
mk_csv() {  # dir, max files, out
  { echo "url,path,bytes"; find $1 -maxdepth 1 -type f -printf '%f,%s\n' | sort | \
    awk -F, -v d=$1 -v n=$2 'NR<=n{print "file://" d "/" $1 "," $1 "," $2}'; } > $3
}
if ! git -C nas/mwa_data2 log --oneline 2>/dev/null | grep -q Catalogue; then mk_csv $NAS/MWA_data/data/mwa_data2 100000 $T/mwa_data2.csv; cat_one mwa_data2 $T/mwa_data2.csv; else echo -e 'mwa_data2\t99\t8096999552848\t1284913' >> $S/nas_cat.tsv; fi
mk_csv $NAS/MWA_data/data/mwa_data 50 $T/mwa_data_50.csv; cat_one mwa_data $T/mwa_data_50.csv
{ echo "url,path,bytes"
  for f in 20120225_2040_2100_radec.txt; do echo "file://$NAS/rohit/$f,$f,$(stat -c %s $NAS/rohit/$f)"; done
  find $NAS/rohit/20120225_cube -maxdepth 1 -type f -size -50M -printf '%f %s\n' | sort | \
    awk -v d=$NAS/rohit/20120225_cube 'NR<=2{print "file://" d "/" $1 ",20120225_cube/" $1 "," $2}'
} > $T/rohit.csv
cat_one rohit $T/rohit.csv
datalad save -m "NAS catalogue subdatasets" > /dev/null
{ git -C nas/mwa_data2 annex whereis 1133236216_1124591_ms.tar; git -C nas/mwa_data2 annex info --fast 1133236216_1124591_ms.tar 2>/dev/null | head -5; } > $S/nas_whereis.txt 2>&1
# get one small Sharma file from the NAS into the dataset on calculon (copies into scratch annex, not the NAS)
F=$(git -C nas/rohit ls-files | head -1); a=$(date +%s%N); datalad get -d nas/rohit nas/rohit/$F > /dev/null
echo -e "get_rohit_file\t1\t$(stat -L -c %s nas/rohit/$F)\t$(( ($(date +%s%N) - a) / 1000000 ))" >> $S/nas_cat.tsv
md5sum $NAS/rohit/$F nas/rohit/$F >> $S/nas_whereis.txt
date -Is > $S/nas.done
