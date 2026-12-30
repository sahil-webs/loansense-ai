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


# Unseen layouts: written after both page type methods were frozen

def slip_full(rng):
    pdf = new_page("Helvetica", 10)
    write(pdf, ["TESTING ENGINEERS PVT LTD (FAKE DATA)", "Salary Statement for November 2026"])
    table(pdf, [["Employee", person(rng), "Bank Account No", f"XXXX{rng.randrange(1000, 9999)}"],
                ["Days Worked", "26", "Department", "Accounts"]], [35, 50, 40, 45])
    pdf.ln()
    table(pdf, [["Earnings", "Rs.", "Deductions", "Rs."],
                ["Basic", money(rng), "PF", money(rng, 200, 3000)],
                ["HRA", money(rng), "ESI", money(rng, 50, 700)],
                ["Conveyance", money(rng), "Loan", money(rng)],
                ["Gross", money(rng), "Total", money(rng)]], [45, 40, 45, 40], align="R")
    write(pdf, ["", f"Net Pay: {money(rng)}", "This is a computer generated slip. No signature needed."])
    return pdf


def slip_remuneration(rng):
    pdf = new_page("Times", 12)
    write(pdf, ["Rehearsal School (FAKE DATA)", "Monthly Remuneration", f"Teacher: {person(rng)}", "",
                f"Consolidated pay      {money(rng)}", f"Less: society loan      {money(rng)}",
                f"Take home      {money(rng)}"])
    return pdf


def slip_codes(rng):
    pdf = new_page("Courier", 10)
    write(pdf, [f"MOCKUP LOGISTICS (FAKE DATA)  EMP {rng.randrange(100, 999)}  {person(rng)}", "PAY ADVICE"])
    table(pdf, [["BASIC", "DA", "HRA", "GROSS", "PF", "ADV", "NET"],
                [str(rng.randrange(500, 60000)) for _ in range(7)]], [26] * 7)
    return pdf


def passbook(rng):
    pdf = new_page("Times", 10)
    write(pdf, ["SPECIMEN PATSANSTHA (FAKE DATA)", f"Savings Passbook   Member: {person(rng)}"])
    table(pdf, [["Date", "Details", "Paid Out", "Paid In", "Balance"]]
          + transactions(rng, 6, 20), [26, 60, 30, 30, 34])
    return pdf


def mini_statement(rng):
    pdf = new_page("Courier", 12)
    write(pdf, ["PLACEHOLDER BANK (FAKE DATA)", "MINI STATEMENT", f"A/C XXXX{rng.randrange(1000, 9999)}"])
    for date, _, debit, credit, _ in transactions(rng, 6, 11):
        write(pdf, [f"{date[:5]}  {'DR' if debit else 'CR'}  {debit or credit}"])
    write(pdf, [f"AVAIL BAL {money(rng)}"])
    return pdf


def statement_summary(rng):
    pdf = new_page("Helvetica", 9)
    write(pdf, ["IMAGINARY BANK (FAKE DATA)", "Account Summary", person(rng)])
    table(pdf, [["Total Deposits (Cr)", money(rng)], ["Total Withdrawals (Dr)", money(rng)]], [60, 40])
    write(pdf, [""])
    rows = [[date, date, text, debit or credit, balance]
            for date, text, debit, credit, balance in transactions(rng, 6, 16)]
    table(pdf, [["Posted", "Value Date", "Transaction", "Amount", "Running Balance"]] + rows,
          [28, 28, 55, 32, 38], border=0, align="R")
    return pdf


def form_advance(rng):
    pdf = new_page("Times", 12)
    write(pdf, ["To, The Chairman, Dummy Society (FAKE DATA)", "Request for Advance", "",
                f"I, {person(rng)}, member no. {rng.randrange(10, 999)}, request a loan of",
                f"Rs. {money(rng)} for {rng.choice(['house repair', 'school fees', 'a wedding'])}.",
                f"I will repay it in {rng.choice([12, 24, 36])} instalments.", "",
                f"Surety 1: {person(rng)}", f"Surety 2: {person(rng)}", "", "Member's sign: __________"])
    return pdf


def form_two_columns(rng):
    pdf = new_page("Helvetica", 9)
    write(pdf, ["PRETEND CREDIT SOCIETY (FAKE DATA)", "LOAN PROPOSAL"])
    table(pdf, [["Name", person(rng), "Mobile", "XXXXXXXXXX"],
                ["Gross Salary", money(rng), "Net Salary", money(rng)],
                ["Loan Type", "Personal", "Amount", money(rng)],
                ["Tenure", "24 months", "Security", rng.choice(["Gold", "Salary", "None"])],
                ["Nominee", person(rng), "Relation", "Spouse"]], [35, 55, 35, 55])
    write(pdf, ["", "Sanctioned by: ____________      Date: ____________"])
    return pdf


def form_checklist(rng):
    pdf = new_page("Courier", 11)
    write(pdf, ["TRIAL PATPEDHI (FAKE DATA)", "LOAN APPLICATION", ""])
    for field in ["NAME", "AGE", "WORK", "INCOME PER MONTH", "LOAN NEEDED", "REASON"]:
        write(pdf, [f"{field:.<24}" + "_" * 20])
    write(pdf, ["", "ATTACHED:", "[ ] SALARY SLIP", "[ ] BANK STATEMENT", "[ ] PHOTO"])
    return pdf


def rent_agreement(rng):
    pdf = new_page("Times", 12)
    write(pdf, ["RENT AGREEMENT (FAKE DATA)", ""])
    pdf.multi_cell(w=0, h=8, text=f"This agreement is made on {day(rng)} between {person(rng)}, the owner, "
                   f"and {person(rng)}, the tenant. The rent is Rs. {money(rng)} a month and the deposit "
                   f"is Rs. {money(rng)}. The tenant will keep the house in good condition and pay "
                   "the rent by the fifth day of each month.", new_x="LMARGIN", new_y="NEXT")
    write(pdf, ["", "Owner's signature            Tenant's signature"])
    return pdf


def fee_receipt(rng):
    pdf = new_page("Helvetica", 12)
    write(pdf, ["EXAMPLE SCHOOL (FAKE DATA)", f"Receipt No. {rng.randrange(100, 9999)}",
                f"Received from {person(rng)}", f"Tuition fee: Rs. {money(rng)}",
                f"Exam fee: Rs. {money(rng, 100, 900)}", "Paid by: Cheque", "Cashier"])
    return pdf


def marksheet(rng):
    pdf = new_page("Helvetica", 11)
    write(pdf, ["SAMPLE BOARD (FAKE DATA)", "STATEMENT OF MARKS", person(rng)])
    table(pdf, [["Subject", "Maximum", "Obtained"]]
          + [[subject, "100", str(rng.randrange(35, 100))]
             for subject in ["Marathi", "Hindi", "English", "Mathematics", "Science"]], [70, 40, 40])
    return pdf


UNSEEN: dict[str, dict[str, Layout]] = {
    "salary_slip": {"slip_full": slip_full, "slip_remuneration": slip_remuneration,
                    "slip_codes": slip_codes},
    "bank_statement": {"passbook": passbook, "mini_statement": mini_statement,
                       "statement_summary": statement_summary},
    "loan_form": {"form_advance": form_advance, "form_two_columns": form_two_columns,
                  "form_checklist": form_checklist},
    "other": {"rent_agreement": rent_agreement, "fee_receipt": fee_receipt, "marksheet": marksheet},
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
