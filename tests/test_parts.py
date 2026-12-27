from decimal import Decimal

import pytest

from agent.rules import check_emi
from data.make_slip import make_slip
from dl.extract import UnreadableDocument, extract_fields, read_text


@pytest.mark.parametrize("emi, passed", [("12000", True), ("16000", True), ("16000.01", False)])
def test_emi_limit_is_inclusive(emi, passed):
    result = check_emi(Decimal("40000"), Decimal(emi))
    assert result.passed is passed
    assert result.clause == "4.1"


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
