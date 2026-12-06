#!/bin/bash
. "$(dirname "$0")/config.sh"
cd "$WORK" || exit 1
M=$(ls ~/Library/Application\ Support/htrmopo/*/catmus-print-fondue-large.mlmodel)
for k in 0 1 2 3; do
 args=(); for p in $(seq 35 97) $(seq 189 228); do [ $((p%4)) -eq $k ] && f=$(printf p%03d $p) && args+=(-i img/$f.jpeg alto/$f.xml); done
 nohup ~/.venvs/kraken/bin/kraken -a "${args[@]}" segment -bl ocr -m "$M" > logs/b1-kraken-$k.log 2>&1 &
done
wait; date +%s > logs/b1-kraken.done
