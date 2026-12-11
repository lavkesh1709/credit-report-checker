"""Generate data/test_cases.json: 20 fake reports with planted errors and an answer key.

Most planted errors are ones the rules are designed to catch. Two "hard" kinds are
added on purpose so the metrics are realistic, not a perfect 100%:
  - wrong_amount: overdue amount is wrong but history is also late, so it looks
    consistent. Rules cannot see this -> a missed error (hurts recall).
  - addon_card: a genuine add-on credit card that looks identical to the main card.
    Not an error, but the duplicate rule flags it -> a false alarm (hurts precision).

Run:  python data/make_test_cases.py
"""

import copy
import json
import random
from pathlib import Path

random.seed(42)
LENDERS = ["XYZ Bank", "LMN Bank", "PQR Finance", "DEF Housing", "STU Bank", "GHI Finance"]
TYPES = ["Personal Loan", "Credit Card", "Home Loan", "Auto Loan", "Consumer Durable Loan"]


def clean_account(idx):
    sanctioned = random.choice([50000, 100000, 200000, 500000, 1500000])
    year = random.randint(2018, 2024)
    return {
        "id": f"A{idx}", "lender": random.choice(LENDERS), "type": random.choice(TYPES),
        "status": "Active", "opened": f"{year}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
        "closed": None, "sanctioned": sanctioned,
        "balance": int(sanctioned * random.uniform(0.1, 0.9)), "overdue": 0,
        "payment_history": ["OK"] * 6,
    }


def plant(report, kind, used):
    """Modify the report to contain one error. Returns the answer-key entry (or None).
    `used` holds account ids already touched, so two plants never hit the same account."""
    accs = report["accounts"]
    acc = random.choice([a for a in accs if a["id"] not in used])
    used.add(acc["id"])
    if kind == "duplicate":
        dup = copy.deepcopy(acc)
        dup["id"] = f"A{len(accs) + 1}"
        accs.append(dup)
        used.add(dup["id"])
        return {"check": "duplicate_account", "account_id": dup["id"]}
    if kind == "closed_active":
        acc["closed"] = "2025-06-30"
        return {"check": "closed_but_active", "account_id": acc["id"]}
    if kind == "closed_balance":
        acc["status"], acc["closed"] = "Closed", "2025-06-30"
        return {"check": "closed_but_active", "account_id": acc["id"]}
    if kind == "overdue_no_late":
        acc["overdue"] = 8000
        return {"check": "overdue_mismatch", "account_id": acc["id"]}
    if kind == "over_sanctioned":
        acc["balance"] = acc["sanctioned"] + 15000
        return {"check": "balance_above_sanctioned", "account_id": acc["id"]}
    if kind == "enquiries":
        report["enquiries"] += [{"date": d, "lender": "Some Lender"} for d in
                                ["2026-09-01", "2026-09-20", "2026-10-10", "2026-11-01"]]
        return {"check": "too_many_enquiries", "account_id": "ENQUIRIES"}
    if kind == "date":
        acc["closed"], acc["status"], acc["balance"] = "2017-01-01", "Closed", 0
        return {"check": "date_error", "account_id": acc["id"]}
    if kind == "wrong_amount":  # hard: real error, rules can't see it
        acc["overdue"], acc["payment_history"][-1] = 95000, "30"
        return {"check": "overdue_mismatch", "account_id": acc["id"]}
    if kind == "addon_card":  # hard: not an error, rules will flag it
        card = clean_account(len(accs) + 1)
        card["type"] = "Credit Card"
        addon = copy.deepcopy(card)
        addon["id"] = f"A{len(accs) + 2}"
        accs += [card, addon]
        used.update({card["id"], addon["id"]})
        return None
    raise ValueError(kind)


EASY = ["duplicate", "closed_active", "closed_balance", "overdue_no_late",
        "over_sanctioned", "enquiries", "date"]

cases = []
for n in range(20):
    report = {"report_date": "2026-12-01", "customer": {"name": f"Test Customer {n}"},
              "accounts": [clean_account(i) for i in range(1, random.randint(4, 7))],
              "enquiries": [{"date": "2026-03-15", "lender": "XYZ Bank"}]}
    if n < 4:
        kinds = []  # clean reports
    elif n < 7:  # one hard case + one easy error each
        kinds = [["wrong_amount", "addon_card", "wrong_amount"][n - 4], EASY[n - 4]]
    else:  # every easy error type appears at least once, some reports get two
        kinds = [EASY[(n - 7) % len(EASY)]]
        if n % 3 == 0:
            kinds.append(random.choice([k for k in EASY if k != kinds[0]]))
    used = set()
    key = [k for k in (plant(report, kind, used) for kind in kinds) if k]
    cases.append({"name": f"case_{n:02d}", "planted": kinds, "report": report, "expected": key})

out = Path(__file__).parent / "test_cases.json"
out.write_text(json.dumps(cases, indent=1))
print(f"Wrote {len(cases)} test cases to {out}")
