#!/bin/sh
# Main trace and replays for round 3 (see PREDICTIONS-3.md).
set -e
./build.sh
./workload_python.sh /work/traces/main3_py 1 500
export MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0
f=$(ls -S traces/main3_py.*.bin | head -1)
mkdir -p results/python
for lg in 12 14 16; do for mode in mixed oracle site; do
  ./replay_p$lg trace=$f mode=$mode class=phase sample=0 out=results/python/page${lg}_$mode 2> results/python/page${lg}_$mode.log
done; done
./replay_p12 trace=$f mode=profile class=phase > results/python/profile.txt
echo done
