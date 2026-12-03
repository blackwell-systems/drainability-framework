#!/bin/sh
# Build one drain_bench binary per jemalloc page size (run inside the container).
set -e
for lg in 12 14 16; do
  gcc -O2 -Wall -Wextra -o drain_bench_p$lg drain_bench.c \
      -I/opt/je$lg/include -L/opt/je$lg/lib -Wl,-rpath,/opt/je$lg/lib -ljemalloc -lm
done
