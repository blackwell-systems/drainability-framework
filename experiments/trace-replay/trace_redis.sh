#!/bin/sh
# Record an allocation trace of redis-server under a peak/trough workload.
# Two cycles of: load phase (SET on a large keyspace with 256-byte values,
# then mixed GET/SET), then delete most keys at random and run a light GET
# load. The surviving keys are the long-lived objects; command and reply
# buffers are short-lived.
set -e
mkdir -p traces
rm -f traces/redis.*
TRACE_OUT=/work/traces/redis LD_PRELOAD=/work/trace_shim.so \
  redis-server --save "" --appendonly no --port 6379 --daemonize no --loglevel warning &
sleep 1
B="redis-benchmark -q -P 16 -c 20"
for cycle in 1 2; do
  $B -n 300000 -r 200000 -d 256 -t set >/dev/null
  $B -n 200000 -r 200000 -d 256 -t set,get >/dev/null
  # delete about 90% of the keyspace (random keys; repeats are no-ops)
  $B -n 460000 -r 200000 del key:__rand_int__ >/dev/null
  $B -n 100000 -r 200000 -t get >/dev/null
  redis-cli dbsize
done
redis-cli shutdown nosave || true
sleep 1
ls -la traces/
