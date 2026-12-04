#!/bin/sh
# Python "parse big, keep small" workload under the tracer.
# Usage: workload_python.sh TRACE_PREFIX [BATCHES] [BATCH_SIZE]
set -e
TRACE_OUT=$1 PYTHONMALLOC=malloc LD_PRELOAD=/work/trace_shim.so python3 /work/parse_keep.py ${2:-10} ${3:-100}
