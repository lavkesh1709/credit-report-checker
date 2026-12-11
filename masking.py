"""Hide personal identifiers before anything is shown on screen or sent to an LLM."""

import copy
import re

PAN_RE = re.compile(r"\b([A-Z]{5})(\d{4})([A-Z])\b")
PHONE_RE = re.compile(r"(?:\+91[\s-]?)?\b(\d{6})(\d{4})\b")
EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*(@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")


def mask_pan(pan):
    """ABCDE1234F -> ABCDE****F"""
    return PAN_RE.sub(lambda m: f"{m.group(1)}****{m.group(3)}", pan or "")


def mask_phone(phone):
    """9876543210 -> ******3210"""
    digits = re.sub(r"\D", "", phone or "")[-10:]
    return "******" + digits[-4:] if len(digits) >= 4 else "******"


def mask_email(email):
    """ravi.k@example.com -> r***@example.com"""
    return EMAIL_RE.sub(lambda m: f"{m.group(1)}***{m.group(2)}", email or "")


def mask_text(text):
    """Safety net for free text: masks any PAN, phone number or email it finds."""
    text = PAN_RE.sub(lambda m: f"{m.group(1)}****{m.group(3)}", text)
    text = PHONE_RE.sub(lambda m: "******" + m.group(2), text)
    return EMAIL_RE.sub(lambda m: f"{m.group(1)}***{m.group(2)}", text)


def mask_report(report):
    """Return a copy of the report with the customer's identifiers masked."""
    masked = copy.deepcopy(report)
    cust = masked.get("customer", {})
    if "pan" in cust:
        cust["pan"] = mask_pan(cust["pan"])
    if "phone" in cust:
        cust["phone"] = mask_phone(cust["phone"])
    if "email" in cust:
        cust["email"] = mask_email(cust["email"])
    return masked
