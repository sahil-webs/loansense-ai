"""Policy rules in plain code. No LLM: the same input always gives the same answer.

Limits live here, and their wording in docs/sample_policy.md. Change both together.
"""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, ROUND_UP, Decimal

EMI_LIMIT = Decimal("0.40")
MINIMUM_SCORE = 700


@dataclass
class RuleResult:
    rule: str
    input_value: str
    passed: bool | None  # None: there is nothing to judge, such as no credit history
    clause: str


def grouped(amount: Decimal) -> str:
    """Write an amount the Indian way: 1,00,000.00 and not 100,000.00."""
    whole, paise = f"{amount:.2f}".split(".")
    start, last = whole[:-3], whole[-3:]
    pairs = []
    while start:
        pairs.insert(0, start[-2:])
        start = start[:-2]
    return ",".join([*pairs, last]) + "." + paise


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


def check_score(score: int | None) -> RuleResult:
    """score is None for someone who never had a loan or credit card. That is not a bad score."""
    return RuleResult(
        rule=f"Credit score is at least {MINIMUM_SCORE}",
        input_value="No credit history" if score is None else str(score),
        passed=None if score is None else score >= MINIMUM_SCORE,
        clause="4.3",
    )


def check_overdue(overdue: Decimal) -> RuleResult:
    return RuleResult(
        rule="No loan payment is overdue now",
        input_value=f"Rs. {grouped(overdue)} overdue",
        passed=overdue == 0,
        clause="4.4",
    )


def largest_loan(gross_salary: Decimal, existing_emi: Decimal, annual_rate: Decimal, months: int) -> Decimal:
    """The largest loan that keeps all EMIs within the limit, rounded down to Rs. 100."""
    room = gross_salary * EMI_LIMIT - existing_emi
    if room <= 0:
        return Decimal(0)
    per_lakh = calculate_emi(Decimal(100000), annual_rate, months)
    amount = room / per_lakh * 100000 // 100 * 100
    # per_lakh is rounded to a paisa, so the result can be a step too high.
    while amount > 0 and calculate_emi(amount, annual_rate, months) > room:
        amount -= 100
    return amount
