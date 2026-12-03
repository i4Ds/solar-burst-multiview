#!/bin/bash
# DR of the 4 Dec 2015 CASA and P-AIRCARS maps with P-AIRCARS's calc_solar_image_stat.
#SBATCH --job-name=dr-d4
#SBATCH --partition=cpu-daily
#SBATCH --time=02:00:00
#SBATCH -n1 -c2 --mem=16G
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%j.log
set -euo pipefail
source "$HOME/paircars/env.sh"
python "$HOME/mwa/cena_model/dr_paircars.py"
echo DR_OK
