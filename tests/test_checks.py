import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from checks import run_all_checks  # noqa: E402
from masking import mask_email, mask_phone, mask_pan, mask_text  # noqa: E402


def account(**overrides):
    acc = {"id": "A1", "lender": "XYZ Bank", "type": "Personal Loan", "status": "Active",
           "opened": "2022-03-01", "closed": None, "sanctioned": 200000, "balance": 90000,
           "overdue": 0, "payment_history": ["OK"] * 6}
    acc.update(overrides)
    return acc


def found(report):
    return {(i["check"], i["account_id"]) for i in run_all_checks(report)}


def test_clean_report_has_no_issues():
    assert found({"report_date": "2026-12-01", "accounts": [account()], "enquiries": []}) == set()


def test_sample_report_flags_expected_issues():
    report = json.loads((ROOT / "data" / "sample_report.json").read_text())
    assert found(report) == {
        ("duplicate_account", "A2"),
        ("closed_but_active", "A3"),
        ("overdue_mismatch", "A4"),
        ("closed_but_active", "A6"),
        ("balance_above_sanctioned", "A7"),
        ("too_many_enquiries", "ENQUIRIES"),
    }


def test_issues_sorted_high_first():
    report = json.loads((ROOT / "data" / "sample_report.json").read_text())
    ranks = [{"High": 3, "Medium": 2, "Low": 1}[i["severity"]] for i in run_all_checks(report)]
    assert ranks == sorted(ranks, reverse=True)


def test_late_latest_month_with_zero_overdue():
    r = {"accounts": [account(payment_history=["OK"] * 5 + ["30"])], "enquiries": []}
    assert ("overdue_mismatch", "A1") in found(r)


def test_old_late_payment_with_zero_overdue_is_fine():
    r = {"accounts": [account(payment_history=["30"] + ["OK"] * 5)], "enquiries": []}
    assert found(r) == set()


def test_date_errors():
    r = {"report_date": "2026-12-01", "accounts": [
        account(id="A1", status="Closed", balance=0, closed="2020-01-01"),
        account(id="A2", opened="2027-05-01")], "enquiries": []}
    assert found(r) == {("date_error", "A1"), ("date_error", "A2")}


def test_three_enquiries_is_ok_four_is_flagged():
    dates = ["2026-09-01", "2026-09-20", "2026-10-10"]
    r = {"accounts": [], "enquiries": [{"date": d, "lender": "X"} for d in dates]}
    assert found(r) == set()
    r["enquiries"].append({"date": "2026-11-01", "lender": "X"})
    assert found(r) == {("too_many_enquiries", "ENQUIRIES")}


def test_masking():
    assert mask_pan("ABCDE1234F") == "ABCDE****F"
    assert mask_phone("9876543210") == "******3210"
    assert mask_email("ravi.kumar@example.com") == "r***@example.com"
    text = mask_text("PAN ABCDE1234F, call +91 9876543210, mail ravi@example.com")
    assert "1234" not in text and "987654" not in text and "ravi@" not in text
