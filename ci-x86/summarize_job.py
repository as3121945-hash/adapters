"""Print the outcome of a Harbor oracle job folder."""
import collections
import glob
import json
import sys

root = sys.argv[1]
results = glob.glob(root + "/*/*/result.json")
counts = collections.Counter()
bad = []
for f in results:
    r = json.load(open(f))
    if r.get("exception_info"):
        counts["exception"] += 1
        bad.append((r.get("task_name"), "exception", r["exception_info"].get("exception_type")))
        continue
    rw = (r.get("verifier_result") or {}).get("rewards") or {}
    counts[f"reward {rw.get('reward')}"] += 1
    if rw.get("reward") != 1.0:
        bad.append((r.get("task_name"), rw))
print("trials:", len(results), dict(counts))
for b in bad:
    print("NOT PASSED:", b)
