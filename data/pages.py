"""Make fake pages of four kinds: salary slips, bank statements, loan forms and others.

The pages share words on purpose. A bank statement can say "SALARY", and a loan form asks for
the salary and EMI, so spotting one word is not enough to tell them apart.
"""
import random
from collections.abc import Callable

import pypdfium2
from fpdf import FPDF
from PIL import Image

from data import slips
from data.slips import new_page, random_slip, table, write

Layout = Callable[[random.Random], FPDF]


def person(rng: random.Random) -> str:
    return f"Test Person {rng.randrange(100, 999)}"


def money(rng: random.Random, low: int = 200, high: int = 90000) -> str:
    return f"{rng.randrange(low, high):,}.{rng.choice(['00', '50'])}"


def day(rng: random.Random) -> str:
    return f"{rng.randrange(1, 29):02}/{rng.randrange(1, 13):02}/2026"


def salary(layout) -> Layout:
    return lambda rng: layout(random_slip(rng))


def transactions(rng: random.Random, low: int, high: int) -> list[list[str]]:
    """Rows of date, description, debit, credit, balance."""
    rows = []
    for _ in range(rng.randrange(low, high)):
        text, is_credit = rng.choice([
            ("SALARY CREDIT NOV", True), ("UPI/TEST SHOP", False), ("ATM CASH", False),
            ("LOAN EMI", False), ("INTEREST PAID", True), ("NEFT TEST PERSON", True),
            ("ELECTRICITY BILL", False), ("CHEQUE 000123", False)])
        amount = money(rng)
        rows.append([day(rng), text, "" if is_credit else amount, amount if is_credit else "",
                     money(rng, 5000)])
    return rows


# Bank statements

def statement_grid(rng):
    pdf = new_page("Helvetica", 9)
    write(pdf, ["SAMPLE CO-OPERATIVE BANK (FAKE DATA)", "Statement of Account",
                f"Name: {person(rng)}    Account No: XXXX{rng.randrange(1000, 9999)}"])
    table(pdf, [["Date", "Particulars", "Debit", "Credit", "Balance"]]
          + transactions(rng, 8, 24), [25, 60, 30, 30, 35])
    return pdf


def statement_plain(rng):
    pdf = new_page("Courier", 9)
    write(pdf, ["EXAMPLE BANK (FAKE DATA)", f"Account statement for {person(rng)}",
                f"Opening Balance {money(rng)}"])
    table(pdf, [["Txn Date", "Description", "Withdrawal", "Deposit", "Balance"]]
          + transactions(rng, 6, 20), [28, 55, 32, 32, 32], border=0)
    write(pdf, [f"Closing Balance {money(rng)}"])
    return pdf


def statement_signed(rng):
    pdf = new_page("Times", 11)
    write(pdf, [f"Demo Bank Ltd (FAKE DATA)       Period {day(rng)} to {day(rng)}",
                f"Customer: {person(rng)}", "IFSC: TEST0000000"])
    rows = [[date, text, (debit + " Dr") if debit else (credit + " Cr"), balance]
            for date, text, debit, credit, balance in transactions(rng, 6, 18)]
    table(pdf, [["Date", "Narration", "Amount", "Balance"]] + rows, [30, 70, 40, 40], align="R")
    return pdf


# Loan forms

FORM_FIELDS = ["Full Name", "Address", "Occupation", "Employer", "Monthly Salary", "Existing EMI",
               "Loan Amount Required", "Purpose of Loan", "Repayment Period", "Guarantor Name"]


def form_answer(rng: random.Random, field: str) -> str:
    if field in ("Full Name", "Guarantor Name"):
        return person(rng)
    if field in ("Monthly Salary", "Existing EMI", "Loan Amount Required"):
        return money(rng)
    return rng.choice(["Example Road, Test City", "Clerk", "Sample Company", "House repair", "24 months"])


def form_lines(rng):
    pdf = new_page("Times", 12)
    write(pdf, ["SAMPLE CREDIT SOCIETY (FAKE DATA)", "APPLICATION FOR LOAN", ""])
    for field in FORM_FIELDS:
        write(pdf, [f"{field}: " + (form_answer(rng, field) if rng.random() < 0.6 else "_" * 40)])
    write(pdf, ["", "I declare that the above information is true.", "",
                "Signature of Applicant: ____________________"])
    return pdf


