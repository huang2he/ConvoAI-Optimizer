"""Replay a frozen union of cases against the initial parent and final candidate."""

import argparse
from pathlib import Path
from optimizer import digest, need, read
from suite import evaluate
from quick_test import load_cases

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    files = ["baseline.md", "cases.json"]
    lock = read("union.json")
    need(lock == {k: digest(k) for k in files}, "union changed")
    load_cases(Path("cases.json"))
    print(evaluate(dict(mode="compare"), a.profile, a.out, lock))
