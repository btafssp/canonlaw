#!/bin/bash
# Adaptive Kraken pool (cap 2, 1 after 11:20), memory-gated; then Tesseract digits one at a time.
. "$(dirname "$0")/config.sh"
cd "$WORK" || exit 1
LOCK=logs/run_batch.lock
[ -e "$LOCK" ] && kill -0 "$(cat $LOCK)" 2>/dev/null && { echo "already running"; exit 1; }
echo $$ > "$LOCK"; trap 'rm -f "$LOCK"' EXIT
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
K=~/.venvs/kraken/bin; M=$(ls ~/Library/Application\ Support/htrmopo/*/catmus-print-fondue-large.mlmodel | head -1)
free(){ memory_pressure | awk -F': ' '/free percentage/{print $2+0}'; }
valid(){ [ -s "$1" ] && $K/python -c "import sys,xml.etree.ElementTree as E;sys.exit(0 if len(E.parse('$1').findall('.//{*}TextLine'))>20 else 1)" 2>/dev/null; }
todo=(); for p in $(seq 35 97) $(seq 189 228); do f=$(printf p%03d $p); valid alto/$f.xml || todo+=($f); done
echo "$(date +%T) kraken todo: ${#todo[@]}"
pids=(); stopped=""; minfree=100; peak=0; i=0
work(){ f=$1; rm -f alto/$f.xml.part; $K/kraken -d cpu -i img/$f.jpeg alto/$f.xml.part -a segment -bl ocr -m "$M" >> logs/run-$f.log 2>&1
  valid alto/$f.xml.part && mv alto/$f.xml.part alto/$f.xml && echo "$(date +%T) $f done" || { echo "$f kraken FAILED"; rm -f alto/$f.xml.part; }; }
while [ $i -lt ${#todo[@]} ] || [ ${#pids[@]} -gt 0 ]; do
  live=(); for p in "${pids[@]}"; do kill -0 $p 2>/dev/null && live+=($p); done; pids=("${live[@]}")
  fr=$(free); [ $fr -lt $minfree ] && minfree=$fr
  rss=$(ps -axo rss=,command= | awk '/kraken -d cpu/ && !/awk/{s+=$1} END{print int(s/1024)}'); [ $rss -gt $peak ] && peak=$rss
  cap=2; [ $(date +%H%M) -ge 1120 ] && cap=1
  if [ $fr -lt 20 ] && [ -z "$stopped" ] && [ ${#pids[@]} -gt 1 ]; then stopped=${pids[${#pids[@]}-1]}; pkill -STOP -P $stopped; echo "$(date +%T) free $fr% SIGSTOP $stopped"; fi
  if [ -n "$stopped" ] && { [ $fr -gt 35 ] || [ ${#pids[@]} -le 1 ]; }; then pkill -CONT -P $stopped; echo "$(date +%T) free $fr% SIGCONT $stopped"; stopped=""; fi
  # drop to 1 worker after 11:20: newest finishes; just don't start more
  if [ $i -lt ${#todo[@]} ] && [ $fr -ge 50 ] && [ ${#pids[@]} -lt $cap ] && [ -z "$stopped" ]; then
    work ${todo[$i]} & pids+=($!); i=$((i+1)); echo "$(date +%T) start ${todo[$((i-1))]} workers=${#pids[@]} free=$fr% rssMB=$rss"; sleep 20; continue; fi
  sleep 5
done
echo "$(date +%T) KRAKEN DONE minfree=${minfree}% peakRSS_MB=$peak"
for p in $(seq 35 97) $(seq 189 228); do f=$(printf p%03d $p); [ -s tess/$f.json ] || { $K/python tools/tess_halves.py num $p >> logs/run-$f.log 2>&1; rm -f tmp/t${f#p}[LR].png; echo "$f tess"; }; done
$K/python tools/alto2lines.py >> logs/run_batch.log 2>&1
echo "ALL DONE $(date +%T)"
