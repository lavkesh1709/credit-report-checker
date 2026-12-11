"""Measure how well the checks find planted errors.

An issue counts as correct when its (check, account_id) matches the answer key.
Errors are rare compared with normal entries, so accuracy would look great even
if we flagged nothing. We report precision, recall and F1 instead.

Run:  python evaluate.py
"""

import json
from collections import defaultdict
from pathlib import Path

from checks import run_all_checks

CASES = Path(__file__).parent / "data" / "test_cases.json"


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f1


def evaluate(cases):
    per_check = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for case in cases:
        expected = {(e["check"], e["account_id"]) for e in case["expected"]}
        found = {(i["check"], i["account_id"]) for i in run_all_checks(case["report"])}
        for check, _ in found & expected:
            per_check[check]["tp"] += 1
        for check, _ in found - expected:
            per_check[check]["fp"] += 1
        for check, _ in expected - found:
            per_check[check]["fn"] += 1
    return per_check


def main():
    cases = json.loads(CASES.read_text())
    per_check = evaluate(cases)
    print(f"Test reports: {len(cases)}\n")
    print(f"{'Check':<26}{'TP':>4}{'FP':>4}{'FN':>4}{'Precision':>11}{'Recall':>8}{'F1':>6}")
    tot = {"tp": 0, "fp": 0, "fn": 0}
    for check in sorted(per_check):
        c = per_check[check]
        for k in tot:
            tot[k] += c[k]
        p, r, f1 = prf(c["tp"], c["fp"], c["fn"])
        print(f"{check:<26}{c['tp']:>4}{c['fp']:>4}{c['fn']:>4}{p:>11.2f}{r:>8.2f}{f1:>6.2f}")
    p, r, f1 = prf(tot["tp"], tot["fp"], tot["fn"])
    print(f"{'OVERALL':<26}{tot['tp']:>4}{tot['fp']:>4}{tot['fn']:>4}{p:>11.2f}{r:>8.2f}{f1:>6.2f}")


if __name__ == "__main__":
    main()
