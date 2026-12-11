"""Plain-language summary and draft dispute letters.

Works offline from templates. If the `anthropic` package is installed and
ANTHROPIC_API_KEY is set, Claude can rewrite the summary in friendlier language.
Only the flagged issues are sent to the model, never the customer's name, PAN,
phone or email, and the text goes through mask_text() as a safety net.
"""

import os

from masking import mask_text

CHECK_TITLES = {
    "duplicate_account": "Duplicate account",
    "closed_but_active": "Closed account still reported as open / with balance",
    "overdue_mismatch": "Overdue amount does not match payment history",
    "balance_above_sanctioned": "Balance higher than sanctioned amount",
    "too_many_enquiries": "Too many hard enquiries",
    "date_error": "Date error",
}

DISPUTE_ASKS = {
    "duplicate_account": "remove the duplicate entry and keep only the original account",
    "closed_but_active": "update the account status to Closed with zero balance, as per the closure letter / NOC",
    "overdue_mismatch": "correct the overdue amount to match the actual repayment record",
    "balance_above_sanctioned": "verify and correct the reported outstanding balance",
    "too_many_enquiries": "remove any enquiry I did not authorise",
    "date_error": "correct the account dates",
}


def template_summary(issues):
    if not issues:
        return "No issues found by the automated checks. An advisor should still review the report."
    counts = {s: sum(1 for i in issues if i["severity"] == s) for s in ("High", "Medium", "Low")}
    lines = [f"Found {len(issues)} possible issue(s): "
             f"{counts['High']} high, {counts['Medium']} medium, {counts['Low']} low."]
    for n, i in enumerate(issues, 1):
        lines.append(f"{n}. [{i['severity']}] {CHECK_TITLES[i['check']]} "
                     f"({i['account_id']}): {i['reason']}")
    lines.append("These are flags, not conclusions. Verify each against the evidence before disputing.")
    return "\n".join(lines)


def template_dispute(issue, report):
    acc = next((a for a in report.get("accounts", []) if a["id"] == issue["account_id"]), None)
    target = f"{acc['lender']} ({acc['type']}, opened {acc['opened']})" if acc else "my credit enquiries"
    return (
        f"Subject: Dispute - {CHECK_TITLES[issue['check']]} - {target}\n\n"
        f"Dear Sir/Madam,\n\n"
        f"I am writing to dispute an entry in my credit report dated {report.get('report_date', '[date]')} "
        f"relating to {target}.\n\n"
        f"Issue: {issue['reason']}\n\n"
        f"I request you to {DISPUTE_ASKS[issue['check']]}. Supporting documents are attached.\n\n"
        f"Regards,\n[Customer name]\n[Masked PAN]\n\n"
        f"--- DRAFT: to be reviewed by the advisor before sending ---"
    )


def llm_available():
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def llm_summary(issues):
    """Ask Claude for a short, plain-language summary of the flags. Raises on any API error."""
    import anthropic

    payload = mask_text("\n".join(
        f"- [{i['severity']}] {i['check']} on {i['account_id']}: {i['reason']}" for i in issues))
    client = anthropic.Anthropic()
    response = client.beta.messages.create(
        model="claude-opus-5-5",
        max_tokens=2000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low"},
        system=("You help a credit advisor in India. Summarise the flagged credit report issues in "
                "plain language, most important first, in under 150 words. Only use the facts given. "
                "Do not promise any score change. End by reminding the advisor to verify each flag."),
        messages=[{"role": "user", "content": f"Flagged issues:\n{payload}"}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("The model declined this request.")
    return "".join(b.text for b in response.content if b.type == "text")
