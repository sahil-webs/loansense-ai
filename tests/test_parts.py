import io
import random
from decimal import Decimal

import pytest
from fpdf import FPDF
from PIL import Image

from agent.rules import calculate_emi, check_emi, grouped, largest_loan
from api.applications import MIN_CONFIDENCE
from data.make_slip import make_slip
from data.slips import Slip, damage, to_picture, two_sided
from dl.extract import UnreadableDocument, read_rows, text_to_rows
from dl.fields import extract_fields
from dl.ocr import join_rows
from dl.page_type import page_type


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


def test_reads_a_typed_pdf(tmp_path):
    make_slip(tmp_path / "slip.pdf", "Test Person", 40000, 18000)
    found = extract_fields(read_rows(".pdf", (tmp_path / "slip.pdf").read_bytes()))
    assert (found["gross_salary"].value, found["loan_emi"].value) == (40000, 18000)


@pytest.mark.parametrize(
    "text, salary",
    [
        ("Gross Salary: ₹1,20,000.50", "120000.50"),
        ("GrossPay....... 40,000/-", "40000"),
        ("Gross Pay40,000", "40000"),  # OCR dropped the space
        ("Total Earnings 40,000 Total Deductions 9,000", "40000"),
        ("Gross Salary   Loan EMI\n40,000         5,000", "40000"),
        ("Item        This Month   Year To Date\nGross Pay   40,000       3,20,000", "40000"),
        ("Item        YTD          November 2026\nGross Pay   3,20,000     40,000", "40000"),
        # Unclear, so left empty
        ("Gross Pay   40,000   3,20,000", None),
        ("Item        Column A     Column B\nGross Pay   40,000       3,20,000", None),
        ("Gross Salary   40,00", None),
        ("Gross Salary\n               40,000", None),  # the number is not under the label
        ("Annual Gross Salary 4,80,000", None),
        ("Gross Salary: 40000\nGross Salary: 50000", None),
        ("Basic 40000", None),
    ],
)
def test_reads_salary_or_leaves_it_empty(text, salary):
    found = extract_fields(text_to_rows(text))["gross_salary"]
    assert found.value == (None if salary is None else Decimal(salary))


@pytest.mark.parametrize(
    "text, salary",
    [
        ("Gross Salary 66.100", "66100"),  # comma read as a full stop
        ("Gross Salary 45.300.00", "45300"),
        ("Gros8 Salary 40,000", "40000"),  # letter read as a digit
    ],
)
def test_repaired_values_are_never_trusted(text, salary):
    found = extract_fields(text_to_rows(text))["gross_salary"]
    assert found.value == Decimal(salary)
    assert found.confidence < MIN_CONFIDENCE


def test_joins_a_tilted_row():
    def box(x, y):
        return [[x, y], [x + 100, y + 5], [x + 99, y + 25], [x - 1, y + 20]]

    boxes = [box(300, 15), box(0, 0), box(0, 40)]  # the row falls 5 for every 100 across
    rows = join_rows(boxes, ["40,000", "Gross Salary", "Next"], [0.7, 0.9, 0.95])
    assert [[cell.text for cell in row] for row in rows] == [["Gross Salary", "40,000"], ["Next"]]
    assert extract_fields(rows)["gross_salary"].confidence == 0.7  # the lower of the two


@pytest.mark.parametrize("kind", ["jpg", "pdf"])
def test_reads_a_photo_and_a_scanned_pdf(kind):
    slip = Slip(40000, 12000, "Test Person", "indian")
    picture = damage(to_picture(two_sided(slip)), "photo", random.Random(1)).convert("RGB")
    file = io.BytesIO()
    picture.save(file, {"jpg": "JPEG", "pdf": "PDF"}[kind])
    found = extract_fields(read_rows("." + kind, file.getvalue()))
    assert (found["gross_salary"].value, found["loan_emi"].value) == (40000, 12000)
    assert 0 < found["gross_salary"].confidence < 1  # proves that OCR was used


@pytest.mark.parametrize(
    "text, kind",
    [
        ("Pay slip\nGross Pay 40,000", "salary_slip"),
        ("PAYSLIP", "salary_slip"),
        ("Date  Debit  Credit  Balance\n01/11  SALARY CREDIT  40,000", "bank_statement"),
        ("Loan Application Form\nMonthly Salary: 40,000\nExisting EMI: 5,000", "loan_form"),
        ("Dear Sir, my address has changed.", "other"),
        ("Gross Salary   Balance", "other"),  # a tie: do not guess
        ("", "other"),
    ],
)
def test_page_type(text, kind):
    assert page_type(text_to_rows(text)) == kind


def test_blank_picture_finds_nothing():
    file = io.BytesIO()
    Image.new("RGB", (400, 400), "white").save(file, "PNG")
    assert read_rows(".png", file.getvalue()) == []


@pytest.mark.parametrize("suffix", [".pdf", ".jpg"])
def test_damaged_file_is_reported(suffix):
    with pytest.raises(UnreadableDocument):
        read_rows(suffix, b"not a real file")


def test_long_scan_is_refused():
    pdf = FPDF()
    for _ in range(4):
        pdf.add_page()
    with pytest.raises(UnreadableDocument, match="at most 3 pages"):
        read_rows(".pdf", bytes(pdf.output()))


@pytest.mark.parametrize("amount, text", [
    ("0", "0.00"), ("999.5", "999.50"), ("12000", "12,000.00"), ("100000", "1,00,000.00"),
    ("1234567.89", "12,34,567.89"), ("100000000", "10,00,00,000.00"),
])
def test_amounts_are_grouped_the_indian_way(amount, text):
    assert grouped(Decimal(amount)) == text


@pytest.mark.parametrize("salary, existing, rate, months", [
    (40000, 12000, 12, 24), (40000, 15500, "10.5", 7), (55555, 0, 0, 36), (18000, 7100, 50, 360),
])
def test_largest_loan_is_the_last_one_that_fits(salary, existing, rate, months):
    salary, existing, rate = Decimal(salary), Decimal(existing), Decimal(rate)
    largest = largest_loan(salary, existing, rate, months)
    assert largest > 0
    assert check_emi(salary, existing, calculate_emi(largest, rate, months)).passed
    assert not check_emi(salary, existing, calculate_emi(largest + 200, rate, months)).passed


def test_no_loan_fits_when_the_limit_is_used_up():
    assert largest_loan(Decimal(40000), Decimal(16000), Decimal(12), 24) == 0
