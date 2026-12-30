import io
import random
from decimal import Decimal

import pytest
from fpdf import FPDF
from PIL import Image

from agent.rules import calculate_emi, check_emi
from data.make_slip import make_slip
from data.slips import Slip, damage, to_picture, two_sided
from dl.extract import UnreadableDocument, extract_fields, read_lines
from dl.ocr import Line, join_rows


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


def values(text):
    lines = [Line(line, 1.0) for line in text.splitlines()]
    return {name: found.value for name, found in extract_fields(lines).items()}


def test_reads_a_typed_pdf(tmp_path):
    make_slip(tmp_path / "slip.pdf", "Test Person", 40000, 18000)
    found = extract_fields(read_lines(".pdf", (tmp_path / "slip.pdf").read_bytes()))
    assert (found["gross_salary"].value, found["loan_emi"].value) == (40000, 18000)


@pytest.mark.parametrize(
    "text, salary",
    [
        ("Gross Salary: ₹1,20,000.50", "120000.50"),
        ("GrossPay....... 40,000/-", "40000"),  # OCR dropped the space
        ("Total Earnings 40,000 Total Deductions 9,000", "40000"),
        ("Gross Pay 40,000 3,20,000", None),  # month or year to date? do not guess
        ("Gross Salary 40.000.00", None),  # OCR read a comma as a full stop
        ("Annual Gross Salary 4,80,000", None),
        ("Gross Salary: 40000\nGross Salary: 50000", None),
        ("Basic 40000", None),
    ],
)
def test_reads_salary_or_leaves_it_empty(text, salary):
    assert values(text)["gross_salary"] == (None if salary is None else Decimal(salary))


def test_joins_a_tilted_row_and_keeps_the_lowest_confidence():
    def box(x, y):
        return [[x, y], [x + 100, y + 5], [x + 99, y + 25], [x - 1, y + 20]]

    boxes = [box(300, 15), box(0, 0), box(0, 40)]  # the row falls 5 for every 100 across
    lines = join_rows(boxes, ["40,000", "Gross Salary", "Next"], [0.7, 0.9, 0.95])
    assert lines == [Line("Gross Salary 40,000", 0.7), Line("Next", 0.95)]


@pytest.mark.parametrize("kind", ["jpg", "pdf"])
def test_reads_a_photo_and_a_scanned_pdf(kind):
    slip = Slip(40000, 12000, "Test Person", "indian")
    picture = damage(to_picture(two_sided(slip)), "photo", random.Random(1)).convert("RGB")
    file = io.BytesIO()
    picture.save(file, {"jpg": "JPEG", "pdf": "PDF"}[kind])
    found = extract_fields(read_lines("." + kind, file.getvalue()))
    assert (found["gross_salary"].value, found["loan_emi"].value) == (40000, 12000)
    assert 0 < found["gross_salary"].confidence < 1  # proves that OCR was used


def test_blank_picture_finds_nothing():
    file = io.BytesIO()
    Image.new("RGB", (400, 400), "white").save(file, "PNG")
    assert read_lines(".png", file.getvalue()) == []


@pytest.mark.parametrize("suffix", [".pdf", ".jpg"])
def test_damaged_file_is_reported(suffix):
    with pytest.raises(UnreadableDocument):
        read_lines(suffix, b"not a real file")


def test_long_scan_is_refused():
    pdf = FPDF()
    for _ in range(4):
        pdf.add_page()
    with pytest.raises(UnreadableDocument, match="at most 3 pages"):
        read_lines(".pdf", bytes(pdf.output()))
