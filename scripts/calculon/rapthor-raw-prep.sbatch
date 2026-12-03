#!/bin/bash
# Calibrate the raw 3 December 2015 quiet-Sun visibilities ourselves, for rapthor,
# without any P-AIRCARS product: DP3 (rapthor's own calibration tool) solves 3C444
# against GGSM with the MWA beam, then applies the gains to the Sun scan, keeps
# coarse channel 84, phase-shifts to the Sun and averages to 160 kHz. CPU node:
#
#   sbatch -M calc-cpu --export=ALL,SUBMIT_RAPTHOR=1 ~/mwa-repo-scripts/rapthor-raw-prep.sbatch
#
# Inputs (birli 0.20 MS, 2 s, 80 kHz, no AOFlagger, coarse channels 84-85; the same
# files P-AIRCARS started from):
#   SUN_MS  /scratch/$USER/paircars/data/1133149192_ch84-85/1133149192_ch84-85.ms
#   CAL_MS  /scratch/$USER/paircars/data/1133161488_ch84-85/1133161488_ch84-85.ms (3C444)
# Sky model: GGSM (~/mwa/cal/GGSM_updated.fits), NSRC brightest within 20 deg of the
# 3C444 pointing, converted by ggsm_to_dp3.py.
# Output: $OUT/1133149192_ch84_3c444.ms (DATA = 3C444-calibrated and scaled for the
# attenuation difference, phase centre = Sun,
# 8 x 160 kHz, 2 s). SUBMIT_RAPTHOR=1 then submits rapthor-quiet.sbatch with
# RUN=1133149192_ch84_raw_A5.
#
# Why not hyperdrive: 0.7.0 and 0.6.1 solved only the lowest ~0.3 MHz of each 2015
# band on these files (80 and 160 kHz, channels 84-85 and 125-126; beam, sky model,
# dead-tile flag and GPU/CPU made no difference; CASA calibrates the same files).
# Jobs 289914-291304, 2-3 Dec 2026. Cause not confirmed.
# Status: ~/overnight/rapthor_raw_prep.md
#SBATCH --job-name=rapthor-prep
#SBATCH --partition=cpu-daily
#SBATCH --cpus-per-task=64
#SBATCH --mem=120G
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x-%j.out

