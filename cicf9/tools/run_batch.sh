#!/bin/bash
# Low-memory, resumable CICF 9 batch driver: ONE page, ONE process at a time.
# Usage: tools/run_batch.sh [pages...]   (default: batch 1 = p035-097, p189-228)
# Images are already single JPEGs in img/ (one per PDF page; no PDF rasterizing).
. "$(dirname "$0")/config.sh"
cd "$WORK" || exit 1
LOCK=logs/run_batch.lock
[ -e "$LOCK" ] && kill -0 "$(cat $LOCK)" 2>/dev/null && { echo "already running"; exit 1; }
echo $$ > "$LOCK"; trap 'rm -f "$LOCK"' EXIT
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 PYTORCH_ENABLE_MPS_FALLBACK=1
K=~/.venvs/kraken/bin; M=$(ls ~/Library/Application\ Support/htrmopo/*/catmus-print-fondue-large.mlmodel | head -1)
MINFREE=${MINFREE:-35}   # pause when system free memory % is below this
pages=("$@"); [ ${#pages[@]} -eq 0 ] && pages=($(seq 35 97) $(seq 189 228))
waitmem(){ while :; do local fr; fr=$(memory_pressure | awk -F': ' '/free percentage/{print $2+0}'); [ "${fr:-0}" -ge $MINFREE ] && return; echo "$(date +%T) free ${fr}% < ${MINFREE}%, pausing 60s"; sleep 60; done; }
valid(){ [ -s "$1" ] && $K/python -c "import sys,xml.etree.ElementTree as E;sys.exit(0 if len(E.parse('$1').findall('.//{*}TextLine'))>20 else 1)" 2>/dev/null; }
for p in "${pages[@]}"; do
  f=$(printf p%03d $p)
  if ! valid alto/$f.xml; then
    waitmem; rm -f alto/$f.xml.part
    /usr/bin/time -l $K/kraken -d cpu -i img/$f.jpeg alto/$f.xml.part -a segment -bl ocr -m "$M" >> logs/run-$f.log 2>&1
    valid alto/$f.xml.part && mv alto/$f.xml.part alto/$f.xml || { echo "$f kraken FAILED"; rm -f alto/$f.xml.part; continue; }
  fi
  [ -s tess/$f.json ] || { waitmem; /usr/bin/time -l $K/python tools/tess_halves.py num $p >> logs/run-$f.log 2>&1; rm -f tmp/t${f#p}[LR].png; }
  echo "$(date +%T) $f done"
done
$K/python tools/alto2lines.py >> logs/run_batch.log 2>&1
echo "batch pages done; next: b1_parse / build"
