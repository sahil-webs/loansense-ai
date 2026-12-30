import pandas as pd
import pytest

from ml.features import DESCRIPTIONS, make_features
from ml.predict import demo_people, load


def person(**changes):
    row = {"limit_bal": 10000, "sex": 1, "age": 30}
    for m in range(1, 7):
        row |= {f"pay_{m}": 0, f"bill_amt{m}": 1000, f"pay_amt{m}": 500}
    return pd.DataFrame([row | changes])


def test_features():
    f = make_features(person(pay_1=2, pay_3=3, pay_4=-1, bill_amt1=4000)).iloc[0]
    assert (f.late_now, f.late_worst, f.late_count) == (2, 3, 2)
    assert (f.used_now, f.bill_growth) == (0.4, 0.3)
    assert f.paid_share == pytest.approx(3000 / 9000)


def test_no_bills_does_not_divide_by_zero():
    f = make_features(person(**{f"bill_amt{m}": 0 for m in range(1, 7)})).iloc[0]
    assert f.paid_share == 1
    assert not f.isna().any()


def test_model_does_not_use_personal_details():
    names = load()[0].feature_names
    assert names == list(DESCRIPTIONS) == list(make_features(person()).columns)
    assert not {"sex", "age", "education", "marriage"} & set(names)


def test_demo_people_have_a_risk_and_reasons():
    people = demo_people()
    assert len(people) == 12
    for p in people:
        assert 0 < p["risk"] < 1
        assert p["flagged"] == (p["risk"] >= p["threshold"])
        assert len(p["reasons"]) == 4


def test_only_officers_see_the_demo(app_client, sign_in):
    assert app_client.get("/risk-demo").status_code == 401
    assert sign_in("boss", "admin").get("/risk-demo").status_code == 403
    response = sign_in("officer1", "officer").get("/risk-demo")
    assert response.status_code == 200
    assert response.json()[0]["reasons"][0]["text"]
