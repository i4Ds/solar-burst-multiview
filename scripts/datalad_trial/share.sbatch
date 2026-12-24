#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 1 --mem=4G --time=00:30:00
#SBATCH -J datalad-share
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/share-%j.out
# DataLad trial, step 6: clone as a colleague would, into a fresh folder; fetch a few things; show what
# the clone knows before fetching. Result: status/share.txt, status/share.done (or share.failed)
set -uo pipefail
T=/scratch/andre_csillaghy/datalad_trial; S=$T/status; C=$T/share_test
export PATH=$HOME/paircars/miniforge3/envs/datalad-trial/bin:$PATH
export GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:?}" GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:?}"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
rm -f $S/share.*; [[ -d $C ]] && chmod -R u+w $C && rm -rf $C
ms() { echo $(( ($(date +%s%N) - $1) / 1000000 )); }
{
a=$(date +%s%N); datalad clone $T/quiet2015 $C > /dev/null 2>&1; echo "clone_super_ms=$(ms $a)"
cd $C
a=$(date +%s%N); datalad get -n -r . > /dev/null 2>&1; echo "install_all_subdatasets_ms=$(ms $a)"
echo "subdatasets:"; datalad subdatasets -r 2>/dev/null | sed 's/^/  /'
echo "files known in clone: $(git -C 1133236216 ls-files | wc -l) (4 Dec) + $(git -C nas/mwa_data2 ls-files | wc -l) (mwa_data2)"
echo "disk used before any get: $(du -sh --apparent-size $C | cut -f1)"
a=$(date +%s%N); datalad get 1133236216/images/trial/ch76-image.fits > /dev/null 2>&1; echo "get_trial_fits_ms=$(ms $a) ok=$(test -s 1133236216/images/trial/ch76-image.fits && echo yes || echo no)"
a=$(date +%s%N); datalad get nas/rohit/20120225_2040_2100_radec.txt > /dev/null 2>&1; echo "get_rohit_from_nas_ms=$(ms $a) ok=$(test -s nas/rohit/20120225_2040_2100_radec.txt && echo yes || echo no)"
echo "whereis 4 Dec raw tar in the clone:"; git -C nas/mwa_data2 annex whereis 1133236216_1124591_ms.tar 2>&1 | sed 's/^/  /'
echo "provenance of the trial image, as the clone sees it:"; git log -1 --format='  %h %s' --grep='DATALAD RUNCMD'
echo "disk used after gets: $(du -sh --apparent-size $C | cut -f1)"
} > $S/share.txt 2>&1
date -Is > $S/share.done
