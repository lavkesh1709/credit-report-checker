"""The live demo (index.html) uses checks.js, a JavaScript port of the Python checks.
This test makes sure both give exactly the same issues, summaries and dispute drafts.
Skipped if Node.js is not installed."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from checks import run_all_checks  # noqa: E402
from masking import mask_email, mask_pan, mask_phone  # noqa: E402
from summary import template_dispute, template_summary  # noqa: E402

NODE_SCRIPT = """
const CRC = require(process.argv[1]);
const reports = JSON.parse(require("fs").readFileSync(0, "utf8"));
const out = reports.map((r) => {
  const issues = CRC.runAllChecks(r);
  return {
    issues: issues.map((i) => [i.check, i.account_id, i.severity, i.reason]),
    summary: CRC.templateSummary(issues),
    disputes: issues.map((i) => CRC.templateDispute(i, r)),
    masked: [CRC.maskPan((r.customer || {}).pan), CRC.maskPhone((r.customer || {}).phone),
             CRC.maskEmail((r.customer || {}).email)],
  };
});
process.stdout.write(JSON.stringify(out));
"""


def python_results(report):
    issues = run_all_checks(report)
    cust = report.get("customer", {})
    return {
        "issues": [[i["check"], i["account_id"], i["severity"], i["reason"]] for i in issues],
        "summary": template_summary(issues),
        "disputes": [template_dispute(i, report) for i in issues],
        "masked": [mask_pan(cust.get("pan")), mask_phone(cust.get("phone")),
                   mask_email(cust.get("email"))],
    }


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_js_matches_python():
    reports = [json.loads((ROOT / "data" / "sample_report.json").read_text())]
    reports += [c["report"] for c in json.loads((ROOT / "data" / "test_cases.json").read_text())]
    proc = subprocess.run(["node", "-e", NODE_SCRIPT, str(ROOT / "checks.js")],
                          input=json.dumps(reports), capture_output=True, text=True, check=True)
    js = json.loads(proc.stdout)
    assert len(js) == len(reports)
    for n, (report, js_result) in enumerate(zip(reports, js)):
        assert js_result == python_results(report), f"mismatch on report #{n}"
