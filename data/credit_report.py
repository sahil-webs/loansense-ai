"""Make fake credit reports. This is our own layout, not the design of any real bureau.

One layout is enough here: unlike salary slips, every report from a bureau looks the same.
"""
import random
from dataclasses import dataclass, field

from fpdf import FPDF

from data.slips import new_page, table, write


@dataclass
class Loan:
    lender: str
    kind: str
    status: str  # Active or Closed
    emi: int
    overdue: int = 0


@dataclass
class Report:
    name: str
    score: int | None  # None means no credit history
    loans: list[Loan] = field(default_factory=list)


def make_report(report: Report) -> FPDF:
    pdf = new_page("Helvetica", 11)
    write(pdf, [
        "SAMPLE CREDIT BUREAU (FAKE DATA)",
        "CREDIT REPORT",
        f"Name: {report.name}",
        f"Credit Score: {report.score or 'No history'}",
        "Scores go from 300 to 900. Higher is better.",
        "",
    ])
    table(pdf, [["Lender", "Loan Type", "Status", "EMI", "Overdue"]] + [
        [loan.lender, loan.kind, loan.status, f"{loan.emi:,}", f"{loan.overdue:,}"]
        for loan in report.loans], [50, 45, 30, 30, 30])
    write(pdf, [f"Total Accounts: {len(report.loans)}"])
    return pdf


def random_report(rng: random.Random) -> Report:
    loans = [Loan(rng.choice(["Sample Bank", "Example Finance", "Demo Society"]),
                  rng.choice(["Home Loan", "Bike Loan", "Gold Loan", "Personal Loan"]),
                  rng.choice(["Active", "Active", "Closed"]),
                  rng.randrange(500, 40000, 25),
                  rng.choice([0, 0, 0, rng.randrange(100, 20000)]))
             for _ in range(rng.randrange(0, 7))]
    score = rng.randrange(300, 901) if loans else None
    return Report(f"Test Person {rng.choice(['One', 'Two', 'Three', 'Four'])}", score, loans)
