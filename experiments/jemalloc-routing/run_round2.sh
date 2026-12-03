#!/bin/sh
# Round 2 (see PREDICTIONS-2.md). Run inside the container from this directory.
set -e
./build.sh
R=results/round2
rm -rf $R && mkdir -p $R/R1 $R/R2
COMMON="L=600 N=1600 phase=400 peak_objs=16384 trough_objs=64 ll_phase=peak sample=50"
# R1: bursts of new sizes, two runs at a time
for lg in 12 14 16; do for B in 4 16 32; do for p in 0.25 0.5 1.0; do for s in 1 2 3; do
  f=$R/R1/page${lg}_mixed_p${p}_s${s}_B${B}
  echo "MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0 ./drain_bench_p$lg mode=mixed p=$p seed=$s ll_pos=burst burst=$B sizes=256 ll_sizes=256 $COMMON > $f.csv 2> $f.log"
done; done; done; done | xargs -P 2 -I{} sh -c '{}'
echo "R1 done"
# R2: everything realistic at once (2 threads, so one run at a time)
for lg in 12 16; do for p in 0.1 0.25 1.0; do for mode in mixed isolated; do for s in 1 2 3; do
  f=$R/R2/page${lg}_${mode}_p${p}_s${s}
  MALLOC_CONF=background_thread:true ./drain_bench_p$lg mode=$mode p=$p seed=$s threads=2 tcache=on \
    dist=exp sleep_ms=12000 sizes=64,128,256,512 ll_sizes=64,128,256,512 $COMMON > $f.csv 2> $f.log
done; done; done; done
echo "R2 done"
