"""Make the sample documents. Run: python -m data.make_slip"""
import random
from pathlib import Path

from fpdf import FPDF

from data.credit_report import Loan, Report, make_report
from data.pages import statement_grid
from data.slips import Slip, damage, to_picture, two_sided, values_above

SAMPLES = Path(__file__).parent / "samples"


def make_slip(path: Path, name: str, gross_salary: int, loan_emi: int) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    for line in [
        "SAMPLE COMPANY - SALARY SLIP (FAKE DATA)",
        f"Employee: {name}",
        "Month: November 2026",
        f"Gross Salary: Rs. {gross_salary:,}.00",
        f"Loan EMI: Rs. {loan_emi:,}.00",
    ]:
        pdf.cell(text=line, new_x="LMARGIN", new_y="NEXT", h=10)
    pdf.output(str(path))


if __name__ == "__main__":
    SAMPLES.mkdir(exist_ok=True)
    make_slip(SAMPLES / "within_limit.pdf", "Test Person One", 40000, 5000)
    # Depends on the new loan: at 12% for 24 months, Rs. 50,000 passes and Rs. 1,00,000 does not.
    make_slip(SAMPLES / "borderline.pdf", "Test Person Three", 40000, 12000)
    make_slip(SAMPLES / "over_limit.pdf", "Test Person Two", 40000, 18000)
    # Pictures, for trying OCR. The reader finds both values in the first and none in the second.
    slip = Slip(40000, 12000, "Test Person Four", "indian")
    for name, layout in [("photo.jpg", two_sided), ("photo_new_layout.jpg", values_above)]:
        damage(to_picture(layout(slip)), "photo", random.Random(1)).save(SAMPLES / name)
    statement_grid(random.Random(1)).output(str(SAMPLES / "bank_statement.pdf"))  # the wrong page type
    # Credit reports, to use with borderline.pdf (EMI 12,000). The applicant must be "Test Person".
    society = Loan("Demo Society", "Personal Loan", "Active", 12000)
    bike = Loan("Sample Bank", "Bike Loan", "Active", 3500)
    old = Loan("Example Finance", "Gold Loan", "Closed", 2000)
    make_report(Report("Test Person", 782, [society, old])).output(str(SAMPLES / "report_good.pdf"))
    make_report(Report("Test Person", 735, [society, bike])).output(
        str(SAMPLES / "report_hidden_loan.pdf"))
    make_report(Report("Test Person", None)).output(str(SAMPLES / "report_no_history.pdf"))
    late = Loan("Demo Society", "Personal Loan", "Active", 12000, 24000)
    damage(to_picture(make_report(Report("Test Person", 612, [late]))), "photo",
           random.Random(1)).save(SAMPLES / "report_low_photo.jpg")
    print(f"Samples saved in {SAMPLES}")
