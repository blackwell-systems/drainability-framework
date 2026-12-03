#!/bin/sh
# All mimalloc runs. Run inside the container from this directory: ./run.sh
set -e
./build.sh
R=results/raw
rm -rf $R && mkdir -p $R
COMMON="L=600 N=1600 phase=400 peak_objs=16384 trough_objs=64 size=256 ll_phase=peak sample=50"
export MIMALLOC_PURGE_DELAY=0
{
  for p in 0 0.01 0.025 0.05 0.1 0.25 0.5 1.0; do for mode in mixed isolated; do for s in 1 2 3 4 5; do
    echo "./mi_bench mode=$mode p=$p seed=$s $COMMON > $R/random_${mode}_p${p}_s${s}.csv 2> $R/random_${mode}_p${p}_s${s}.log"
  done; done; done
  for p in 0.01 0.05 0.1 0.25 1.0; do for s in 1 2 3; do
    echo "./mi_bench mode=mixed p=$p seed=$s dist=exp $COMMON > $R/exp_mixed_p${p}_s${s}.csv 2> $R/exp_mixed_p${p}_s${s}.log"
    for pos in start end; do
      echo "./mi_bench mode=mixed p=$p seed=$s ll_pos=$pos $COMMON > $R/${pos}_mixed_p${p}_s${s}.csv 2> $R/${pos}_mixed_p${p}_s${s}.log"
    done
  done; done
} | xargs -P 2 -I{} sh -c '{}'
echo done
