"""Read the score and loans from a credit report.

Anything unclear stays empty, so the officer types it in.
"""
from dataclasses import dataclass, field
from decimal import Decimal

from dl.fields import Found, Number, letters, split_numbers
from dl.ocr import Row

NO_HISTORY = "no history"
LOWEST_SCORE, HIGHEST_SCORE = 300, 900


@dataclass
class ReportLoan:
    lender: str
    kind: str
    active: bool
    emi: Decimal
    overdue: Decimal


@dataclass
class CreditReport:
    name: str | None = None
    fields: dict[str, Found] = field(default_factory=dict)
    loans: list[ReportLoan] = field(default_factory=list)


def is_credit_report(rows: list[Row]) -> bool:
    text = [letters(cell.text) for row in rows for cell in row]
    return any("creditreport" in t for t in text) and any("creditscore" in t for t in text)


def read_score(parts: list[Row]) -> Found:
    for row in parts:
        if not letters(row[0].text).startswith("creditscore"):
            continue
        numbers = [cell for cell in row if isinstance(cell, Number)]
        confidence = min(cell.confidence for cell in row)
        if len(numbers) == 1 and LOWEST_SCORE <= numbers[0].value <= HIGHEST_SCORE:
            return Found(numbers[0].value, confidence)
        if not numbers and "nohistory" in letters(" ".join(cell.text for cell in row)):
            return Found(NO_HISTORY, confidence)
        break
    return Found(None, None)


def read_loan(row: Row) -> tuple[ReportLoan, float] | None:
    """A loan row must have exactly five parts: lender, type, status, EMI and overdue."""
    if len(row) != 5 or [isinstance(cell, Number) for cell in row] != [False] * 3 + [True] * 2:
        return None
    lender, kind, status, emi, overdue = row
    if letters(status.text) not in ("active", "closed"):
        return None
    loan = ReportLoan(lender.text, kind.text, letters(status.text) == "active",
                      emi.value, overdue.value)
    return loan, min(cell.confidence for cell in row)


def read_credit_report(rows: list[Row]) -> CreditReport:
    parts = [split_numbers(row) for row in rows]
    report = CreditReport(fields={"credit_score": read_score(parts),
                                  "report_emi": Found(None, None), "overdue": Found(None, None)})
    start = end = None
    for i, row in enumerate(parts):
        words = [letters(cell.text) for cell in row]
        if words[0].startswith("name") and report.name is None:
            text = " ".join(cell.text for cell in rows[i])
            report.name = text.partition(":")[2].strip() or None
        if "lender" in words and "status" in words:
            start = i + 1
        if words[0].startswith("totalaccounts"):
            end = i
    if start is None or end is None:
        return report

    read = [read_loan(row) for row in parts[start:end]]
    report.loans = [result[0] for result in read if result]
    totals = [cell for cell in parts[end] if isinstance(cell, Number)]
    # The report says how many loans it lists. If we read fewer, a loan is missing, and a total
    # without it would look safer than the truth.
    if None not in read and len(totals) == 1 and totals[0].value == len(read):
        confidence = min([totals[0].confidence] + [sure for _, sure in read])
        report.fields["report_emi"] = Found(
            sum((loan.emi for loan in report.loans if loan.active), Decimal(0)), confidence)
        report.fields["overdue"] = Found(
            sum((loan.overdue for loan in report.loans), Decimal(0)), confidence)
    return report
