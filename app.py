"""Credit Report Checker - Streamlit demo.

Run with:  streamlit run app.py
"""

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from checks import run_all_checks
from masking import mask_report
from summary import CHECK_TITLES, llm_available, llm_summary, template_dispute, template_summary

SAMPLE = Path(__file__).parent / "data" / "sample_report.json"

st.set_page_config(page_title="Credit Report Checker", layout="wide")
st.title("Credit Report Checker")
st.caption("Prototype: flags likely errors in a credit report so an advisor can review it faster. "
           "Uses fake data only.")

# 1. Load the report
source = st.sidebar.radio("Report", ["Use sample report", "Upload JSON"])
if source == "Upload JSON":
    upload = st.sidebar.file_uploader("Credit report (.json)", type="json")
    if upload is None:
        st.info("Upload a report in the same format as data/sample_report.json.")
        st.stop()
    try:
        report = json.load(upload)
    except json.JSONDecodeError as e:
        st.error(f"Could not read that file as JSON: {e}")
        st.stop()
else:
    report = json.loads(SAMPLE.read_text())

# 2. Mask personal data before showing anything
masked = mask_report(report)
cust = masked.get("customer", {})
st.subheader("Customer (masked)")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Name", cust.get("name", "-"))
c2.metric("PAN", cust.get("pan", "-"))
c3.metric("Phone", cust.get("phone", "-"))
c4.metric("Report date", report.get("report_date", "-"))

with st.expander("Accounts in this report"):
    st.dataframe(pd.DataFrame(report.get("accounts", [])), width="stretch")

# 3. Run the checks
issues = run_all_checks(report)
st.subheader("Flagged issues")
h, m, l = (sum(1 for i in issues if i["severity"] == s) for s in ("High", "Medium", "Low"))
k1, k2, k3 = st.columns(3)
k1.metric("High", h)
k2.metric("Medium", m)
k3.metric("Low", l)

if issues:
    table = pd.DataFrame([{
        "Severity": i["severity"],
        "Issue": CHECK_TITLES[i["check"]],
        "Account": i["account_id"],
        "Reason": i["reason"],
        "Evidence (report line)": i["evidence"],
    } for i in issues])
    st.dataframe(table, width="stretch", hide_index=True)
else:
    st.success("No issues found by the automated checks.")

# 4. Summary
st.subheader("Summary for the advisor")
st.text(template_summary(issues))
if issues and llm_available():
    if st.button("Rewrite summary with Claude (sends only masked issue text)"):
        try:
            with st.spinner("Asking Claude..."):
                st.write(llm_summary(issues))
        except Exception as e:  # keep the demo running if the API call fails
            st.warning(f"LLM summary failed, template summary shown above. ({e})")
elif issues:
    st.caption("Optional: set ANTHROPIC_API_KEY and install `anthropic` for an AI-written summary.")

# 5. Draft disputes
if issues:
    st.subheader("Draft dispute letters")
    for n, issue in enumerate(issues, 1):
        with st.expander(f"{n}. {CHECK_TITLES[issue['check']]} - {issue['account_id']}"):
            st.code(template_dispute(issue, report), language=None)

st.warning("Human in the loop: these are automated flags. An advisor must check each one against "
           "the evidence and the customer's documents before anything is sent. No score outcome "
           "is promised.")
