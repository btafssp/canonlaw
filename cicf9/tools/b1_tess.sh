#!/bin/bash
. "$(dirname "$0")/config.sh"
cd "$WORK" || exit 1
for k in 0 1 2; do
 ps=(); for p in $(seq 35 96) $(seq 191 228); do [ $((p%3)) -eq $k ] && ps+=($p); done
 ~/.venvs/kraken/bin/python tools/tess_halves.py num "${ps[@]}" > logs/b1-tess-$k.log 2>&1 &
done; wait; date +%s > logs/b1-tess.done
