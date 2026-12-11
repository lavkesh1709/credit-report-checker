/* JavaScript port of checks.py, masking.py and the templates in summary.py.
 * Used by index.html (the live demo) so the page loads instantly with no Python.
 * tests/test_js_parity.py checks that this gives the same results as checks.py.
 */
(function (root) {
  const SEVERITY_RANK = { High: 3, Medium: 2, Low: 1 };
  const LATE_CODES = new Set(["30", "60", "90", "SUB", "DBT", "LSS"]);
  const ENQUIRY_WINDOW_DAYS = 90;
  const ENQUIRY_LIMIT = 4;
  const DAY_MS = 24 * 60 * 60 * 1000;

  const toDay = (d) => Date.parse(d + "T00:00:00Z") / DAY_MS; // ISO date -> day number

  function evidence(acc) {
    const keys = ["id", "lender", "type", "status", "opened", "closed",
      "sanctioned", "balance", "overdue", "payment_history"];
    const row = {};
    keys.forEach((k) => (row[k] = acc[k] === undefined ? null : acc[k]));
    return JSON.stringify(row);
  }

  const issue = (check, account_id, reason, severity, ev) =>
    ({ check, account_id, reason, severity, evidence: ev });

  function checkDuplicates(report) {
    const issues = [], seen = new Map();
    for (const acc of report.accounts || []) {
      const key = [acc.lender.trim().toLowerCase(), acc.type.trim().toLowerCase(),
        acc.opened, acc.sanctioned].join("|");
      if (seen.has(key)) {
        issues.push(issue("duplicate_account", acc.id,
          `Looks like a duplicate of account ${seen.get(key)}: same lender, type, ` +
          `open date and amount. Duplicates inflate total debt.`, "High", evidence(acc)));
      } else {
        seen.set(key, acc.id);
      }
    }
    return issues;
  }

  function checkClosedButActive(report) {
    const issues = [];
    for (const acc of report.accounts || []) {
      const status = acc.status.trim().toLowerCase();
      if (acc.closed && status === "active") {
        issues.push(issue("closed_but_active", acc.id,
          `Has a closed date (${acc.closed}) but status is still Active.`, "High", evidence(acc)));
      } else if (status === "closed" && (acc.balance || 0) > 0) {
        issues.push(issue("closed_but_active", acc.id,
          `Marked Closed but still shows an outstanding balance of ${acc.balance}.`,
          "High", evidence(acc)));
      }
    }
    return issues;
  }

  function checkOverdueMismatch(report) {
    const issues = [];
    for (const acc of report.accounts || []) {
      const history = acc.payment_history || [];
      const hasLate = history.some((h) => LATE_CODES.has(h));
      const overdue = acc.overdue || 0;
      const last = history[history.length - 1];
      if (overdue > 0 && !hasLate) {
        issues.push(issue("overdue_mismatch", acc.id,
          `Shows overdue of ${overdue} but payment history has no late payments.`,
          "High", evidence(acc)));
      } else if (history.length && LATE_CODES.has(last) && overdue === 0) {
        issues.push(issue("overdue_mismatch", acc.id,
          `Latest month is marked late (${last} days) but overdue amount is 0.`,
          "Medium", evidence(acc)));
      }
    }
    return issues;
  }

  function checkBalanceAboveSanctioned(report) {
    const issues = [];
    for (const acc of report.accounts || []) {
      const bal = acc.balance || 0, sanc = acc.sanctioned || 0;
      if (bal > sanc && sanc > 0) {
        issues.push(issue("balance_above_sanctioned", acc.id,
          `Balance ${acc.balance} is higher than the sanctioned amount ${acc.sanctioned}.`,
          "Medium", evidence(acc)));
      }
    }
    return issues;
  }

  function checkEnquiries(report) {
    const dates = (report.enquiries || []).map((e) => e.date).sort();
    let best = [];
    dates.forEach((start, i) => {
      const inWindow = dates.slice(i).filter((d) => toDay(d) - toDay(start) <= ENQUIRY_WINDOW_DAYS);
      if (inWindow.length > best.length) best = inWindow;
    });
    if (best.length >= ENQUIRY_LIMIT) {
      return [issue("too_many_enquiries", "ENQUIRIES",
        `${best.length} hard enquiries between ${best[0]} and ${best[best.length - 1]} ` +
        `(limit ${ENQUIRY_LIMIT} in ${ENQUIRY_WINDOW_DAYS} days). Check the customer ` +
        `actually applied for each one.`, "Medium", JSON.stringify(report.enquiries))];
    }
    return [];
  }

  function checkDates(report) {
    const issues = [];
    const reportDate = report.report_date || new Date().toISOString().slice(0, 10);
    for (const acc of report.accounts || []) {
      const opened = acc.opened, closed = acc.closed;
      if (opened && closed && closed < opened) {
        issues.push(issue("date_error", acc.id,
          `Closed date ${closed} is before opened date ${opened}.`, "Low", evidence(acc)));
      } else if (opened && opened > reportDate) {
        issues.push(issue("date_error", acc.id,
          `Opened date ${opened} is after the report date ${reportDate}.`, "Low", evidence(acc)));
      }
    }
    return issues;
  }

  const ALL_CHECKS = [checkDuplicates, checkClosedButActive, checkOverdueMismatch,
    checkBalanceAboveSanctioned, checkEnquiries, checkDates];

  function runAllChecks(report) {
    const issues = ALL_CHECKS.flatMap((check) => check(report));
    return issues.sort((a, b) => SEVERITY_RANK[b.severity] - SEVERITY_RANK[a.severity]);
  }

  // ---- masking ----
  const maskPan = (pan) => (pan || "").replace(/\b([A-Z]{5})(\d{4})([A-Z])\b/g, "$1****$3");
  function maskPhone(phone) {
    const digits = (phone || "").replace(/\D/g, "").slice(-10);
    return "******" + (digits.length >= 4 ? digits.slice(-4) : "");
  }
  const maskEmail = (email) =>
    (email || "").replace(/\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*(@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b/g, "$1***$2");

  // ---- summary and dispute templates ----
  const CHECK_TITLES = {
    duplicate_account: "Duplicate account",
    closed_but_active: "Closed account still reported as open / with balance",
    overdue_mismatch: "Overdue amount does not match payment history",
    balance_above_sanctioned: "Balance higher than sanctioned amount",
    too_many_enquiries: "Too many hard enquiries",
    date_error: "Date error",
  };
  const DISPUTE_ASKS = {
    duplicate_account: "remove the duplicate entry and keep only the original account",
    closed_but_active: "update the account status to Closed with zero balance, as per the closure letter / NOC",
    overdue_mismatch: "correct the overdue amount to match the actual repayment record",
    balance_above_sanctioned: "verify and correct the reported outstanding balance",
    too_many_enquiries: "remove any enquiry I did not authorise",
    date_error: "correct the account dates",
  };

  function templateSummary(issues) {
    if (!issues.length) {
      return "No issues found by the automated checks. An advisor should still review the report.";
    }
    const count = (s) => issues.filter((i) => i.severity === s).length;
    const lines = [`Found ${issues.length} possible issue(s): ${count("High")} high, ` +
      `${count("Medium")} medium, ${count("Low")} low.`];
    issues.forEach((i, n) => lines.push(
      `${n + 1}. [${i.severity}] ${CHECK_TITLES[i.check]} (${i.account_id}): ${i.reason}`));
    lines.push("These are flags, not conclusions. Verify each against the evidence before disputing.");
    return lines.join("\n");
  }

  function templateDispute(iss, report) {
    const acc = (report.accounts || []).find((a) => a.id === iss.account_id);
    const target = acc ? `${acc.lender} (${acc.type}, opened ${acc.opened})` : "my credit enquiries";
    return `Subject: Dispute - ${CHECK_TITLES[iss.check]} - ${target}\n\n` +
      `Dear Sir/Madam,\n\n` +
      `I am writing to dispute an entry in my credit report dated ${report.report_date || "[date]"} ` +
      `relating to ${target}.\n\n` +
      `Issue: ${iss.reason}\n\n` +
      `I request you to ${DISPUTE_ASKS[iss.check]}. Supporting documents are attached.\n\n` +
      `Regards,\n[Customer name]\n[Masked PAN]\n\n` +
      `--- DRAFT: to be reviewed by the advisor before sending ---`;
  }

  const api = { runAllChecks, maskPan, maskPhone, maskEmail, templateSummary,
    templateDispute, CHECK_TITLES };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.CRC = api;
})(this);
