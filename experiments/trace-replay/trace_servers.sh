#!/bin/sh
# Main traces for round 2 (see PREDICTIONS-2.md).
set -e
./build.sh
./workload_redis_conn.sh /work/traces/main_redisconn
./workload_nginx.sh /work/traces/main_nginx
ls -laS /work/traces/ | grep main_
