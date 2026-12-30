"""Policy rules in plain code. No LLM: the same input always gives the same answer.

Limits live here, and their wording in docs/sample_policy.md. Change both together.
"""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, ROUND_UP, Decimal

EMI_LIMIT = Decimal("0.40")


@dataclass
class RuleResult:
    rule: str
    input_value: str
    passed: bool
    clause: str


def calculate_emi(amount: Decimal, annual_rate: Decimal, months: int) -> Decimal:
    """Monthly payment for a loan where interest is charged on the remaining balance.

    annual_rate is a percentage, so 12 means 12% a year.
    """
    if annual_rate == 0:
        emi = amount / months
    else:
        rate = annual_rate / 12 / 100
        growth = (1 + rate) ** months
        emi = amount * rate * growth / (growth - 1)
    return emi.quantize(Decimal("0.01"), ROUND_HALF_UP)


def check_emi(gross_salary: Decimal, existing_emi: Decimal, new_emi: Decimal) -> RuleResult:
    ratio = (existing_emi + new_emi) / gross_salary
    # Round up for display, so a value just over 40% never shows as 40.00%.
    shown = (ratio * 100).quantize(Decimal("0.01"), ROUND_UP)
    return RuleResult(
        rule=f"Existing and new EMI together are at most {EMI_LIMIT:.0%} of gross salary",
        input_value=f"{shown}%",
        passed=ratio <= EMI_LIMIT,
        clause="4.1",
    )
