#!/bin/sh
# Huge-page analysis (see HUGEPAGE_PREDICTIONS.md): mixed and oracle replays at 4 KiB pages.
set -e
./build.sh >/dev/null
export MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0
R=results/hugepage
rm -rf $R && mkdir -p $R
ev() { echo $(( $(stat -c %s $1) / 32 )); }
run() {  # name trace classargs sample
  for mode in mixed oracle; do
    ./replay_p12 trace=$2 mode=$mode $3 sample=$4 out=$R/${1}_$mode 2> $R/${1}_$mode.log
  done
}
run redis-deletes traces/redis.30.bin "class=T T=$(( $(ev traces/redis.30.bin) / 20 ))" 0
run sqlite traces/sqlite.8.bin "class=T T=$(( $(ev traces/sqlite.8.bin) / 20 ))" 2000
run gcc traces/gcc.11.bin "class=T T=$(( $(ev traces/gcc.11.bin) / 20 ))" 0
run redis-conn traces/main_redisconn.29.bin class=phase 0
run nginx traces/main_nginx.56.bin class=phase 0
run python-batch traces/main3_py.29.bin class=phase 0
for n in py-compileall.30 py-zipfile.32 git-gc.55 jq.65 redis-lists.66 nginx-large.88; do
  run ${n%.*} traces/survey/$n.bin class=phase 0
done
echo done
