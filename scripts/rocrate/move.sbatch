#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 1 --mem=2G --time=00:30:00
#SBATCH -J rocrate-move
#SBATCH -o /scratch/andre_csillaghy/rocrate_trial/logs/move-%j.out
# Move test with dummy files: "mwa_data2" content moves to "mwa_data"; relocate must find it by fingerprint.
T=/scratch/andre_csillaghy/rocrate_trial; S=$T/status; M=$T/move_test
rm -rf $M $S/move.*; mkdir -p $M/mwa_data2/ms_folder/ANTENNA $M/mwa_data
exec > $S/move.txt 2>&1
head -c 5000000 /dev/urandom > $M/mwa_data2/111_a_ms.tar
truncate -s 2200M $M/mwa_data2/222_big_ms.tar; printf 'marker' | dd of=$M/mwa_data2/222_big_ms.tar conv=notrunc 2>/dev/null
for f in table.dat table.f0 ANTENNA/table.dat; do head -c 100000 /dev/urandom > $M/mwa_data2/ms_folder/$f; done
cat > $M/config.json <<CFG
{"name":"move test","description":"dummy files","author":"test","places":{
 "#A":{"name":"NAS mwa_data2 (test)","host":"calculon","prefix":"$M/mwa_data2"},
 "#B":{"name":"NAS mwa_data (test)","host":"calculon","prefix":"$M/mwa_data"}},
 "pieces":[{"id":"tar-small","name":"small tar","path":"$M/mwa_data2/111_a_ms.tar"},
           {"id":"tar-big","name":"2.2 GB tar","path":"$M/mwa_data2/222_big_ms.tar"},
           {"id":"ms","name":"measurement set folder","path":"$M/mwa_data2/ms_folder"}],
 "software":[],"runs":[]}
CFG
python3 $T/scripts/crate.py build $M/config.json $M/crate
echo "== before move: locations"; python3 -c "import json;[print(e['@id'],e['url']) for e in json.load(open('$M/crate/ro-crate-metadata.json'))['@graph'] if 'url' in e]"
echo "== move everything from mwa_data2 to mwa_data"; mv $M/mwa_data2/* $M/mwa_data/
echo "== relocate"; t0=$(date +%s%N); python3 $T/scripts/crate.py relocate $M/crate $M; echo "relocate ms=$(( ($(date +%s%N)-t0)/1000000 ))"
echo "== after: locations"; python3 -c "import json;[print(e['@id'],e['url'],e['contentLocation']) for e in json.load(open('$M/crate/ro-crate-metadata.json'))['@graph'] if 'url' in e]"
echo "== relocate again (nothing moved)"; python3 $T/scripts/crate.py relocate $M/crate $M
echo "== delete one file, relocate"; rm $M/mwa_data/ms_folder/table.f0; python3 $T/scripts/crate.py relocate $M/crate $M
date -Is > $S/move.done
