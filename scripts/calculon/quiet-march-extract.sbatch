#!/bin/bash
# Extract the four Figure 4 channel pairs for 26 March 2015.
#
#   sbatch -M calc-cpu ~/mwa/sharma2020/quiet-march-extract.sbatch
#
#SBATCH --job-name=qm-extract
#SBATCH --partition=cpu-daily
#SBATCH --time=03:00:00
#SBATCH -n1 -c2 --mem=8G
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%j.log
#SBATCH --mail-type=END,FAIL
#SBATCH --mail-user=andre.csillaghy@fhnw.ch

set -euo pipefail
EX="$HOME/mwa/extract-fig4.sh"
export DEST=/scratch/$USER/mwa/quiet_noon/1111376776
bash "$EX" 1111376776 1125020
export DEST=/scratch/$USER/mwa/quiet_noon/1111367952
bash "$EX" 1111367952 1125021
echo EXTRACT_MARCH_OK
ls -ld /scratch/$USER/mwa/quiet_noon/1111376776/*.ms \
       /scratch/$USER/mwa/quiet_noon/1111367952/*.ms
