"""Check that retraining reproduces the committed evaluation results.

    CREDITIQ_RESULTS_DIR=/tmp/fresh python backend/train_models.py
    python scripts/check_reproducible.py backend/results /tmp/fresh

Training is seeded and single-threaded, so the numbers should not move. Different
machines can still differ in the last floating-point digits, so numbers are
compared with a small tolerance; strings, counts and structure must match exactly.
The `environment` block (library versions, timestamps) is ignored.
"""

import json
import math
import os
import sys

FILES = ("metrics.json", "policy.json", "fairness.json")
IGNORED_KEYS = {"environment"}
TOLERANCE = 0.005


def differences(committed, fresh, path=""):
    if isinstance(committed, dict) and isinstance(fresh, dict):
        keys = (set(committed) | set(fresh)) - IGNORED_KEYS
        for key in sorted(keys):
            where = f"{path}.{key}" if path else key
            if key not in committed or key not in fresh:
                yield f"{where}: present on one side only"
            else:
                yield from differences(committed[key], fresh[key], where)
    elif isinstance(committed, list) and isinstance(fresh, list):
        if len(committed) != len(fresh):
            yield f"{path}: {len(committed)} items vs {len(fresh)}"
        else:
            for index, (a, b) in enumerate(zip(committed, fresh, strict=True)):
                yield from differences(a, b, f"{path}[{index}]")
    elif isinstance(committed, bool) or isinstance(fresh, bool) or isinstance(committed, str):
        if committed != fresh:
            yield f"{path}: {committed!r} vs {fresh!r}"
    elif isinstance(committed, (int, float)) and isinstance(fresh, (int, float)):
        if isinstance(committed, int) and isinstance(fresh, int):
            if committed != fresh:
                yield f"{path}: {committed} vs {fresh}"
        elif not math.isclose(committed, fresh, rel_tol=TOLERANCE, abs_tol=TOLERANCE):
            yield f"{path}: {committed} vs {fresh}"
    elif committed != fresh:
        yield f"{path}: {committed!r} vs {fresh!r}"


def main(committed_dir, fresh_dir):
    problems = []
    for name in FILES:
        with open(os.path.join(committed_dir, name), encoding="utf-8") as handle:
            committed = json.load(handle)
        with open(os.path.join(fresh_dir, name), encoding="utf-8") as handle:
            fresh = json.load(handle)
        problems += [f"{name} {line}" for line in differences(committed, fresh)]
    if problems:
        print("Retraining did not reproduce the committed results:")
        print("\n".join(f"  {line}" for line in problems[:40]))
        print("If the change is intended, retrain locally and commit the new files in backend/results/.")
        return 1
    print(f"Retraining reproduces the committed results (numbers within {TOLERANCE}).")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
