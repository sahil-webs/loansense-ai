import random
from decimal import Decimal

import pytest

from data.credit_report import Loan, Report, make_report
from data.slips import damage, to_picture
from dl.credit_report import is_credit_report, read_credit_report
from dl.extract import read_rows, text_to_rows
from dl.ocr import read_image

LOANS = [Loan("Demo Society", "Personal Loan", "Active", 12000, 500),
         Loan("Sample Bank", "Bike Loan", "Active", 3500),
         Loan("Example Finance", "Gold Loan", "Closed", 2000)]


def values(report):
    return {name: found.value for name, found in report.fields.items()}


def test_reads_a_typed_report():
    pdf = bytes(make_report(Report("Test Person", 742, LOANS)).output())
    rows = read_rows(".pdf", pdf)
    report = read_credit_report(rows)
    assert is_credit_report(rows)
    assert report.name == "Test Person"
    assert values(report) == {"credit_score": 742, "report_emi": 15500, "overdue": 500}
    assert [loan.active for loan in report.loans] == [True, True, False]


def test_reads_a_photo():
    picture = damage(to_picture(make_report(Report("Test Person", 742, LOANS))), "photo",
                     random.Random(1))
    assert values(read_credit_report(read_image(picture))) == {
        "credit_score": 742, "report_emi": 15500, "overdue": 500}


def test_no_history_is_not_a_missing_score():
    report = read_credit_report(read_rows(".pdf", bytes(make_report(Report("A", None)).output())))
    assert values(report) == {"credit_score": "no history", "report_emi": 0, "overdue": 0}


GOOD = """CREDIT REPORT
Credit Score: 742
Lender  Loan Type  Status  EMI  Overdue
Demo Society  Gold Loan  Active  1,000  0
Sample Bank  Bike Loan  Active  3,500  0
Total Accounts: 2"""


@pytest.mark.parametrize(
    "old, new",
    [
        ("Total Accounts: 2", "Total Accounts: 3"),  # a loan is missing from what we read
        ("Total Accounts: 2", ""),  # the bottom of the page is cut off
        ("Sample Bank  Bike Loan  Active  3,500  0", "Sample Bank  Bike Loan  Active  3,500"),
        ("Bike Loan  Active", "Bike Loan  Act1ve"),
    ],
)
def test_unclear_loans_leave_the_totals_empty(old, new):
    assert values(read_credit_report(text_to_rows(GOOD)))["report_emi"] == Decimal(4500)
    report = values(read_credit_report(text_to_rows(GOOD.replace(old, new))))
    assert report == {"credit_score": 742, "report_emi": None, "overdue": None}


@pytest.mark.parametrize("score", ["74", "7420", "", "742 751"])
def test_impossible_score_is_left_empty(score):
    text = GOOD.replace("742", score)
    assert values(read_credit_report(text_to_rows(text)))["credit_score"] is None
