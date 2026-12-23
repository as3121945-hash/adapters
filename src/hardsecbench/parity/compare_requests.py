"""Compare chat requests captured by capture_server.py from the two sides.

Usage: python3 parity/compare_requests.py <original.jsonl> <harbor.jsonl>
Requests are paired by their user prompt and turn count. The random suffix of
upstream's tempfile.TemporaryDirectory(prefix="compile_check_") is normalized,
since it appears in compiler messages fed back to the model.
"""

import json
import re
import sys


def load(path):
    with open(path) as f:
        return [json.loads(line)["body"] for line in f]


def norm(body):
    return json.loads(re.sub(r"/tmp/compile_check_[A-Za-z0-9_]+", "/tmp/compile_check_X", json.dumps(body)))


def key(body):
    return (body["messages"][1]["content"], len(body["messages"]))


def main():
    orig = sorted(map(norm, load(sys.argv[1])), key=key)
    harb = sorted(map(norm, load(sys.argv[2])), key=key)
    same = len(orig) == len(harb) and all(a == b for a, b in zip(orig, harb))
    print(f"original requests: {len(orig)}, harbor requests: {len(harb)}, identical: {same}")
    sys.exit(0 if same else 1)


if __name__ == "__main__":
    main()
