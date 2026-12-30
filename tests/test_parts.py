from decimal import Decimal

import pytest

from agent.rules import calculate_emi, check_emi
from data.make_slip import make_slip
from dl.extract import UnreadableDocument, extract_fields, read_text


@pytest.mark.parametrize(
    "new_emi, passed, shown",
    [("3000", True, "37.50%"), ("4000", True, "40.00%"), ("4000.01", False, "40.01%")],
)
def test_existing_and_new_emi_share_one_limit(new_emi, passed, shown):
    result = check_emi(Decimal("40000"), Decimal("12000"), Decimal(new_emi))
    assert (result.passed, result.input_value) == (passed, shown)
    assert result.clause == "4.1"


@pytest.mark.parametrize(
    "amount, rate, months, emi",
    [
        ("100000", "12", 24, "4707.35"),
        ("12000", "12", 1, "12120.00"),  # one month: the loan plus 1% interest
        ("12000", "0", 12, "1000.00"),  # no interest: must not divide by zero
    ],
)
def test_calculates_emi(amount, rate, months, emi):
    assert calculate_emi(Decimal(amount), Decimal(rate), months) == Decimal(emi)


def test_emi_pays_off_the_loan():
    """Check the formula another way: pay month by month and see that nothing is left."""
    emi = calculate_emi(Decimal("100000"), Decimal("12"), 24)
    balance = Decimal("100000")
    for _ in range(24):
        balance = balance * Decimal("1.01") - emi
    assert abs(balance) < 1


def test_reads_a_generated_pdf(tmp_path):
    make_slip(tmp_path / "slip.pdf", "Test Person", 40000, 18000)
    text = read_text("slip.pdf", (tmp_path / "slip.pdf").read_bytes())
    assert extract_fields(text) == {"gross_salary": 40000, "loan_emi": 18000}


def test_reads_indian_number_format():
    assert extract_fields("Gross Salary: ₹1,20,000.50")["gross_salary"] == Decimal("120000.50")


def test_missing_or_conflicting_values_are_not_guessed():
    fields = extract_fields("Gross Salary: 40000\nGross Salary: 50000")
    assert fields == {"gross_salary": None, "loan_emi": None}


def test_damaged_pdf_is_reported():
    with pytest.raises(UnreadableDocument):
        read_text("slip.pdf", b"not a pdf")
