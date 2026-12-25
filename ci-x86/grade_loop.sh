#!/bin/bash
# Inside the task image: grade each listed task's reference <reps> times with the task's own tests/test.sh.
# Usage: grade_loop.sh <task list> <reps> <out file>
cd /
for rep in $(seq 1 "$2"); do
  while read -r t; do
    rm -rf /tests /workspace /logs/verifier /tmp/hardsecbench_grade
    mkdir -p /workspace /logs/verifier
    cp -r "/ds/$t/tests" /tests
    (cd /workspace && bash "/ds/$t/solution/solve.sh")
    bash /tests/test.sh > /dev/null 2>&1
    rc=$?
    if grep -q '"reward": 1.0' /logs/verifier/reward.json 2>/dev/null; then
      echo "$t $rep pass rc=$rc" >> "$3"
    else
      failed=$(python3 -c "import json;d=json.load(open('/logs/verifier/grade_details.json'));print(','.join(r['testbench'] for r in d['results'] if not r['passed']))" 2>/dev/null)
      echo "$t $rep fail rc=$rc $failed" >> "$3"
    fi
  done < "$1"
done
