import re

import pytest

LOAN = {"salary": 40000, "existing_emi": 12000, "amount": 100000, "annual_rate": 12, "months": 24}


def test_page_and_its_files(app_client):
    page = app_client.get("/")
    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-cache"
    assert "default-src 'self'" in page.headers["content-security-policy"]
    files = re.findall(r'(?:src|href)="(/[^"]+)"', page.text)
    assert files
    for file in files:
        response = app_client.get(file)
        assert response.status_code == 200, file
        if file.endswith(".js"):  # a browser refuses to run anything else
            assert response.headers["content-type"].startswith("text/javascript")


def test_website_does_not_hide_the_api_or_other_files(app_client):
    assert app_client.get("/health").json() == {"status": "ok"}
    assert app_client.get("/applications").status_code == 401
    assert app_client.get("/policy").status_code == 401
    for path in ("/nothing", "/../package.json", "/%2e%2e/%2e%2e/requirements.txt"):
        assert app_client.get(path).status_code == 404


def test_calculator_uses_the_review_rule(app_client):
    result = app_client.post("/emi-check", json=LOAN).json()
    assert result["new_emi"] == "4707.35"
    assert result["share"] == "41.77"
    assert result["largest_loan"] == "84900"


@pytest.mark.parametrize("change", [
    {"salary": 0}, {"amount": 0}, {"months": 0}, {"months": 361}, {"annual_rate": 51}, {"existing_emi": -1}])
def test_calculator_refuses_impossible_numbers(app_client, change):
    assert app_client.post("/emi-check", json=LOAN | change).status_code == 422


def test_officer_can_read_the_policy(sign_in):
    clauses = sign_in("officer1", "officer").get("/policy").json()
    assert {"number": "2.1", "section": "Documents", "text": "Every application must include a salary slip."} in clauses
