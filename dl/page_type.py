"""Decide what kind of page this is by counting the phrases it contains."""
from dl.fields import letters
from dl.ocr import Row

SALARY_SLIP = "salary_slip"

# Letters only, because OCR sometimes drops the spaces.
PHRASES = {
    SALARY_SLIP: ["salaryslip", "payslip", "wageslip", "grosssalary", "grosspay", "grossearnings",
                  "grosswages", "totalearnings", "netpay", "netsalary", "providentfund",
                  "deductions", "basic", "allowance"],
    "bank_statement": ["statementofaccount", "accountstatement", "accountno", "openingbalance",
                       "closingbalance", "balance", "debit", "credit", "withdrawal", "deposit",
                       "ifsc", "narration", "cheque"],
    "loan_form": ["applicationforloan", "loanapplication", "loanrequest", "loanamount",
                  "purposeofloan", "guarantor", "applicant", "repaymentperiod", "occupation",
                  "signature"],
}


def page_type(rows: list[Row]) -> str:
    """Return the kind with the most phrases, or "other" when none or several lead."""
    text = [letters(cell.text) for row in rows for cell in row]
    counts = {kind: sum(any(phrase in cell for cell in text) for phrase in phrases)
              for kind, phrases in PHRASES.items()}
    best = max(counts.values())
    leaders = [kind for kind, count in counts.items() if count == best]
    return leaders[0] if best and len(leaders) == 1 else "other"
