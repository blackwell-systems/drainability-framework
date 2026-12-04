#!/bin/sh
# Build the tracer and one replayer per jemalloc page size (inside the container).
set -e
gcc -O2 -fPIC -shared -o trace_shim.so trace_shim.c -ldl -lpthread
for lg in 12 14 16; do
  gcc -O2 -Wall -Wextra -o replay_p$lg replay.c -I/opt/je$lg/include -L/opt/je$lg/lib -Wl,-rpath,/opt/je$lg/lib -ljemalloc
done
