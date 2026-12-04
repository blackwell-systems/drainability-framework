#!/bin/sh
# Baseline sweep (condition C0): page size x violation probability x routing x seed.
# Run inside the container from this directory: ./run_matrix.sh
set -e
./build.sh
OUT=results/raw
rm -rf $OUT && mkdir -p $OUT
COMMON="L=600 N=1600 phase=400 peak_objs=16384 trough_objs=64 sizes=256 ll_sizes=256 ll_phase=peak sample=50"
for lg in 12 14 16; do
  for p in 0 0.01 0.025 0.05 0.1 0.25 0.5 1.0; do
    for mode in mixed isolated; do
      for seed in 1 2 3 4 5; do
        f=$OUT/page${lg}_${mode}_p${p}_s${seed}
        echo "MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0 ./drain_bench_p$lg mode=$mode p=$p seed=$seed $COMMON > $f.csv 2> $f.log"
      done
    done
  done
done | xargs -P 2 -I{} sh -c '{}'
echo "C0 done"
