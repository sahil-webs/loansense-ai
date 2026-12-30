"""Put every case in data/cases through the app, from the upload to the results of the rules."""
import pytest

from data.cases import ALL, ASK, CASES, LOOK, OK, guide

RESULT = {True: OK, False: LOOK, None: ASK}


def upload(client, path, file, **form):
    url = f"{path}/credit-report" if "report" in file.name else f"{path}/documents"
    return client.post(url, files={"file": (file.name, file.read_bytes())}, data=form)


@pytest.mark.parametrize("case", ALL, ids=lambda case: case.folder)
def test_case_gives_the_expected_results(sign_in, case):
    client = sign_in("officer1", "officer")
    loan = {"applicant_name": case.applicant, "amount": case.amount, "annual_rate": case.rate, "months": case.months}
    path = f"/applications/{client.post('/applications', json=loan).json()['id']}"
    folder = CASES / case.folder
    for wrong in folder.glob("wrong_*"):
        assert upload(client, path, wrong, consent=True).status_code == 409
    for name in ("salary_slip", "credit_report"):
        [file] = folder.glob(f"{name}.*")
        response = upload(client, path, file, consent=True)
        assert response.status_code == 201, response.text

    fields = {field["name"]: field for field in response.json()["fields"]}
    typed = {}
    if case.slip_unread:
        assert fields["gross_salary"]["value"] is None and fields["loan_emi"]["value"] is None
        typed = {"gross_salary": case.slip.gross_salary, "loan_emi": case.slip.loan_emi}
    else:
        assert float(fields["gross_salary"]["value"]) == case.slip.gross_salary
        assert float(fields["loan_emi"]["value"]) == case.slip.loan_emi
    if case.total_emi:
        assert fields["existing_emi"]["value"] is None  # the app asks and does not guess
        typed["existing_emi"] = case.total_emi
    for name in case.unsure:
        assert fields[name]["needs_check"]
        typed[name] = {"report_emi": case.slip.loan_emi, "overdue": 0}[name]
        assert float(fields[name]["value"]) == typed[name]
    for name, value in typed.items():
        response = client.patch(f"/fields/{fields[name]['id']}", json={"value": str(value)})
        assert response.status_code == 200, response.text
    assert [field["name"] for field in response.json()["fields"] if field["needs_check"]] == []

    response = client.post(f"{path}/review")
    assert response.status_code == 200, response.text
    results = response.json()["rule_results"]
    assert results[0]["input_value"] == case.share
    assert [RESULT[result["passed"]] for result in results] == [case.emi, case.score, case.overdue]


def test_the_guide_matches_the_cases():
    assert (CASES / "README.md").read_text(encoding="utf-8") == guide()
