"""Policy rules in plain code. No LLM: the same input always gives the same answer.

Limits live here, and their wording in docs/sample_policy.md. Change both together.
"""
from dataclasses import dataclass
from decimal import Decimal

EMI_LIMIT = Decimal("0.40")


@dataclass
class RuleResult:
    rule: str
    input_value: str
    passed: bool
    clause: str


def check_emi(gross_salary: Decimal, loan_emi: Decimal) -> RuleResult:
    ratio = loan_emi / gross_salary
    return RuleResult(
        rule=f"Existing EMI is at most {EMI_LIMIT:.0%} of gross salary",
        input_value=f"{ratio:.2%}",
        passed=ratio <= EMI_LIMIT,
        clause="4.1",
    )
