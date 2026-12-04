#!/bin/sh
# Pilot for round 3: trace, then per-site replay and profile only, then the gate.
set -e
./build.sh
./workload_python.sh /work/traces/pilot3_py
./workload_redis_sets.sh /work/traces/pilot3_sets
export MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0
mkdir -p results/pilot3
for f in $(ls -S traces/pilot3_py.*.bin | head -1) $(ls -S traces/pilot3_sets.*.bin | head -1); do
  n=$(basename $f .bin); T=$(( $(stat -c %s $f) / 32 / 20 ))
  echo "== $n events=$(( $(stat -c %s $f) / 32 )) T=$T"
  ./replay_p12 trace=$f mode=profile > results/pilot3/$n.profile.txt
  ./replay_p12 trace=$f mode=site T=$T sample=0 out=results/pilot3/${n}_site 2>/dev/null
  python3 gate.py results/pilot3/${n}_site.bins.csv results/pilot3/$n.profile.txt $T
done
