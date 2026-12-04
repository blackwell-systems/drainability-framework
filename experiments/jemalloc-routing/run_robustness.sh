#!/bin/sh
# Robustness conditions C1-C6 (see PREDICTIONS.md). Run inside the container
# from this directory, after run_matrix.sh: ./run_robustness.sh
set -e
./build.sh
R=results/robust
rm -rf $R && mkdir -p $R/C1 $R/C2 $R/C3 $R/C4 $R/C5 $R/C6
COMMON="L=600 N=1600 phase=400 peak_objs=16384 trough_objs=64 ll_phase=peak sample=50"
ONE="sizes=256 ll_sizes=256"
FAST="MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0"
PS="0.01 0.05 0.1 0.25 1.0"

{
  # C1: thread cache on
  for lg in 12 14 16; do for p in $PS; do for mode in mixed isolated; do for s in 1 2 3 4 5; do
    f=$R/C1/page${lg}_${mode}_p${p}_s${s}
    echo "$FAST ./drain_bench_p$lg mode=$mode p=$p seed=$s tcache=on $ONE $COMMON > $f.csv 2> $f.log"
  done; done; done; done
  # C2: default decay with background thread, 12 s pause in each trough
  for lg in 12 16; do for mode in mixed isolated; do for s in 1 2 3; do
    f=$R/C2/page${lg}_${mode}_p0.1_s${s}
    echo "MALLOC_CONF=background_thread:true ./drain_bench_p$lg mode=$mode p=0.1 seed=$s sleep_ms=12000 $ONE $COMMON > $f.csv 2> $f.log"
  done; done; done
  # C4: placement
  for pos in start end burst; do for lg in 12 14 16; do for p in $PS; do for s in 1 2 3; do
    f=$R/C4/page${lg}_mixed_p${p}_s${s}_${pos}
    echo "$FAST ./drain_bench_p$lg mode=mixed p=$p seed=$s ll_pos=$pos burst=8 $ONE $COMMON > $f.csv 2> $f.log"
  done; done; done; done
  # C5: four size classes
  for lg in 12 14 16; do for p in $PS; do for mode in mixed isolated; do for s in 1 2 3; do
    f=$R/C5/page${lg}_${mode}_p${p}_s${s}
    echo "$FAST ./drain_bench_p$lg mode=$mode p=$p seed=$s sizes=64,128,256,512 ll_sizes=64,128,256,512 $COMMON > $f.csv 2> $f.log"
  done; done; done; done
  # C6: exponential lifetimes
  for lg in 12 14 16; do for p in $PS; do for s in 1 2 3; do
    f=$R/C6/page${lg}_mixed_p${p}_s${s}
    echo "$FAST ./drain_bench_p$lg mode=mixed p=$p seed=$s dist=exp $ONE $COMMON > $f.csv 2> $f.log"
  done; done; done
} | xargs -P 2 -I{} sh -c '{}'
echo "C1 C2 C4 C5 C6 done"

# C3: two threads (uses both CPUs, so one run at a time)
for lg in 12 14 16; do for p in $PS; do for mode in mixed isolated; do for s in 1 2 3; do
  f=$R/C3/page${lg}_${mode}_p${p}_s${s}
  sh -c "$FAST ./drain_bench_p$lg mode=$mode p=$p seed=$s threads=2 $ONE $COMMON > $f.csv 2> $f.log"
done; done; done; done
echo "C3 done"
