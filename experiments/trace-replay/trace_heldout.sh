#!/bin/sh
# Trace the held-out programs (see PREDICTIONS.md).
set -e
mkdir -p traces
rm -f traces/sqlite.* traces/gcc.* /tmp/speedtest.db
TRACE_OUT=/work/traces/sqlite LD_PRELOAD=/work/trace_shim.so speedtest1 --size 50 /tmp/speedtest.db > traces/sqlite.stdout
cp /src/sqlite/sqlite-amalgamation-3460100/sqlite3.c /tmp/sqlite3.c
cd /tmp && TRACE_OUT=/work/traces/gcc LD_PRELOAD=/work/trace_shim.so gcc -O2 -c sqlite3.c -o /tmp/sqlite3.o
ls -laS /work/traces/ | head -12
