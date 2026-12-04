#!/bin/sh
# Redis with temporary set operations: SUNION over large sets builds big
# temporary results from many small allocations, interleaved with SETs of new
# keys (long-lived) from other clients. Usage: workload_redis_sets.sh TRACE_PREFIX
# Phase markers: 1 peak, 2 trough, 3 after (keys from this cycle deleted), x2.
set -e
PRE=$1
TRACE_OUT=$PRE LD_PRELOAD=/work/trace_shim.so \
  redis-server --save "" --appendonly no --port 6379 --daemonize no --loglevel warning &
PID=$!
sleep 1
for s in 1 2 3 4; do   # four sets of 5,000 members (phase 0, long-lived)
  redis-benchmark -q -n 5000 -r 1000000 sadd set$s m:__rand_int__ >/dev/null
done
for cycle in 1 2; do
  python3 /work/mark.py $PID
  redis-benchmark -q -c 4 -n 400 sunion set1 set2 set3 set4 >/dev/null &
  A=$!
  redis-benchmark -q -c 4 -n 20000 -r 1000000 -d 64 set c${cycle}:__rand_int__ __rand_int__ >/dev/null
  wait $A
  python3 /work/mark.py $PID
  redis-benchmark -q -c 1 -n 2000 -r 100000 -t get >/dev/null
  redis-cli --scan --pattern "c${cycle}:*" | xargs -n 500 redis-cli del >/dev/null
  python3 /work/mark.py $PID
  redis-benchmark -q -c 1 -n 2000 -r 100000 -t get >/dev/null
done
redis-cli shutdown nosave >/dev/null 2>&1 || true
sleep 1
