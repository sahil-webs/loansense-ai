"""Open a document and return its rows of text.

Typed files already contain text. Scans and photos go through OCR first.
"""
import io
import re

import pypdfium2
from PIL import Image, ImageOps
from pypdf import PdfReader

from dl.ocr import Cell, Row, read_image

IMAGE_TYPES = {".png", ".jpg", ".jpeg"}
FILE_TYPES = {".pdf", ".txt"} | IMAGE_TYPES
MAX_SCANNED_PAGES = 3
MAX_PIXELS = 50_000_000


class UnreadableDocument(Exception):
    """The file is not a document we can open."""


def read_rows(suffix: str, content: bytes) -> list[Row]:
    try:
        if suffix in IMAGE_TYPES:
            image = Image.open(io.BytesIO(content))
            if image.width * image.height > MAX_PIXELS:
                raise UnreadableDocument("The picture is too large.")
            return read_image(ImageOps.exif_transpose(image))  # phones store the rotation apart
        if suffix == ".pdf":
            pages = PdfReader(io.BytesIO(content)).pages
            # Layout mode keeps columns apart by adding spaces.
            text = "\n".join(page.extract_text(extraction_mode="layout") for page in pages)
            if not text.strip():  # a scanned PDF is only pictures
                return read_scanned_pdf(content)
        else:
            text = content.decode("utf-8")
    except UnreadableDocument:
        raise
    except Exception as error:  # damaged files fail in many different ways
        raise UnreadableDocument("The file could not be read.") from error
    return text_to_rows(text)


def text_to_rows(text: str) -> list[Row]:
    """Treat two or more spaces as a gap between columns."""
    return [
        [Cell(m[0], 1.0, m.start(), m.end()) for m in re.finditer(r"\S+(?: \S+)*", line)]
        for line in text.expandtabs().splitlines()
        if line.strip()
    ]


def read_scanned_pdf(content: bytes) -> list[Row]:
    with pypdfium2.PdfDocument(content) as pdf:
        if len(pdf) > MAX_SCANNED_PAGES:
            raise UnreadableDocument(f"A scan can have at most {MAX_SCANNED_PAGES} pages.")
        rows = []
        for page in pdf:
            scale = min(2.5, 2000 / max(page.get_size()))
            rows += read_image(page.render(scale=scale).to_pil())
        return rows
