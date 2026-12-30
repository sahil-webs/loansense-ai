"""The risk model demo. It shows people from a public dataset, never our applicants.

The model needs six months of credit card history, which a loan application does not contain.
Scoring an applicant would mean inventing those numbers.
"""
from fastapi import APIRouter

from api.auth import Officer
from ml.features import DESCRIPTIONS
from ml.predict import demo_people

router = APIRouter()
MONEY = {"credit_limit", "bill_now", "paid_now", "paid_average"}
COUNTS = {"late_now", "late_worst", "late_count"}


def show(name: str, value: float) -> str:
    if name in MONEY:
        return f"NT$ {value:,.0f}"
    return f"{value:.0f}" if name in COUNTS else f"{value:.0%}"


@router.get("/risk-demo")
def risk_demo(_: Officer):
    people = demo_people()
    for person in people:
        person["reasons"] = [
            {"text": f"{DESCRIPTIONS[r['feature']]}: {show(r['feature'], r['value'])}",
             "raises_risk": r["raises_risk"]} for r in person["reasons"]]
    return people
