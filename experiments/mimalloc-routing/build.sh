#!/bin/sh
set -e
gcc -O2 -Wall -Wextra -o mi_bench mi_bench.c -lmimalloc -lm
