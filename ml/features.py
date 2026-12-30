"""Turn a customer's six months of card history into numbers for the model.

Month 1 is the newest (September 2005). The model predicts default in October 2005, so every
input is known before the outcome.
"""
import pandas as pd

MONTHS = range(1, 7)

# Feature name -> how to say it to a person
DESCRIPTIONS = {
    "credit_limit": "Credit limit",
    "late_now": "Months behind on payments now",
    "late_worst": "Most months behind in the last 6 months",
    "late_count": "Number of the last 6 months paid late",
    "used_now": "Share of the credit limit used now",
    "used_average": "Average share of the credit limit used",
    "bill_now": "Latest bill",
    "bill_growth": "Growth in the bill over 6 months, as a share of the limit",
    "paid_now": "Latest payment",
    "paid_average": "Average monthly payment",
    "paid_share": "Share of the bills that was paid",
}


def make_features(data: pd.DataFrame) -> pd.DataFrame:
    late = data[[f"pay_{m}" for m in MONTHS]].clip(lower=0)  # -2, -1 and 0 all mean "not late"
    bills = data[[f"bill_amt{m}" for m in MONTHS]]
    paid = data[[f"pay_amt{m}" for m in MONTHS]]
    limit = data["limit_bal"]
    total_bills = bills.clip(lower=0).sum(axis=1)
    return pd.DataFrame({
        "credit_limit": limit,
        "late_now": late["pay_1"],
        "late_worst": late.max(axis=1),
        "late_count": (late > 0).sum(axis=1),
        "used_now": bills["bill_amt1"] / limit,
        "used_average": bills.mean(axis=1) / limit,
        "bill_now": bills["bill_amt1"],
        "bill_growth": (bills["bill_amt1"] - bills["bill_amt6"]) / limit,
        "paid_now": paid["pay_amt1"],
        "paid_average": paid.mean(axis=1),
        # People with nothing to pay count as having paid everything.
        "paid_share": (paid.sum(axis=1) / total_bills.where(total_bills > 0)).fillna(1).clip(upper=1),
    }).astype(float)
