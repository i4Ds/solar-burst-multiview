#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 4 --mem=24G --time=04:00:00
#SBATCH -J datalad-prov
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/provenance-%j.out
# DataLad trial, step 4: one new WSClean image from the calibrated 4 Dec MS (ch 76), recorded with
# datalad containers-run, then datalad rerun to check it reproduces. No P-AIRCARS rerun.
# Result: status/prov.tsv, status/prov_log.txt, status/prov.done (or prov.failed)
set -euo pipefail
T=/scratch/andre_csillaghy/datalad_trial; S=$T/status; D=$T/quiet2015
export PATH=$HOME/paircars/miniforge3/envs/datalad-trial/bin:$PATH
export GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:?}" GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:?}"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
trap 'date -Is > $S/prov.failed' ERR
rm -f $S/prov.*
cd $D
echo -e "step\tms" > $S/prov.tsv
t() { local n=$1; shift; local a=$(date +%s%N); "$@"; echo -e "$n\t$(( ($(date +%s%N) - a) / 1000000 ))" >> $S/prov.tsv; }
# clean up a half-done earlier attempt
git config -f .datalad/config --remove-section datalad.containers.wsclean 2>/dev/null && datalad save -m "Drop half-registered container" .datalad/config || true
rm -rf .datalad/environments
mkdir -p containers
[[ -e containers/mwa-demo_cuda12.5.1.sif ]] || cp $HOME/mwa/images/mwa-demo_cuda12.5.1.sif containers/
t save_image datalad save -m "Singularity image mwatelescope/mwa-demo:cuda12.5.1 (WSClean)" containers/mwa-demo_cuda12.5.1.sif
t containers_add datalad containers-add wsclean -i containers/mwa-demo_cuda12.5.1.sif \
  --call-fmt 'singularity exec --env OPENBLAS_NUM_THREADS=1 -B /scratch {img} {cmd}'
singularity exec --env OPENBLAS_NUM_THREADS=1 -B /scratch containers/mwa-demo_cuda12.5.1.sif wsclean -version | head -3
MS=$(ls -d 1133236216/images/20151204/1133236216_target/calibrated_ms/target_1133236216_ch_76_*.ms)
rm -rf 1133236216/images/trial; mkdir -p 1133236216/images/trial
# WSClean segfaults without the MS's own table.lock files (shown by debug_lock*.sbatch). Keep P-AIRCARS's
# lock files, stored in git (tiny), and run with --explicit so lock rewrites are not taken as results.
ORIGMS=$(ls -d /scratch/andre_csillaghy/paircars/out/1133236216_ch76-77_cenaflag/20151204/1133236216_target/calibrated_ms/target_1133236216_ch_76_*.ms)
find $MS -name table.lock -delete
(cd $ORIGMS && find . -name table.lock -print0 | xargs -0 -I{} cp --parents {} $D/$MS/)
grep -q "table.lock" 1133236216/.gitattributes 2>/dev/null || echo "**/table.lock annex.largefiles=nothing" >> 1133236216/.gitattributes
datalad save -d 1133236216 -m "Unlocked calibrated MS ch76 + its table.lock files (WSClean needs them)" 1133236216
datalad save -m "Update 4 Dec subdataset"
t containers_run datalad containers-run --explicit -n wsclean \
  -m "Trial image: WSClean, calibrated 4 Dec 2015 MS ch 76, Stokes I" \
  --input "$MS" --output 1133236216/images/trial \
  "wsclean -name 1133236216/images/trial/ch76 -size 512 512 -scale 1amin -weight briggs 0 -niter 2000 -mgain 0.85 -auto-threshold 3 -no-update-model-required -j 4 $MS"
H1=$(git -C 1133236216 annex lookupkey images/trial/ch76-image.fits)
t rerun datalad rerun
H2=$(git -C 1133236216 annex lookupkey images/trial/ch76-image.fits)
{ echo "key_first=$H1"; echo "key_rerun=$H2"; [[ $H1 == $H2 ]] && echo "identical=yes" || echo "identical=no"; } > $S/prov_keys.txt
git log -3 --format='--- %h %s%n%b' > $S/prov_log.txt
date -Is > $S/prov.done
