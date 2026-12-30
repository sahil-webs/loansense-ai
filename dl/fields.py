"""Find the salary and EMI in rows of text, using where each piece sits on the page.

A value can be:
  beside its label    Gross Salary   40,000
  in a month column   Gross Pay      40,000   3,20,000   (under "This Month", "Year To Date")
  below its label     Gross Salary   Loan EMI
                      40,000         12,000

When it is unclear which number is right, the field stays empty and the officer types it in.
"""
import re
from dataclasses import dataclass
from decimal import Decimal
from difflib import SequenceMatcher

from dl.ocr import Cell, Row

# Employers use different words for the same thing. Letters only, so spacing does not matter.
LABELS = {
    "gross_salary": ["grosssalary", "grosspay", "grossearnings", "grosswages", "totalearnings"],
    "loan_emi": ["loanemi", "emi", "loandeduction", "loanrecovery", "loanrepayment",
                 "loaninstallment", "loaninstalment"],
}
MONTH_HEADERS = {"thismonth", "currentmonth", "current", "month", "forthemonth", "monthly", "amount"}
MONTH_NAMES = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")

# A value we had to repair is never trusted without the officer's check.
REPAIRED_CONFIDENCE = 0.5
SIMILAR_ENOUGH = 0.92  # allows about one misread letter in a label

# 120,000 or 1,20,000 or 120000, with paise or not. OCR may read a comma as a full stop, so
# both are allowed between groups. Badly formed numbers such as 40,00 do not match at all.
# "EMI5,000" is a value, but the 8 in "Gros8" is a misread letter, so short ones are skipped.
NUMBER = re.compile(
    r"(?<![\d.,/-])(?!(?<=[a-z])\d{1,2}(?![\d.,]))(?:rs\.?|inr|₹)?\s*"
    r"((?:\d{1,3}(?:[.,]\d{3})+|\d{1,2}(?:[.,]\d{2})+[.,]\d{3}|\d+)(?:\.\d{1,2})?)"
    r"(?:/-)?(?!\w|[.,/%-]\w|%)",
    re.IGNORECASE,
)


@dataclass
class Found:
    value: Decimal | str | None  # text only for a credit score of "no history"
    confidence: float | None


@dataclass
class Number(Cell):
    value: Decimal


def letters(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower())


def overlap(a: Cell, b: Cell) -> bool:
    return min(a.right, b.right) > max(a.left, b.left)


def to_number(text: str) -> tuple[Decimal, bool]:
    """Return the value, and whether a full stop had to be read as a comma."""
    whole, paise = re.fullmatch(r"(.*?)(\.\d{1,2})?", text).groups()
    return Decimal(re.sub(r"[.,]", "", whole) + (paise or "")), "." in whole


def split_numbers(row: Row) -> Row:
    """Separate numbers from words: "EMI: Rs. 5,000" becomes "EMI:" and 5000."""
    parts = []
    for cell in row:
        text = re.sub(r"\.{2,}", lambda dots: " " * len(dots[0]), cell.text)  # dotted lines
        step = (cell.right - cell.left) / max(len(text), 1)

        def add(kind, start, end, confidence, *value):
            if text[start:end].strip():
                parts.append(kind(text[start:end].strip(), confidence,
                                  cell.left + start * step, cell.left + end * step, *value))

        end = 0
        for match in NUMBER.finditer(text):
            value, repaired = to_number(match[1])
            confidence = min(cell.confidence, REPAIRED_CONFIDENCE) if repaired else cell.confidence
            add(Cell, end, match.start(), cell.confidence)
            add(Number, *match.span(), confidence, value)
            end = match.end()
        add(Cell, end, len(text), cell.confidence)
    return parts


def label_confidence(cell: Cell, labels: list[str]) -> float | None:
    """How sure we are that this cell is one of the labels, or None if it is not."""
    if isinstance(cell, Number):
        return None
    name = re.sub(r"(inr|rs)$", "", letters(cell.text))
    if name in labels:
        return cell.confidence
    if any(SequenceMatcher(None, name, label).ratio() >= SIMILAR_ENOUGH for label in labels):
        return min(cell.confidence, REPAIRED_CONFIDENCE)
    return None


def is_month_header(cell: Cell) -> bool:
    name = letters(cell.text)
    return name in MONTH_HEADERS or name.startswith(MONTH_NAMES)


def pick_month(numbers: list[Number], rows_above: list[Row]) -> Number | None:
    """Choose this month's number by reading the column headers above."""
    for row in reversed(rows_above):
        headers = [[cell for cell in row if overlap(cell, number)] for number in numbers]
        if all(len(cells) == 1 and letters(cells[0].text) for cells in headers):
            monthly = [n for n, cells in zip(numbers, headers) if is_month_header(cells[0])]
            return monthly[0] if len(monthly) == 1 else None
    return None


def find_value(rows: list[Row], parts: list[Row], r: int, c: int) -> Number | None:
    """Find the number that belongs to the label at row r, position c."""
    numbers = []
    for cell in parts[r][c + 1:]:
        if not isinstance(cell, Number):
            break
        numbers.append(cell)
    if len(numbers) == 1:
        return numbers[0]
    if numbers:
        return pick_month(numbers, rows[:r])
    if r + 1 < len(parts):
        below = [cell for cell in parts[r + 1] if overlap(cell, parts[r][c])]
        if len(below) == 1 and isinstance(below[0], Number):
            return below[0]
    return None


def extract_fields(rows: list[Row]) -> dict[str, Found]:
    parts = [split_numbers(row) for row in rows]
    fields = {}
    for name, labels in LABELS.items():
        found = {}
        for r, row in enumerate(parts):
            for c, cell in enumerate(row):
                sure = label_confidence(cell, labels)
                number = find_value(rows, parts, r, c) if sure is not None else None
                if number:
                    confidence = min(sure, number.confidence)
                    found[number.value] = min(confidence, found.get(number.value, 1.0))
        # Two different values for one field means we cannot tell which is right.
        fields[name] = Found(*found.popitem()) if len(found) == 1 else Found(None, None)
    return fields
