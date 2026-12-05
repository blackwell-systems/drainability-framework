#!/bin/sh
# Run the pre-registered grid: 30 runs, one JSON line each, in results/runs.jsonl.
set -eu
cd "$(dirname "$0")"
docker build -q -t drain-slab . >/dev/null
out=results/runs.jsonl
: > "$out"
for rep in 1 2 3; do
  for v in 250 1000 2500 5000 10000 21000; do
    docker run --rm --privileged drain-slab python3 /slabexp.py random "$v" 105000 "$rep" >> "$out"
  done
  for p in packed stride; do
    for v in 1000 5000; do
      docker run --rm --privileged drain-slab python3 /slabexp.py "$p" "$v" 105000 "$rep" >> "$out"
    done
  done
done
wc -l "$out"
