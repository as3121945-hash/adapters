#!/bin/bash
# Usage: run_replicated.sh <task list> <containers> <reps>
# Starts <containers> containers at once (1 CPU each). Every container grades every listed
# reference <reps> times, so each task gets <containers> x <reps> gradings under that load.
set -u
LIST=$1; K=$2; R=$3
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=/tmp/out; mkdir -p "$OUT"; rm -f "$OUT"/results-*
cp "$LIST" "$OUT/tasks.txt"
{ echo "start $(date -u '+%Y-%m-%d %H:%M:%S') UTC"; echo "containers $K reps $R tasks $(wc -l < "$LIST") (every container grades every task)"; uname -m; nproc; lscpu | grep 'Model name'; cat /proc/loadavg; } > "$OUT/conditions.txt"
for s in $(seq 0 $((K - 1))); do
  docker run --rm --network none --cpus 1 --memory 2g \
    -v /tmp/ds:/ds:ro -v "$HERE":/ci:ro -v "$OUT":/out \
    hardsecbench-env:ci bash /ci/grade_loop.sh /out/tasks.txt "$R" "/out/results-$s.txt" &
done
wait
{ echo "end $(date -u '+%Y-%m-%d %H:%M:%S') UTC"; cat /proc/loadavg; } >> "$OUT/conditions.txt"
cat "$OUT"/results-*.txt | awk '{n[$1]++; if ($3 == "pass") p[$1]++; else f[$1] = f[$1] " " $5} END {for (t in n) printf "%s\t%d/%d\t%s\n", t, p[t], n[t], f[t]}' | sort > "$OUT/summary.tsv"
cat "$OUT/conditions.txt"; cat "$OUT/summary.tsv"
