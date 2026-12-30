"""Make fake salary slips in different layouts, and make them look scanned or photographed.

Practice layouts were used while writing dl/fields.py. Unseen layouts were not, so only
they show how the reader copes with a new employer's slip.
"""
import io
import random
from dataclasses import dataclass

import numpy as np
import pypdfium2
from fpdf import FPDF
from PIL import Image, ImageFilter


@dataclass
class Slip:
    gross_salary: int
    loan_emi: int
    name: str
    style: str  # how the numbers are written

    def money(self, value: int) -> str:
        digits = str(value)
        if self.style == "indian" and len(digits) > 3:  # 1,20,000
            head, tail = digits[:-3], digits[-3:]
            groups = []
            while head:
                groups.insert(0, head[-2:])
                head = head[:-2]
            return ",".join(groups + [tail])
        if self.style == "western":  # 120,000.00
            return f"{value:,}.00"
        return digits


def random_slip(rng: random.Random) -> Slip:
    gross = rng.randrange(12000, 180000, 50)
    emi = 0 if rng.random() < 0.15 else rng.randrange(500, gross // 2, 25)
    number = rng.randrange(100, 999)
    return Slip(gross, emi, f"Test Person {number}", rng.choice(["indian", "western", "plain"]))


def new_page(font: str, size: int = 12) -> FPDF:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font(font, size=size)
    return pdf


def write(pdf: FPDF, lines: list[str]) -> None:
    for line in lines:
        pdf.cell(text=line, h=9, new_x="LMARGIN", new_y="NEXT")


def table(pdf: FPDF, rows: list[list[str]], widths: list[int], border: int = 1) -> None:
    for row in rows:
        for text, width in zip(row, widths):
            pdf.cell(w=width, h=9, text=text, border=border)
        pdf.ln()


def split_earnings(slip: Slip) -> tuple[int, int]:
    basic = slip.gross_salary * 6 // 10
    return basic, slip.gross_salary - basic


def simple(slip: Slip) -> FPDF:
    pdf = new_page("Helvetica")
    write(pdf, [
        "SAMPLE COMPANY - SALARY SLIP (FAKE DATA)",
        f"Employee: {slip.name}",
        "Month: November 2026",
        f"Gross Salary: Rs. {slip.money(slip.gross_salary)}",
        f"Loan EMI: Rs. {slip.money(slip.loan_emi)}",
    ])
    return pdf


def two_sided(slip: Slip) -> FPDF:
    basic, allowance = split_earnings(slip)
    m = slip.money
    pdf = new_page("Times")
    write(pdf, ["EXAMPLE TRADERS - PAY SLIP (FAKE DATA)", f"Name: {slip.name}"])
    table(pdf, [
        ["Earnings", "Amount", "Deductions", "Amount"],
        ["Basic", m(basic), "Provident Fund", m(1800)],
        ["Allowance", m(allowance), "Loan Recovery", m(slip.loan_emi)],
        ["Total Earnings", m(slip.gross_salary), "Total Deductions", m(1800 + slip.loan_emi)],
    ], [45, 40, 50, 40])
    return pdf


def dotted(slip: Slip) -> FPDF:
    basic, allowance = split_earnings(slip)
    pdf = new_page("Courier")
    write(pdf, ["DEMO WORKS LTD (FAKE DATA)", f"Pay slip for {slip.name}, Nov 2026"])
    for label, value in [("Basic Pay", basic), ("Allowance", allowance),
                         ("Gross Pay", slip.gross_salary), ("Loan Deduction", slip.loan_emi)]:
        write(pdf, [f"{label:.<32} {slip.money(value)}"])
    return pdf


def year_to_date(slip: Slip) -> FPDF:
    basic, allowance = split_earnings(slip)
    pdf = new_page("Helvetica", 11)
    write(pdf, ["TEST INDUSTRIES (FAKE DATA)", f"{slip.name} - November 2026"])
    table(pdf, [["Component", "This Month", "Year To Date"]] + [
        [label, slip.money(value), slip.money(value * 8)]
        for label, value in [("Basic", basic), ("Allowance", allowance),
                             ("Gross Pay", slip.gross_salary), ("Loan EMI", slip.loan_emi)]
    ], [60, 45, 45], border=0)
    return pdf


def form(slip: Slip) -> FPDF:
    pdf = new_page("Times", 10)
    write(pdf, ["MOCK SERVICES - MONTHLY SALARY STATEMENT (FAKE DATA)"])
    table(pdf, [
        ["Employee", slip.name],
        ["Gross Salary (INR)", slip.money(slip.gross_salary)],
        ["Loan Repayment (INR)", slip.money(slip.loan_emi)],
    ], [70, 60])
    return pdf


def values_below(slip: Slip) -> FPDF:
    pdf = new_page("Helvetica")
    write(pdf, ["DUMMY FOODS PAYSLIP (FAKE DATA)", slip.name])
    table(pdf, [
        ["Gross Salary", "Loan EMI", "Days Paid"],
        [slip.money(slip.gross_salary), slip.money(slip.loan_emi), "30"],
    ], [50, 50, 50])
    return pdf


def one_line(slip: Slip) -> FPDF:
    pdf = new_page("Courier", 11)
    write(pdf, [
        "FAKE TEXTILES (FAKE DATA)",
        f"Paid to {slip.name} for November 2026",
        f"Gross Earnings {slip.money(slip.gross_salary)}/-   EMI {slip.money(slip.loan_emi)}/-",
    ])
    return pdf


PRACTICE = {"simple": simple, "two_sided": two_sided, "dotted": dotted,
            "year_to_date": year_to_date, "form": form,
            "values_below": values_below, "one_line": one_line}
UNSEEN = {}


def to_picture(pdf: FPDF) -> Image.Image:
    with pypdfium2.PdfDocument(bytes(pdf.output())) as document:
        page = document[0].render(scale=2).to_pil().convert("RGB")
    return page.crop((0, 0, page.width, page.height // 2))  # the lower half is empty


def damage(page: Image.Image, how: str, rng: random.Random) -> Image.Image:
    """Copy what a scanner or a phone does to a page."""
    if how == "clean":
        return page
    tilt, blur, noise, quality = {
        "scan": (1.0, 0.4, 5, 75),
        "photo": (4.0, 1.3, 12, 40),
    }[how]
    page = page.rotate(rng.uniform(-tilt, tilt), expand=True, fillcolor="white",
                       resample=Image.Resampling.BICUBIC)
    page = page.filter(ImageFilter.GaussianBlur(blur * rng.uniform(0.6, 1.2)))
    pixels = np.asarray(page, dtype=float)
    if how == "photo":  # a shadow that gets darker from left to right
        pixels = pixels * np.linspace(1, rng.uniform(0.45, 0.8), page.width)[None, :, None]
    pixels = pixels + np.random.default_rng(rng.randrange(10**9)).normal(0, noise, pixels.shape)
    page = Image.fromarray(pixels.clip(0, 255).astype("uint8"))
    file = io.BytesIO()
    page.save(file, "JPEG", quality=quality)
    return Image.open(file)
