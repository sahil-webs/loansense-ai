"""Fill in the loan memo from a template. Only the notes at the end come from the AI."""
from decimal import Decimal

from agent.rules import RuleResult, grouped

STATUS = {True: "OK", False: "Needs closer review", None: "Officer to judge"}


def write_memo(
    applicant_name: str,
    amount: Decimal,
    annual_rate: Decimal,
    months: int,
    gross_salary: Decimal,
    slip_emi: Decimal,
    report_emi: Decimal,
    existing_emi: Decimal,
    new_emi: Decimal,
    results: list[RuleResult],
    notes: list[str],
) -> str:
    lines = [
        f"Applicant: {applicant_name}",
        f"Loan requested: Rs. {grouped(amount)} at {annual_rate}% a year for {months} months",
        f"Gross monthly salary: Rs. {grouped(gross_salary)}",
        f"Existing EMI: Rs. {grouped(existing_emi)}",
    ]
    if not slip_emi == report_emi == existing_emi:
        lines.append(f"  Salary slip shows Rs. {grouped(slip_emi)}, credit report shows "
                     f"Rs. {grouped(report_emi)}. Total entered by the officer.")
    lines += [f"New loan EMI: Rs. {grouped(new_emi)}",
              f"Total EMI: Rs. {grouped(existing_emi + new_emi)}", "", "Checks:"]
    lines += [f"- {r.rule} (policy clause {r.clause}): {r.input_value}. {STATUS[r.passed]}."
              for r in results]
    if notes:
        lines += ["", "To look into (written by AI, please check):"]
        lines += [f"- {note.strip()}" for note in notes]
    return "\n".join(lines + ["", "The decision is for the loan officer to make."])
