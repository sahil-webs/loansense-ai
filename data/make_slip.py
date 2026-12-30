"""Make fake salary slips. Run: python -m data.make_slip"""
from pathlib import Path

from fpdf import FPDF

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
    print(f"Slips saved in {SAMPLES}")
