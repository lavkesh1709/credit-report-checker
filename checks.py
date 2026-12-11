"""Rule-based checks that flag likely errors in a credit report.

Every check returns a list of issues. An issue is a dict with:
    check       short name of the rule that fired
    account_id  the account (or "ENQUIRIES") the issue is about
    reason      plain-language explanation for the advisor
    severity    "High", "Medium" or "Low" (rough impact on the score)
    evidence    the exact report line that triggered the flag
"""

from datetime import date, timedelta
import json

SEVERITY_RANK = {"High": 3, "Medium": 2, "Low": 1}
LATE_CODES = {"30", "60", "90", "SUB", "DBT", "LSS"}  # anything other than "OK" in history
ENQUIRY_WINDOW_DAYS = 90
ENQUIRY_LIMIT = 4


def _parse(d):
    return date.fromisoformat(d) if d else None


def _evidence(account):
    """One-line copy of the account row, so the advisor can verify the flag quickly."""
    keys = ["id", "lender", "type", "status", "opened", "closed",
            "sanctioned", "balance", "overdue", "payment_history"]
    return json.dumps({k: account.get(k) for k in keys})


def _issue(check, account_id, reason, severity, evidence):
    return {"check": check, "account_id": account_id, "reason": reason,
            "severity": severity, "evidence": evidence}


def check_duplicates(report):
    issues, seen = [], {}
    for acc in report.get("accounts", []):
        key = (acc["lender"].strip().lower(), acc["type"].strip().lower(),
               acc["opened"], acc["sanctioned"])
        if key in seen:
            issues.append(_issue(
                "duplicate_account", acc["id"],
                f"Looks like a duplicate of account {seen[key]}: same lender, type, "
                f"open date and amount. Duplicates inflate total debt.",
                "High", _evidence(acc)))
        else:
            seen[key] = acc["id"]
    return issues


def check_closed_but_active(report):
    issues = []
    for acc in report.get("accounts", []):
        status = acc["status"].strip().lower()
        if acc.get("closed") and status == "active":
            issues.append(_issue(
                "closed_but_active", acc["id"],
                f"Has a closed date ({acc['closed']}) but status is still Active.",
                "High", _evidence(acc)))
        elif status == "closed" and acc.get("balance", 0) > 0:
            issues.append(_issue(
                "closed_but_active", acc["id"],
                f"Marked Closed but still shows an outstanding balance of {acc['balance']}.",
                "High", _evidence(acc)))
    return issues


def check_overdue_mismatch(report):
    issues = []
    for acc in report.get("accounts", []):
        history = acc.get("payment_history", [])
        has_late = any(h in LATE_CODES for h in history)
        overdue = acc.get("overdue", 0)
        if overdue > 0 and not has_late:
            issues.append(_issue(
                "overdue_mismatch", acc["id"],
                f"Shows overdue of {overdue} but payment history has no late payments.",
                "High", _evidence(acc)))
        elif history and history[-1] in LATE_CODES and overdue == 0:
            issues.append(_issue(
                "overdue_mismatch", acc["id"],
                f"Latest month is marked late ({history[-1]} days) but overdue amount is 0.",
                "Medium", _evidence(acc)))
    return issues


def check_balance_above_sanctioned(report):
    issues = []
    for acc in report.get("accounts", []):
        if acc.get("balance", 0) > acc.get("sanctioned", 0) > 0:
            issues.append(_issue(
                "balance_above_sanctioned", acc["id"],
                f"Balance {acc['balance']} is higher than the sanctioned amount "
                f"{acc['sanctioned']}.",
                "Medium", _evidence(acc)))
    return issues


def check_enquiries(report):
    dates = sorted(_parse(e["date"]) for e in report.get("enquiries", []))
    window = timedelta(days=ENQUIRY_WINDOW_DAYS)
    best = []
    for i, start in enumerate(dates):
        in_window = [d for d in dates[i:] if d - start <= window]
        if len(in_window) > len(best):
            best = in_window
    if len(best) >= ENQUIRY_LIMIT:
        return [_issue(
            "too_many_enquiries", "ENQUIRIES",
            f"{len(best)} hard enquiries between {best[0]} and {best[-1]} "
            f"(limit {ENQUIRY_LIMIT} in {ENQUIRY_WINDOW_DAYS} days). Check the customer "
            f"actually applied for each one.",
            "Medium", json.dumps(report["enquiries"]))]
    return []


def check_dates(report):
    issues = []
    report_date = _parse(report.get("report_date")) or date.today()
    for acc in report.get("accounts", []):
        opened, closed = _parse(acc.get("opened")), _parse(acc.get("closed"))
        if opened and closed and closed < opened:
            issues.append(_issue(
                "date_error", acc["id"],
                f"Closed date {closed} is before opened date {opened}.",
                "Low", _evidence(acc)))
        elif opened and opened > report_date:
            issues.append(_issue(
                "date_error", acc["id"],
                f"Opened date {opened} is after the report date {report_date}.",
                "Low", _evidence(acc)))
    return issues


ALL_CHECKS = [check_duplicates, check_closed_but_active, check_overdue_mismatch,
              check_balance_above_sanctioned, check_enquiries, check_dates]


def run_all_checks(report):
    """Run every check and return issues sorted by severity (High first)."""
    issues = [issue for check in ALL_CHECKS for issue in check(report)]
    return sorted(issues, key=lambda i: -SEVERITY_RANK[i["severity"]])
