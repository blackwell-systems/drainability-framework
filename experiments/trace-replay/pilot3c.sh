#!/bin/sh
# Pilot 3c: Python, one batch of 500 documents per peak; phase-based lifetimes; gate only.
set -e
./build.sh
./workload_python.sh /work/traces/pilot3c_py 1 500
export MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0
f=$(ls -S traces/pilot3c_py.*.bin | head -1); n=$(basename $f .bin)
echo "== $n events=$(( $(stat -c %s $f) / 32 ))"
./replay_p12 trace=$f mode=profile class=phase > results/pilot3/$n.profile.txt
./replay_p12 trace=$f mode=site class=phase sample=0 out=results/pilot3/${n}_site 2>/dev/null
python3 gate.py results/pilot3/${n}_site results/pilot3/$n.profile.txt
