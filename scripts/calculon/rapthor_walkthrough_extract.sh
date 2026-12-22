#!/bin/bash
# Cut 6 time steps from the middle of the raw Sun and 3C444 files (coarse channels 84-85) and of the
# calibrated Sun data rapthor starts from, for the rapthor walkthrough notebook. Runs inside the
# rapthor-mwa image (DP3, python-casacore); called by walkthrough/get_rapthor_data.sh.
set -e
S=/scratch/andre_csillaghy; X=$S/rapthor/walkthrough_extract
cut() {  # $1 input MS, $2 output MS: 6 time steps from the middle
  n=$(python3 -c "from casacore.tables import table; import numpy as np, sys; t=table(sys.argv[1],ack=False); print(len(np.unique(t.getcol(\"TIME\"))))" "$1")
  DP3 msin="$1" msin.datacolumn=DATA msin.starttimeslot=$((n / 2 - 3)) msin.ntimes=6 msout="$2" msout.datacolumn=DATA \
    msout.antennacompression=False msout.uvwcompression=False msout.flagcompression=False steps=[] > /dev/null
  echo "$2: $n steps in, 6 out"
}
cut $S/paircars/data/1133149192_ch84-85/1133149192_ch84-85.ms $X/sun_raw_6steps.ms
cut $S/paircars/data/1133161488_ch84-85/1133161488_ch84-85.ms $X/3c444_raw_6steps.ms
cut $S/rapthor/raw_1133149192_ch84/1133149192_ch84_3c444.ms $X/sun_calibrated_6steps.ms
cp $S/paircars/data/1133149192_ch84-85/1133149192.metafits $S/paircars/data/1133161488_ch84-85/1133161488.metafits $X/
du -sh $X/*
