#!/bin/sh
# Replay the round 2 main traces (T = 5% of events, automatic sampling plus markers).
set -e
export MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0
ev() { echo $(( $(stat -c %s $1) / 32 )); }
for pair in "traces/main_redisconn.29.bin redisconn" "traces/main_nginx.56.bin nginx"; do
  set -- $pair
  mkdir -p results/$2
  for lg in 12 14 16; do for mode in mixed oracle site; do
    ./replay_p$lg trace=$1 mode=$mode T=$(( $(ev $1) / 20 )) sample=0 out=results/$2/page${lg}_$mode 2> results/$2/page${lg}_$mode.log
  done; done
done
echo done
