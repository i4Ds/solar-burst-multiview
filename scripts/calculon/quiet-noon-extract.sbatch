#!/bin/bash
# Extract the four Figure 4 channel pairs for the 4 December 2015 control.
#
#   sbatch -M calc-cpu ~/mwa/sharma2020/quiet-noon-extract.sbatch
#
#SBATCH --job-name=qn-extract
#SBATCH --partition=cpu-daily
#SBATCH --time=03:00:00
#SBATCH -n1 -c2 --mem=8G
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%j.log
#SBATCH --mail-type=END,FAIL
#SBATCH --mail-user=andre.csillaghy@fhnw.ch

set -euo pipefail
EX="$HOME/mwa/extract-fig4.sh"
export DEST=/scratch/$USER/mwa/quiet_noon/1133236216
bash "$EX" 1133236216 1124591
export DEST=/scratch/$USER/mwa/quiet_noon/1133236576
bash "$EX" 1133236576 1124592
echo EXTRACT_ALL_OK
ls -ld /scratch/$USER/mwa/quiet_noon/1133236216/*.ms \
       /scratch/$USER/mwa/quiet_noon/1133236576/*.ms
