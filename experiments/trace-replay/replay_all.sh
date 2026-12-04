#!/bin/sh
# Replay one trace under every routing at every page size (inside the container).
# Usage: ./replay_all.sh TRACE NAME T
set -e
TRACE=$1; NAME=$2; T=$3
mkdir -p results/$NAME
export MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0
for lg in 12 14 16; do for mode in mixed oracle site; do
  ./replay_p$lg trace=$TRACE mode=$mode T=$T sample=200000 out=results/$NAME/page${lg}_$mode 2> results/$NAME/page${lg}_$mode.log
done; done
