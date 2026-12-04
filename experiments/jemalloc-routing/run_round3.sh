#!/bin/sh
# Round 3 (see PREDICTIONS-3.md). Run inside the container from this directory.
set -e
./build.sh
R=results/round3
rm -rf $R && mkdir -p $R
COMMON="L=600 N=1600 phase=400 peak_objs=16384 trough_objs=64 ll_phase=peak sample=50"
for lg in 12 14 16; do for p in 0.1 0.25 1.0; do for mode in mixed isolated; do for s in 3 4 5; do
  f=$R/page${lg}_${mode}_p${p}_s${s}
  MALLOC_CONF=background_thread:true ./drain_bench_p$lg mode=$mode p=$p seed=$s threads=2 tcache=on \
    dist=exp pause_action=both sizes=64,128,256,512 ll_sizes=64,128,256,512 $COMMON > $f.csv 2> $f.log
done; done; done; done
echo done
