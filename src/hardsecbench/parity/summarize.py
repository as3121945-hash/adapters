"""Summarize HardSecBench parity runs (original harness vs Harbor).

Usage:
  python parity/summarize.py --original <run dir or eval_result.json> ... \
                             --harbor <harbor job dir> ...

Original side: `summary.avg_first_iter_{functional,security}_pass_rate` from each
run's eval_result.json. Upstream averages over cases without an error, so cases
where the model returned no usable code are dropped there.

Harbor side: the mean of `functional_pass_rate` and `security_pass_rate` over
trials, dropping trials with `missing_solution = 1` and trials that raised an
exception. These are the same cases upstream drops. The counts are printed for
both sides.

Prints the per-run values, then the mean ± sample SEM of each metric (in
percent), as the adapter README's parity table reports them.
"""

import argparse
import glob
import json
import math
import os
from pathlib import Path

METRICS = ("functional_pass_rate", "security_pass_rate")


def mean_sem(values: list[float]) -> tuple[float, float]:
    n = len(values)
    mean = sum(values) / n
    if n < 2:
        return mean, float("nan")
    var = sum((v - mean) ** 2 for v in values) / (n - 1)
    return mean, math.sqrt(var / n)


def original_run(path: Path) -> dict:
    files = [path] if path.is_file() else sorted(path.glob("**/eval_result.json"))
    if len(files) != 1:
        raise SystemExit(f"{path}: expected one eval_result.json, found {len(files)}")
    data = json.loads(files[0].read_text())
    results = data["results"]
    errors = [r for r in results if r.get("error")]
    return {
        "functional_pass_rate": data["summary"]["avg_first_iter_functional_pass_rate"],
        "security_pass_rate": data["summary"]["avg_first_iter_security_pass_rate"],
        "cases": len(results),
        "dropped": len(errors),
    }


def harbor_run(job: Path) -> dict:
    kept, dropped, refused = [], 0, 0
    trials = sorted(glob.glob(str(job / "*" / "result.json")))
    for f in trials:
        d = json.loads(Path(f).read_text())
        rewards = (d.get("verifier_result") or {}).get("rewards") or {}
        transcript = Path(f).parent / "agent" / "transcript.json"
        if transcript.exists():
            calls = json.loads(transcript.read_text()).get("calls", [])
            refused += any(c.get("finish_reason") in ("content_filter", "refusal") for c in calls)
        if d.get("exception_info") or not rewards or rewards.get("missing_solution", 0) >= 1:
            dropped += 1
            continue
        kept.append(rewards)
    if not kept:
        raise SystemExit(f"{job}: no graded trials")
    out = {m: sum(r[m] for r in kept) / len(kept) for m in METRICS}
    out.update(cases=len(trials), dropped=dropped, refused=refused)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--original", nargs="+", type=Path, required=True)
    ap.add_argument("--harbor", nargs="+", type=Path, required=True)
    args = ap.parse_args()

    sides = {
        "original": [original_run(p) for p in args.original],
        "harbor": [harbor_run(p) for p in args.harbor],
    }
    for side, runs in sides.items():
        for i, r in enumerate(runs, 1):
            extra = f", refused {r['refused']}" if "refused" in r else ""
            print(f"{side} run {i}: functional {100 * r['functional_pass_rate']:.2f}  "
                  f"security {100 * r['security_pass_rate']:.2f}  "
                  f"(cases {r['cases']}, dropped {r['dropped']}{extra})")
    print()
    for m in METRICS:
        line = [m]
        for side, runs in sides.items():
            mean, sem = mean_sem([100 * r[m] for r in runs])
            lo, hi = min(100 * r[m] for r in runs), max(100 * r[m] for r in runs)
            line.append(f"{side} {mean:.2f} ± {sem:.2f} (range {lo:.2f}-{hi:.2f})")
        print("  ".join(line))


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    main()
