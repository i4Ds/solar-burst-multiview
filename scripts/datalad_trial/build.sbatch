#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 2 --mem=8G --time=04:00:00
#SBATCH -J datalad-build
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/build-%j.out
# DataLad trial, step 3: superdataset quiet2015/ with subdatasets 1133236216/ and code/.
# Copies 4 Dec 2015 files (ch76-77, Cen A flags kept) into the trial; the run folders are not touched.
# Times every save; result: status/build.tsv, status/build.done (or build.failed)
set -euo pipefail
T=/scratch/andre_csillaghy/datalad_trial; S=$T/status; P=/scratch/andre_csillaghy/paircars
export PATH=$HOME/paircars/miniforge3/envs/datalad-trial/bin:$PATH
export GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:?}" GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:?}"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
trap 'date -Is > $S/build.failed' ERR
SUN=$P/data/1133236216_ch76-77_cenaflag/1133236216_ch76-77.ms
CAL=$P/data/1133236576_ch76-77_rfiflag_cenaflag
OUT=$P/out/1133236216_ch76-77_cenaflag
D=$T/quiet2015; [[ -d $D ]] && chmod -R u+w $D && rm -rf $D; rm -f $S/build.tsv $S/build.done $S/build.failed
echo -e "step\tms\tfiles_added\tannex_objects" > $S/build.tsv
t() { local name=$1; shift; local t0=$(date +%s%N); "$@"; local t1=$(date +%s%N)
      local obj=$(find $D -path '*/.git/annex/objects/*' -type f 2>/dev/null | wc -l)
      echo -e "$name\t$(( (t1 - t0) / 1000000 ))\t${NADD:-}\t$obj" >> $S/build.tsv; }
datalad create -c yoda $D
cd $D
datalad create -d . 1133236216
# code: this repo at main, shipped as a git bundle
t code_clone datalad clone -d . $T/code.bundle code/solarburst
O=1133236216
mkdir -p $O/cal $O/ms_folder $O/ms_tar $O/images
cp -a --no-preserve=ownership $CAL $O/cal/
cp -a $SUN $O/ms_folder/
tar -C $(dirname $SUN) -cf $O/ms_tar/1133236216_ch76-77.ms.tar $(basename $SUN)
rsync -a --exclude='*.lock' --exclude='table.lock' $OUT/ $O/images/
NADD=$(find $O/ms_folder -type f | wc -l) t save_ms_folder datalad save -d $O -m "Sun MS ch76-77 as a folder (calibrated input to imaging)" $O/ms_folder
NADD=1 t save_ms_tar datalad save -d $O -m "Same MS as one tar" $O/ms_tar
NADD=$(find $O/cal -type f | wc -l) t save_cal datalad save -d $O -m "Cen A calibrator MS ch76-77, Cen A channels flagged" $O/cal
NADD=$(find $O/images -type f | wc -l) t save_images datalad save -d $O -m "P-AIRCARS outputs, 4 Dec 2015 ch76-77; P-AIRCARS keepflag (fd52fd4ce + restore_flag=False), run 1133236216_ch76-77_cenaflag" $O/images
t save_super datalad save -m "Add 4 Dec 2015 subdataset and code"
du -s --apparent-size --block-size=1 $D/1133236216/.git > $S/build_gitdir_bytes.txt
find $D -type f | wc -l > $S/build_total_files.txt
git -C $D/1133236216 annex info --fast > $S/build_annex_info.txt
date -Is > $S/build.done
