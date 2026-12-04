#!/bin/sh
# Diagnostic (not pre-registered): same configuration as run_diag.sh, but at the
# trough pause flush thread caches and/or purge dirty pages explicitly.
set -e
./build.sh
COMMON="L=600 N=1600 phase=400 peak_objs=16384 trough_objs=64 ll_phase=peak sample=50"
for act in purge both; do
  R=results/diag/r2_64k_$act
  rm -rf $R && mkdir -p $R
  for p in 0.1 0.25 1.0; do for mode in mixed isolated; do for s in 1 2; do
    f=$R/page16_${mode}_p${p}_s${s}
    MALLOC_CONF=background_thread:true ./drain_bench_p16 mode=$mode p=$p seed=$s threads=2 tcache=on \
      dist=exp pause_action=$act sizes=64,128,256,512 ll_sizes=64,128,256,512 $COMMON > $f.csv 2> $f.log
  done; done; done
done
echo done
