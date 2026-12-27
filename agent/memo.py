"""Fill in the loan memo from a template. An LLM can improve the wording later."""
from decimal import Decimal

from agent.rules import RuleResult


def write_memo(
    applicant_name: str,
    amount: Decimal,
    gross_salary: Decimal,
    loan_emi: Decimal,
    result: RuleResult,
) -> str:
    status = "Within limit" if result.passed else "Needs closer review"
    return (
        f"Applicant: {applicant_name}\n"
        f"Loan requested: Rs. {amount:,.2f}\n"
        f"Gross monthly salary: Rs. {gross_salary:,.2f}\n"
        f"Existing loan EMI: Rs. {loan_emi:,.2f}\n"
        f"Rule: {result.rule} (policy clause {result.clause})\n"
        f"Result: {result.input_value}. {status}.\n"
        "The EMI of the new loan is not included in this check.\n"
        "The decision is for the loan officer to make."
    )
