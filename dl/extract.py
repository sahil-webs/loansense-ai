"""Read the salary and EMI from a salary slip.

Typed files already contain text. Scans and photos go through OCR first.
Both end up as lines of text, so the same code finds the values.
"""
import io
import re
from dataclasses import dataclass
from decimal import Decimal

import pypdfium2
from PIL import Image, ImageOps
from pypdf import PdfReader

from dl.ocr import Line, read_image

IMAGE_TYPES = {".png", ".jpg", ".jpeg"}
FILE_TYPES = {".pdf", ".txt"} | IMAGE_TYPES
MAX_SCANNED_PAGES = 3
MAX_PIXELS = 50_000_000

# Employers use different words for the same thing.
LABELS = {
    "gross_salary": ["gross salary", "gross pay", "gross earnings", "total earnings"],
    "loan_emi": ["loan emi", "emi", "loan deduction", "loan recovery", "loan repayment"],
}
CURRENCY = r"(?:rs\.?|inr|₹)"
NUMBER = r"\d[\d,]*(?:\.\d{1,2})?"


class UnreadableDocument(Exception):
    """The file is not a document we can open."""


@dataclass
class Found:
    value: Decimal | None
    confidence: float | None


def read_lines(suffix: str, content: bytes) -> list[Line]:
    try:
        if suffix in IMAGE_TYPES:
            image = Image.open(io.BytesIO(content))
            if image.width * image.height > MAX_PIXELS:
                raise UnreadableDocument("The picture is too large.")
            return read_image(ImageOps.exif_transpose(image))  # phones store the rotation apart
        if suffix == ".pdf":
            pages = PdfReader(io.BytesIO(content)).pages
            text = "\n".join(page.extract_text() for page in pages)
            if not text.strip():  # a scanned PDF is only pictures
                return read_scanned_pdf(content)
        else:
            text = content.decode("utf-8")
    except UnreadableDocument:
        raise
    except Exception as error:  # damaged files fail in many different ways
        raise UnreadableDocument("The file could not be read.") from error
    return [Line(line, 1.0) for line in text.splitlines()]


def read_scanned_pdf(content: bytes) -> list[Line]:
    with pypdfium2.PdfDocument(content) as pdf:
        if len(pdf) > MAX_SCANNED_PAGES:
            raise UnreadableDocument(f"A scan can have at most {MAX_SCANNED_PAGES} pages.")
        lines = []
        for page in pdf:
            scale = min(2.5, 2000 / max(page.get_size()))
            lines += read_image(page.render(scale=scale).to_pil())
        return lines


def label_pattern(labels: list[str]) -> re.Pattern:
    # OCR sometimes drops spaces, so "GrossSalary" must match too.
    names = "|".join(label.replace(" ", r"\s*") for label in labels)
    return re.compile(
        rf"(?<!annual )(?<![a-z])(?:{names})"
        rf"\s*(?:\(\s*{CURRENCY}\s*\))?[\s:.=-]*{CURRENCY}?[\s:.]*"
        rf"({NUMBER})(?![\d.,]*\d)"  # the whole number, or nothing
        rf"(?!\s+{CURRENCY}?\s*\d)",  # two numbers in a row: we can't tell which is right
        re.IGNORECASE,
    )


PATTERNS = {name: label_pattern(labels) for name, labels in LABELS.items()}


def extract_fields(lines: list[Line]) -> dict[str, Found]:
    """Return each field, or None when it is missing or unclear.

    None is safer than a guess: the officer then types the value in.
    """
    fields = {}
    for name, pattern in PATTERNS.items():
        found = {}
        for line in lines:
            for text in pattern.findall(line.text):
                value = Decimal(text.replace(",", ""))
                found[value] = min(line.confidence, found.get(value, 1.0))
        if len(found) == 1:
            fields[name] = Found(*found.popitem())
        else:
            fields[name] = Found(None, None)
    return fields
