#!/bin/bash
# 3 December 2015, rapthor raw_A5 setup at every coarse channel: one Slurm array task
# per coarse-channel pair (index into PAIRS). Same chain as rapthor-raw-prep.sbatch
# (run raw_A5, channel 84), generalised to any input resolution:
#   1. DP3 ddecal on 3C444 1133161488 for the pair (GGSM, one patch, MWA beam,
#      diagonal gains per 80 kHz over the scan, data averaged to 8 s);
#   2. per coarse channel: apply, phase shift to the Sun, average to 160 kHz / 2 s,
#      scale DATA for the attenuation difference (metafits ATTEN_DB), plain storage;
#   3. per coarse channel: rapthor parset from quiet_1133149192_ch84_raw_A5.parset with
#      the pixel size scaled as 40" x 108 MHz / f, and submit rapthor-quiet.sbatch
#      (RUN=1133149192_ch<cc>_raw24).
#
#   sbatch --array=0-11 ~/mwa-repo-scripts/raw24/prep.sbatch
#
# Inputs from raw24/extract.sbatch. Status ~/overnight/raw24.md (one line per step).
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 32
#SBATCH --mem=120G
#SBATCH -t 04:00:00
#SBATCH -J raw24-prep
#SBATCH -o /home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/mwa/mwa-env.sh"
PAIRS=(62-63 69-70 76-77 84-85 93-94 103-104 113-114 125-126 139-140 153-154 169-170 187-188)
PAIR=${PAIR:-${PAIRS[$SLURM_ARRAY_TASK_ID]}}
SUN=1133149192; CAL=1133161488
R24=/scratch/$USER/rapthor/raw24
SUN_MS=$R24/data/${SUN}_ch$PAIR/${SUN}_ch$PAIR.ms
CAL_MS=$R24/data/${CAL}_ch$PAIR/${CAL}_ch$PAIR.ms
SUN_META=${SUN_MS%/*}/$SUN.metafits; CAL_META=${CAL_MS%/*}/$CAL.metafits
SRC=$HOME/mwa/cal/GGSM_updated.fits
CAL_RA=332.3931; CAL_DEC=-14.6787          # 3C444 scan pointing (metafits)
SUN_RA=248.80454; SUN_DEC=-22.00776        # topocentric Sun at mid-scan, as raw_A5
OUT=$R24/prep/ch$PAIR
ST=$HOME/overnight/raw24.md
mkdir -p "$OUT" "$R24/conf"
# rapthor-quiet.sbatch runs $CONF/../rapthor_filter_skymodel.py
cp "$HOME/mwa-repo-scripts/rapthor_filter_skymodel.py" "$R24/conf/.filter.$$" && mv -f "$R24/conf/.filter.$$" "$R24/conf/rapthor_filter_skymodel.py"  # 12 tasks at once
note() { echo "- $(date '+%Y-%m-%d %H:%M') ch$PAIR: $*" >> "$ST"; }
trap 'rc=$?; [[ $rc != 0 ]] && note "prep job ${SLURM_ARRAY_JOB_ID:-$SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID:-} FAILED, exit $rc (log ~/mwa/logs/raw24-prep_${SLURM_ARRAY_JOB_ID:-}_${SLURM_ARRAY_TASK_ID:-}.log)"' EXIT
D() { singularity exec --bind /scratch --env OPENBLAS_NUM_THREADS=1 "$RAPTHOR_SIF" "$@"; }

# Input resolution: interval (s), channel width (kHz), channels per coarse channel,
# frequency of the pair centre (Hz).
read -r INT DCH NCC FMID < <(D python3 -I -c "
from casacore.tables import table; import sys
t = table(sys.argv[1], ack=False); f = table(sys.argv[1] + '/SPECTRAL_WINDOW', ack=False).getcol('CHAN_FREQ')[0]
d = (f[1] - f[0]) / 1e3
print(t.getcol('INTERVAL', 0, 1)[0], round(d, 3), int(round(1280 / d)), f.mean())
" "$SUN_MS")
read -r CINT CDCH < <(D python3 -I -c "
from casacore.tables import table; import sys
t = table(sys.argv[1], ack=False); f = table(sys.argv[1] + '/SPECTRAL_WINDOW', ack=False).getcol('CHAN_FREQ')[0]
print(t.getcol('INTERVAL', 0, 1)[0], round((f[1] - f[0]) / 1e3, 3))
" "$CAL_MS")
note "inputs: Sun ${INT} s ${DCH} kHz (${NCC} per coarse channel), 3C444 ${CINT} s ${CDCH} kHz"
ifloor() { python3 -c "import sys; print(max(1, int(round(float(sys.argv[1]) / float(sys.argv[2])))))" "$1" "$2"; }

# Flagged channels per coarse channel: 80 kHz at each edge and the centre (DC) channel,
# as raw_A5 (0, 8, 15 at 80 kHz).
edgechans() {  # $1 channel width kHz, $2 number of coarse channels
  python3 -c "
import sys
d, n = float(sys.argv[1]), int(sys.argv[2]); m = int(round(1280 / d)); e = max(1, int(round(80 / d)))
c = []
for k in range(n):
    c += [k * m + i for i in range(e)] + [k * m + m // 2] + [k * m + m - 1 - i for i in range(e)]
print(','.join(map(str, sorted(set(c)))))" "$1" "$2"; }

dead() { D python3 -I -c "
from casacore.tables import table; import numpy as np, sys
t = table(sys.argv[1], ack=False); n = t.nrows() // 2
a1 = t.getcol('ANTENNA1', n, 20000); a2 = t.getcol('ANTENNA2', n, 20000)
d = np.median(np.abs(t.getcol('DATA', n, 20000)), axis=(1, 2))  # row median: at 40 kHz the row maximum of Tile015 is not zero
names = table(sys.argv[1] + '/ANTENNA', ack=False).getcol('NAME')
x = a1 != a2
print(','.join(names[k] for k in range(len(names)) if np.median(d[x & ((a1 == k) | (a2 == k))]) == 0))
" "$1"; }
DEAD_CAL=$(dead "$CAL_MS"); DEAD_SUN=$(dead "$SUN_MS")
DEAD=$(echo "$DEAD_CAL,$DEAD_SUN" | tr ',' '\n' | sed '/^$/d' | sort -u | paste -sd, -)  # sed, not grep: grep fails on no lines
note "dead tiles: 3C444 [${DEAD_CAL}], Sun [${DEAD_SUN}]"
flagargs() { echo "flag.type=preflagger flag.chan=[$1]${2:+ flag.baseline=[$2]}"; }

# 1. Solve on 3C444.
sky=$OUT/3c444_ggsm.skymodel
D python3 -I "$HOME/mwa-repo-scripts/ggsm_to_dp3.py" "$SRC" --ra "$CAL_RA" --dec "$CAL_DEC" \
  --freq "$FMID" --nsrc 300 --out "$sky" >> "$OUT/ggsm.txt"
sol=$OUT/dp3_3c444_ch$PAIR.h5
# UVMIN (default 50 lambda): 300 for 103-104, 113-114 and 139-188. With 50 the 3C444 solve
# diverged there (88-103 of 128 tiles off by >3x); with 300 at most 1 tile (tests 5 Dec
# 2026 on 113-114, 139-140, 187-188). Short baselines carry something the GGSM model
# lacks; possibly the Sun in a grating lobe (the 3C444 scan is in daytime), not confirmed.
note "3C444 solve with uvlambdamin ${UVMIN:-50}"
if [[ ! -s $sol ]]; then
  rm -rf "$OUT/3c444_8s.ms" "$sol.partial"
  # shellcheck disable=SC2046
  D DP3 numthreads="$SLURM_CPUS_PER_TASK" msin="$CAL_MS" msin.datacolumn=DATA msout="$OUT/3c444_8s.ms" \
    steps=[flag,avg,solve] $(flagargs "$(edgechans "$CDCH" 2)" "$DEAD_CAL") \
    avg.type=averager avg.timestep="$(ifloor 8 "$CINT")" avg.freqstep="$(ifloor 80 "$CDCH")" \
    solve.type=ddecal solve.mode=diagonal solve.sourcedb="$sky" solve.h5parm="$sol.partial" \
    solve.solint=0 solve.nchan=1 solve.maxiter=200 solve.tolerance=1e-5 \
    solve.uvlambdamin="${UVMIN:-50}" solve.usebeammodel=true solve.beammode=full \
    solve.coefficients_path=/opt/mwa_full_embedded_element_pattern.h5 solve.usefastpredict=false \
    > "$OUT/solve.log" 2>&1
  mv "$sol.partial" "$sol"
  rm -rf "$OUT/3c444_8s.ms"
fi
D python3 -I -c "
import h5py, numpy as np, sys
s = h5py.File(sys.argv[1], 'r')['sol000']
a = s['amplitude000/val'][...]; ax = s['amplitude000/val'].attrs['AXES'].decode().split(',')
assert a.shape[ax.index('dir')] == 1
fa = np.moveaxis(a, ax.index('freq'), 0).reshape(a.shape[ax.index('freq')], -1)
print(f'3C444 gains: finite {np.isfinite(fa).mean():.2f}, median amplitude {np.nanmedian(fa):.3f} '
      f'(per channel {np.nanmin(np.nanmedian(fa, 1)):.3f}-{np.nanmax(np.nanmedian(fa, 1)):.3f})')
" "$sol" | while read -r l; do note "$l"; done

# 2-3. Each coarse channel of the pair.
lo=${PAIR%-*}; hi=${PAIR#*-}
for cc in "$lo" "$hi"; do
  k=$([[ $cc == "$lo" ]] && echo 0 || echo 1)
  RUN=${SUN}_ch${cc}_raw24
  ms=$OUT/${SUN}_ch${cc}_3c444.ms
  rm -rf "$ms"
  # shellcheck disable=SC2046
  D DP3 numthreads="$SLURM_CPUS_PER_TASK" msin="$SUN_MS" msin.datacolumn=DATA \
    msin.startchan=$((k * NCC)) msin.nchan="$NCC" msout="$ms" msout.datacolumn=DATA \
    msout.antennacompression=False msout.uvwcompression=False msout.flagcompression=False \
    steps=[flag,apply,shift,avg] $(flagargs "$(edgechans "$DCH" 1)" "$DEAD") \
    apply.type=applycal apply.parmdb="$sol" apply.steps=[amp,ph] \
    apply.amp.correction=amplitude000 apply.ph.correction=phase000 \
    shift.type=phaseshifter "shift.phasecenter=[${SUN_RA}deg,${SUN_DEC}deg]" \
    avg.type=averager avg.freqstep="$(ifloor 160 "$DCH")" avg.timestep="$(ifloor 2 "$INT")" \
    > "$OUT/apply_ch$cc.log" 2>&1
  D python3 -I -c "
from casacore.tables import table; import numpy as np, sys
def atten(f):
    h = open(f, 'rb').read(2880 * 40).decode('latin1')
    return next(float(h[i + 10:i + 80].split('/')[0]) for i in range(0, len(h), 80) if h[i:i + 8] == 'ATTEN_DB')
k = 10 ** ((atten(sys.argv[2]) - atten(sys.argv[3])) / 10)
t = table(sys.argv[1], readonly=False, ack=False); n = t.nrows(); step = 100000
for r in range(0, n, step):
    m = min(step, n - r); t.putcol('DATA', t.getcol('DATA', r, m) * k, r, m)
f = table(sys.argv[1] + '/SPECTRAL_WINDOW', ack=False).getcol('CHAN_FREQ')[0]
fl = t.getcol('FLAG'); x = t.getcol('ANTENNA1') != t.getcol('ANTENNA2')
d = np.where(fl[x][..., 0], np.nan, np.abs(t.getcol('DATA'))[x][..., 0])
print(f'{f.mean() / 1e6:.2f} MHz, {len(f)} x {(f[1] - f[0]) / 1e3:.0f} kHz, {t.nrows()} rows, attenuation x {k:.2f}, '
      f'flagged {fl[x][..., 0].mean():.3f}, median |XX| {np.nanmedian(d):.0f} Jy')
" "$ms" "$SUN_META" "$CAL_META" | while read -r l; do note "ch$cc $l"; done

  # Parset: raw_A5 with run name, pixel size and node-local scratch changed.
  f_mhz=$(D python3 -I -c "from casacore.tables import table; import sys; print(table(sys.argv[1] + '/SPECTRAL_WINDOW', ack=False).getcol('CHAN_FREQ')[0].mean() / 1e6)" "$ms")
  cell=$(python3 -c "import sys; print(round(40 * 108 / float(sys.argv[1])))" "$f_mhz")
  conf=$R24/conf/ch$cc; mkdir -p "$conf"
  cp "$HOME/mwa-repo-scripts/rapthor/strategy_sun_phaseonly_mask3.py" "$conf/"
  sed -e "s#1133149192_ch84_raw_A5#$RUN#g" -e "s#/tmp/rapthor_rawA5#/tmp/rapthor_r24_$cc#" \
      -e "s#1133149192_ch84_3c444.ms#$(basename "$ms")#" \
      -e "s#^cellsize_arcsec = .*#cellsize_arcsec = $cell.0#" \
      -e "1s#.*#\# Rapthor run $RUN: raw_A5 setup (quiet_1133149192_ch84_raw_A5.parset) at coarse channel $cc, $(printf %.2f "$f_mhz") MHz; written by raw24/prep.sbatch#" \
      "$HOME/mwa-repo-scripts/rapthor/quiet_1133149192_ch84_raw_A5.parset" > "$conf/quiet_$RUN.parset"
  grep -q "cellsize_arcsec = $cell.0" "$conf/quiet_$RUN.parset"
  rm -rf "/scratch/$USER/rapthor/$RUN"
  j=$(cd "$HOME/mwa" && sbatch -M calc-cpu --parsable \
      --export=ALL,RUN="$RUN",NMITER_FIXED=1,SRC_MS="$ms",CONF="$conf",SKY_SCALE="${cell}asec",SKY_SIZE=$((16 * 3600 / cell)) \
      "$HOME/mwa-repo-scripts/rapthor-quiet.sbatch")
  note "ch$cc: ${cell}\" pixels, rapthor job ${j%;*} (status ~/overnight/rapthor_$RUN.md)"
done
