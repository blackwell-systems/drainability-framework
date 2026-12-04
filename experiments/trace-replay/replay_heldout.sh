#!/bin/sh
# Replay the held-out traces as pre-registered (T = 5% of events, samples every
# 200,000 events), plus one declared deviation: SQLite with samples every 2,000
# events, because its trace has only about 217,000 events.
set -e
export MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0
run() {  # trace name T sample
  mkdir -p results/$2
  for lg in 12 14 16; do for mode in mixed oracle site; do
    ./replay_p$lg trace=$1 mode=$mode T=$3 sample=$4 out=results/$2/page${lg}_$mode 2> results/$2/page${lg}_$mode.log
  done; done
}
ev() { echo $(( $(stat -c %s $1) / 32 )); }
S=traces/sqlite.8.bin; G=traces/gcc.11.bin
run $S sqlite $(( $(ev $S) / 20 )) 200000
run $S sqlite_fine $(( $(ev $S) / 20 )) 2000
run $G gcc $(( $(ev $G) / 20 )) 200000
echo done
