#!/bin/sh
# Redis with long-lived client connections opened during peak traffic.
# Usage: workload_redis_conn.sh TRACE_PREFIX
# Phase markers: 1 peak 1, 2 trough 1, 3 after 1, 4 peak 2, 5 trough 2, 6 after 2.
# During each peak, 2,000 client connections open gradually while 50 clients run
# GET traffic; they stay open through the trough (light traffic) and close after it.
set -e
PRE=$1
TRACE_OUT=$PRE LD_PRELOAD=/work/trace_shim.so \
  redis-server --save "" --appendonly no --port 6379 --daemonize no --loglevel warning --maxclients 20000 &
PID=$!
sleep 1
redis-benchmark -q -n 100000 -r 100000 -d 128 -t set >/dev/null     # preload (phase 0)
for cycle in 1 2; do
  python3 /work/mark.py $PID                                        # peak
  redis-benchmark -q -c 50 -P 8 -n 1500000 -r 100000 -t get >/dev/null &
  BP=$!
  python3 /work/idle_clients.py redis 6379 2000 4 14 &
  IP=$!
  wait $BP
  python3 /work/mark.py $PID                                        # trough
  redis-benchmark -q -c 2 -n 20000 -r 100000 -t get >/dev/null
  wait $IP                                                          # idle clients close at 14 s
  python3 /work/mark.py $PID                                        # after
  redis-benchmark -q -c 2 -n 20000 -r 100000 -t get >/dev/null
done
redis-cli shutdown nosave >/dev/null 2>&1 || true
sleep 1
