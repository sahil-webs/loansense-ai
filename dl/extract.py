"""Read the salary and EMI from a typed salary slip.

This is the simple version: it looks for fixed labels in the text.
Weeks 3 and 4 replace it with OCR and a model that handles other layouts.
"""
import io
import re
from decimal import Decimal

from pypdf import PdfReader

LABELS = {"gross_salary": "Gross Salary", "loan_emi": "Loan EMI"}


class UnreadableDocument(Exception):
    """The file is not a document we can open."""


def read_text(filename: str, content: bytes) -> str:
    try:
        if filename.lower().endswith(".pdf"):
            reader = PdfReader(io.BytesIO(content))
            return "\n".join(page.extract_text() for page in reader.pages)
        return content.decode("utf-8")
    except Exception as error:  # damaged PDFs fail in many different ways
        raise UnreadableDocument("The file could not be read.") from error


def extract_fields(text: str) -> dict[str, Decimal | None]:
    """Return each field, or None when it is missing or unclear.

    None is safer than a guess: the officer then types the value in.
    """
    fields = {}
    for name, label in LABELS.items():
        pattern = rf"^\s*{label}\s*:?\s*(?:Rs\.?|INR|₹)?\s*(\d[\d,]*(?:\.\d+)?)\s*$"
        found = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
        values = {Decimal(value.replace(",", "")) for value in found}
        fields[name] = values.pop() if len(values) == 1 else None
    return fields
