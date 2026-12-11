# Credit Report Checker

A small prototype that helps a credit advisor read a customer's credit report faster.
It flags likely errors, shows the exact line behind each flag, and drafts a dispute letter.
**The advisor makes every final decision.**

**▶ Live demo: https://lavkesh1709.github.io/credit-report-checker/**
(Loads instantly and runs fully in your browser. Nothing you upload leaves your computer.)

> All data in this repo is fake. Never upload a real person's credit report.

## The problem

Advisors read long bureau reports (CIBIL, Experian, Equifax, CRIF) line by line to find
errors: a closed loan still shown as open, a wrong overdue amount, a duplicate account.
These errors hurt the customer's score, and finding them by hand is slow.

## How it works

```
report (JSON) -> mask PAN/phone/email -> 6 rule-based checks -> issues ranked by severity
                                                              -> evidence line for each issue
                                                              -> draft dispute letter (template)
                                                              -> optional AI summary (Claude)
```

| Check | What it flags | Severity |
|---|---|---|
| Duplicate account | Same lender, type, open date and amount | High |
| Closed but active | Closed date set but status Active, or status Closed with balance > 0 | High |
| Overdue mismatch | Overdue > 0 with no late payments, or latest month late with overdue 0 | High / Medium |
| Balance above sanctioned | Balance higher than the sanctioned amount | Medium |
| Too many enquiries | 4 or more hard enquiries within 90 days | Medium |
| Date error | Closed before opened, or opened after the report date | Low |

## Two ways to run it

- **Live demo (`index.html` + `checks.js`):** a lightweight JavaScript version of the same checks,
  hosted on GitHub Pages so it opens in under a second. `tests/test_js_parity.py` checks that it
  gives exactly the same results as the Python code on all 21 reports.
- **Streamlit app (`app.py`):** the Python version, with the optional AI summary. Run it locally:

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run app.py
```

Pick the sample report in the sidebar, or upload your own JSON in the same format as
`data/sample_report.json`.

The AI summary is optional. It appears only if `ANTHROPIC_API_KEY` is set.
Everything else works offline.

## Does it work? (evaluation)

`data/test_cases.json` has 20 fake reports with planted errors and an answer key
(4 clean, 16 with errors). Regenerate them with `python data/make_test_cases.py`.

```bash
python evaluate.py
pytest -q
```

| Check | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| balance_above_sanctioned | 3 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| closed_but_active | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| date_error | 1 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| duplicate_account | 3 | 1 | 0 | 0.75 | 1.00 | 0.86 |
| overdue_mismatch | 3 | 0 | 2 | 1.00 | 0.60 | 0.75 |
| too_many_enquiries | 3 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| **Overall** | **20** | **1** | **2** | **0.95** | **0.91** | **0.93** |

**Why precision/recall and not accuracy?** Real errors are rare compared with normal
entries, so a checker that flags nothing would still look "accurate". This is the same
class-imbalance problem as in credit card fraud detection, so I track precision, recall
and F1.

**Where it fails (on purpose):** the test set includes two kinds of hard cases.
- *Wrong overdue amount* where the history is also late, so the entry looks consistent.
  The rules can't see this, which causes the 2 misses.
- A genuine *add-on credit card* that looks identical to the main card. The duplicate rule
  flags it, which causes the 1 false alarm.

This is why every flag goes to a human with its evidence line, and is never auto-disputed.

## Privacy choices

- PAN, phone and email are masked before display (`ABCDE****F`, `******3210`).
- The optional LLM call sends **only the flagged issue text**, never the customer's
  identifiers, and runs it through a masking filter first.
- Nothing is stored: reports stay in memory for the session.
- Fake data only in this repo.
- In production, you would also need explicit customer consent, encryption, role-based
  access, audit logs, deletion after the case closes, and DPDP Act compliance.

## Limitations

- Rule-based only. It can't judge cases that need documents, such as "this account isn't mine".
- The input is clean JSON. Real reports are PDFs and would need an extraction step,
  checked with arithmetic (do the totals add up?).
- The test set is small and synthetic.

## Files

```
index.html, checks.js  live demo (JavaScript port of the checks, for GitHub Pages)
app.py                 Streamlit UI
checks.py              the 6 rule-based checks
masking.py             PAN / phone / email masking
summary.py             summary + dispute templates, optional Claude summary
evaluate.py            precision / recall / F1 on the test set
data/sample_report.json
data/test_cases.json   20 reports with planted errors + answer key
data/make_test_cases.py
tests/test_checks.py
tests/test_js_parity.py  JavaScript and Python give identical results
```