set -euo pipefail
source "$HOME/mwa/mwa-env.sh"
SUN_MS=${SUN_MS:-/scratch/$USER/paircars/data/1133149192_ch84-85/1133149192_ch84-85.ms}
CAL_MS=${CAL_MS:-/scratch/$USER/paircars/data/1133161488_ch84-85/1133161488_ch84-85.ms}
SRC=$HOME/mwa/cal/GGSM_updated.fits
SUN_META=${SUN_META:-${SUN_MS%/*}/1133149192.metafits}
CAL_META=${CAL_META:-${CAL_MS%/*}/1133161488.metafits}
# Pointing of the 3C444 scan (metafits) and topocentric Sun at mid-scan (the same
# centre as the P-AIRCARS MS used for runs A-A5).
CAL_RA=${CAL_RA:-332.3931}; CAL_DEC=${CAL_DEC:--14.6787}
SUN_RA=${SUN_RA:-248.80454}; SUN_DEC=${SUN_DEC:--22.00776}
OUT=/scratch/$USER/rapthor/raw_1133149192_ch84
ST=$HOME/overnight/rapthor_raw_prep.md
mkdir -p "$OUT" "$HOME/overnight"
note() { echo "- $(date '+%Y-%m-%d %H:%M') $*" >> "$ST"; }
echo "# rapthor raw prep (DP3), job $SLURM_JOB_ID on $(hostname)" > "$ST"
trap 'rc=$?; note "exited with code $rc (log ~/mwa/logs/rapthor-prep-$SLURM_JOB_ID.out)"' EXIT
D() { singularity exec --bind /scratch --env OPENBLAS_NUM_THREADS=1 "$RAPTHOR_SIF" "$@"; }

# Dead tiles: median cross-correlation amplitude zero (Tile015, index 4, in the 3C444
# MS: mostly zero, a few baselines not), not flagged in the MS or the metafits.
dead() { D python3 -I -c "
from casacore.tables import table; import numpy as np, sys
t = table(sys.argv[1], ack=False); n = t.nrows() // 2
a1 = t.getcol('ANTENNA1', n, 20000); a2 = t.getcol('ANTENNA2', n, 20000)
d = np.abs(t.getcol('DATA', n, 20000)).max(axis=(1, 2))
names = table(sys.argv[1] + '/ANTENNA', ack=False).getcol('NAME')
x = a1 != a2
print(','.join(names[k] for k in range(len(names)) if np.median(d[x & ((a1 == k) | (a2 == k))]) == 0))
" "$1"; }
DEAD_CAL=$(dead "$CAL_MS"); DEAD_SUN=$(dead "$SUN_MS")
note "dead tiles: 3C444 [${DEAD_CAL}], Sun [${DEAD_SUN}]"
flagargs() {  # $1 channel list, $2 comma-separated antenna names
  echo "flag.type=preflagger flag.chan=[$1]${2:+ flag.baseline=[$2]}"
}

sky=$OUT/3c444_ggsm.skymodel
D python3 -I "$HOME/mwa-repo-scripts/ggsm_to_dp3.py" "$SRC" --ra "$CAL_RA" --dec "$CAL_DEC" \
  --nsrc "${NSRC:-300}" --out "$sky" | tee -a "$ST"

# DP3 writes the flagged, 8 s 3C444 data to a new MS; never an empty msout, which
# would update the input MS in place.
cal8=$OUT/3c444_ch84-85_8s.ms
BEAMH5=/opt/mwa_full_embedded_element_pattern.h5
sol=$OUT/dp3_3c444_ch84-85.h5
if [[ ! -s $sol ]]; then
  note "DP3 ddecal on 3C444 (averaged to 8 s: at 2 s one solution over the scan ran out of 60 GB, job 365766): diagonal gains, one direction (all sources in one patch), one per 80 kHz channel over the scan, MWA beam"
  rm -f "$sol.partial"
  # shellcheck disable=SC2046
  rm -rf "$cal8"
  D DP3 numthreads="$SLURM_CPUS_PER_TASK" msin="$CAL_MS" msin.datacolumn=DATA msout="$cal8" \
    steps=[flag,avg,solve] $(flagargs 0,8,15,16,24,31 "$DEAD_CAL") \
    avg.type=averager avg.timestep=4 \
    solve.type=ddecal solve.mode=diagonal solve.sourcedb="$sky" solve.h5parm="$sol.partial" \
    solve.solint=0 solve.nchan=1 solve.maxiter=200 solve.tolerance=1e-5 \
    solve.uvlambdamin=50 solve.usebeammodel=true solve.beammode=full \
    solve.coefficients_path="$BEAMH5" solve.usefastpredict=false
  # beammode, coefficients_path, usefastpredict as in rapthor-mwa's own DDECal steps
  # (pipeline/steps/ddecal*.cwl: array_factor makes the MWA model vanish; FastPredict
  # races on the HDF5 file with more than one thread).
  mv "$sol.partial" "$sol"
fi
D python3 -I -c "
import h5py, numpy as np, sys
s = h5py.File(sys.argv[1], 'r')['sol000']
a = s['amplitude000/val'][...]; ax = s['amplitude000/val'].attrs['AXES'].decode().split(',')
fa = np.moveaxis(a, ax.index('freq'), 0).reshape(a.shape[ax.index('freq')], -1)
print('solution axes', ax, a.shape)
assert a.shape[ax.index('dir')] == 1, 'expected one direction (sky model needs one patch)'
print('finite per channel', np.round(np.isfinite(fa).mean(1), 2))
print('median amp per channel', np.round(np.nanmedian(fa, 1), 4))
" "$sol" | tee -a "$ST"
note "solutions: $sol"

ms=$OUT/1133149192_ch84_3c444.ms
rm -rf "$ms"
note "DP3: channel 84 (first 16 x 80 kHz), apply 3C444 gains, shift to Sun $SUN_RA $SUN_DEC, average to 160 kHz"
# Plain storage managers: rapthor's predict step reads this MS and writes it without
# antenna/UVW compression, and DP3 then fails ("RecordInterface::define - new
# fieldNumber exceeds #fields", job 367855) if the input used them.
# shellcheck disable=SC2046
D DP3 numthreads="$SLURM_CPUS_PER_TASK" msin="$SUN_MS" msin.datacolumn=DATA \
  msin.startchan=0 msin.nchan=16 msout="$ms" msout.datacolumn=DATA \
  msout.antennacompression=False msout.uvwcompression=False msout.flagcompression=False \
  steps=[flag,apply,shift,avg] $(flagargs 0,8,15 "$DEAD_CAL${DEAD_SUN:+,$DEAD_SUN}") \
  apply.type=applycal apply.parmdb="$sol" apply.steps=[amp,ph] \
  apply.amp.correction=amplitude000 apply.ph.correction=phase000 \
  shift.type=phaseshifter "shift.phasecenter=[${SUN_RA}deg,${SUN_DEC}deg]" \
  avg.type=averager avg.freqstep=2

# Attenuation: the Sun scan has more analogue attenuation (metafits ATTEN_DB) than the
# calibrator, so the 3C444 gains leave it too faint by 10^(dB difference / 10) in
# power. P-AIRCARS corrects for this in scale_bandpass (gain x 10^(-dB/20) per
# antenna). Without it the raw_A5 maps were 18.9x below P-AIRCARS (job 367907);
# 14 - 1 = 13 dB is 19.95x.
D python3 -I -c "
from casacore.tables import table; import sys
def atten(f):
    h = open(f, 'rb').read(2880 * 40).decode('latin1')
    return next(float(h[i + 10:i + 80].split('/')[0]) for i in range(0, len(h), 80) if h[i:i + 8] == 'ATTEN_DB')
a_sun, a_cal = atten(sys.argv[2]), atten(sys.argv[3])
k = 10 ** ((a_sun - a_cal) / 10)
t = table(sys.argv[1], readonly=False, ack=False); n = t.nrows(); step = 100000
for r in range(0, n, step):
    m = min(step, n - r); t.putcol('DATA', t.getcol('DATA', r, m) * k, r, m)
t.close()
print(f'attenuation Sun {a_sun} dB, 3C444 {a_cal} dB: DATA x {k:.3f}')
" "$ms" "$SUN_META" "$CAL_META" | tee -a "$ST"
D python3 -I -c "
from casacore.tables import table; import numpy as np, sys
p = sys.argv[1]; t = table(p, ack=False)
f = table(p + '/SPECTRAL_WINDOW', ack=False).getcol('CHAN_FREQ')[0]
fl = t.getcol('FLAG'); x = t.getcol('ANTENNA1') != t.getcol('ANTENNA2')
d = np.abs(t.getcol('DATA'))[x][..., 0]
print('rows', t.nrows(), 'chan MHz', np.round(f / 1e6, 3))
print('flagged per chan', np.round(fl[x][..., 0].mean(0), 3))
print('median |XX| per chan (Jy)', np.round(np.nanmedian(np.where(fl[x][..., 0], np.nan, d), 0), 1))
" "$ms" | tee -a "$ST"
note "prepared $ms"

if [[ ${SUBMIT_RAPTHOR:-0} == 1 ]]; then
  cd "$HOME/mwa"
  j=$(sbatch -M calc-cpu --parsable \
    --export=ALL,RUN=1133149192_ch84_raw_A5,NMITER_FIXED=1,SRC_MS="$ms",CONF=$HOME/mwa-repo-scripts/rapthor \
    "$HOME/mwa-repo-scripts/rapthor-quiet.sbatch")
  note "submitted rapthor job $j (status ~/overnight/rapthor_1133149192_ch84_raw_A5.md)"
fi