def form_boxes(rng):
    pdf = new_page("Helvetica", 11)
    write(pdf, ["Loan Application Form (FAKE DATA)", f"Date: {day(rng)}"])
    fields = rng.sample(FORM_FIELDS, 8)
    table(pdf, [[field, form_answer(rng, field)] for field in fields], [55, 60])
    write(pdf, ["", "Applicant's signature", "Guarantor's signature", "For office use only"])
    pdf.rect(130, 20, 30, 35)  # a space for the photo
    return pdf


def form_numbered(rng):
    pdf = new_page("Helvetica", 10)
    write(pdf, ["EXAMPLE PATPEDHI (FAKE DATA)", "Personal Loan Request Form", ""])
    for number, field in enumerate(FORM_FIELDS, 1):
        write(pdf, [f"{number}. {field}", "    " + form_answer(rng, field)])
    write(pdf, ["[ ] Salaried   [ ] Self employed", "Applicant sign: ______________"])
    return pdf


# Other documents

def electricity_bill(rng):
    pdf = new_page("Helvetica", 11)
    write(pdf, ["TEST POWER COMPANY (FAKE DATA)", "ELECTRICITY BILL", f"Consumer: {person(rng)}"])
    table(pdf, [["Units used", str(rng.randrange(40, 400))], ["Energy charge", money(rng, 100, 3000)],
                ["Fixed charge", money(rng, 50, 200)], ["Amount Payable", money(rng, 200, 4000)],
                ["Due date", day(rng)]], [80, 60])
    return pdf


def invoice(rng):
    pdf = new_page("Courier", 10)
    write(pdf, ["SAMPLE STORES (FAKE DATA)", f"TAX INVOICE No. {rng.randrange(100, 999)}",
                f"Date {day(rng)}"])
    items = [[f"Item {i}", str(rng.randrange(1, 9)), money(rng, 20, 900), money(rng, 20, 5000)]
             for i in range(1, rng.randrange(4, 14))]
    table(pdf, [["Item", "Qty", "Price", "Total"]] + items, [60, 25, 40, 40])
    write(pdf, [f"Grand Total {money(rng, 500, 9000)}"])
    return pdf


def letter(rng):
    pdf = new_page("Times", 12)
    write(pdf, [f"Date: {day(rng)}", "To,", "The Manager, Sample Society (FAKE DATA)", "",
                "Subject: Change of address", "", "Dear Sir or Madam,"])
    pdf.multi_cell(w=0, h=8, text="I have moved to a new house. Please update my address in your "
                   "records and send all future letters there. " * rng.randrange(1, 5),
                   new_x="LMARGIN", new_y="NEXT")
    write(pdf, ["", "Yours faithfully,", person(rng)])
    return pdf


def certificate(rng):
    pdf = new_page("Times", 20)
    pdf.rect(10, 10, 190, 130)
    for text in [" ", "SAMPLE INSTITUTE (FAKE DATA)", "CERTIFICATE", " ", "This is to certify that",
                 person(rng), "has completed the course in", rng.choice(["Typing", "Accounts", "Sewing"])]:
        pdf.cell(w=0, h=14, text=text, align="C", new_x="LMARGIN", new_y="NEXT")
    return pdf


PRACTICE: dict[str, dict[str, Layout]] = {
    "salary_slip": {name: salary(layout) for name, layout in slips.PRACTICE.items()},
    "bank_statement": {"statement_grid": statement_grid, "statement_plain": statement_plain,
                       "statement_signed": statement_signed},
    "loan_form": {"form_lines": form_lines, "form_boxes": form_boxes, "form_numbered": form_numbered},
    "other": {"electricity_bill": electricity_bill, "invoice": invoice, "letter": letter,
              "certificate": certificate},
}


def to_page(pdf: FPDF) -> Image.Image:
    with pypdfium2.PdfDocument(bytes(pdf.output())) as document:
        return document[0].render(scale=2).to_pil().convert("RGB")


def make_page(layout: Layout, condition: str, rng: random.Random) -> Image.Image:
    """Also cut off some of the bottom, as people do when they photograph a page.

    Without this, a model could cheat: most of our fake salary slips are short.
    """
    page = to_page(layout(rng))
    page = page.crop((0, 0, page.width, int(page.height * rng.uniform(0.5, 1))))
    return slips.damage(page, condition, rng)
