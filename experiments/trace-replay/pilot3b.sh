#!/bin/sh
# Pilot 3b: Python with 2 batches of 500 documents per peak; gate only.
set -e
./build.sh
./workload_python.sh /work/traces/pilot3b_py 2 500
export MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0
f=$(ls -S traces/pilot3b_py.*.bin | head -1); n=$(basename $f .bin); T=$(( $(stat -c %s $f) / 32 / 20 ))
echo "== $n events=$(( $(stat -c %s $f) / 32 )) T=$T"
./replay_p12 trace=$f mode=profile > results/pilot3/$n.profile.txt
./replay_p12 trace=$f mode=site T=$T sample=0 out=results/pilot3/${n}_site 2>/dev/null
python3 gate.py results/pilot3/${n}_site.bins.csv results/pilot3/$n.profile.txt $T
