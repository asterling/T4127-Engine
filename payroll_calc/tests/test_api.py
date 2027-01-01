"""HTTP behavior for payroll, including Québec's separate claim system."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient

from payroll_calc.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_quebec_employee_deductions(client):
    response = client.post("/calculate", json={
        "province": "QC", "pay_period": 52, "gross_pay": "1000",
        "ytd_qpip": "442.80", "quebec_claim_amount": "20000",
    })
    assert response.status_code == 200
    payroll = response.json()
    assert payroll["qpp_total"] == "58.76"
    assert payroll["ei_premium"] == "13.00"
    assert payroll["qpip_premium"] == "0.10"
    assert "quebec_taxable_income" in payroll
    assert "QC" in {row["code"] for row in client.get("/provinces").json()}


def test_ontario_response_keeps_existing_fields(client):
    payroll = client.post("/calculate", json={
        "province": "ON", "pay_period": 52, "gross_pay": "1000",
    }).json()
    assert payroll["cpp_total"] == "55.50"
    assert payroll["bonus_tax"] is None
    assert "qpp_total" not in payroll
    assert "qpip_premium" not in payroll


def test_quebec_claims_are_not_cra_claim_codes(client):
    response = client.post("/calculate", json={
        "province": "QC", "pay_period": 52, "gross_pay": "1000", "provincial_claim_code": 2,
    })
    assert response.status_code == 422
    response = client.get("/claim-codes/qc")
    assert response.status_code == 400
    assert "quebec_claim_amount" in response.json()["detail"]
    assert client.get("/claim-codes/ON").status_code == 200


def test_quebec_has_only_federal_t4032_table(client):
    federal = client.get("/t4032/QC/52/federal.csv")
    assert federal.status_code == 200
    assert federal.text.startswith("From,Less than,CC 0,CC 1,")
    assert client.get("/t4032/QC/52/provincial.csv").status_code == 400


def test_qc_rejects_misspelled_history(client):
    response = client.post("/calculate", json={
        "province": "QC", "pay_period": 52, "gross_pay": "1000", "ytd_qpipp": "442.90",
    })
    assert response.status_code == 422
    assert "ytd_qpipp" in response.text


def test_qc_revenu_quebec_example_with_bonus_breakdown(client):
    response = client.post("/calculate", json={
        "province": "QC", "pay_period": 52, "gross_pay": "1500", "rpp_contributions": "100",
        "bonus": "4000", "bonus_deductions": "400",
    })
    assert response.status_code == 200
    assert response.json()["quebec_bonus_tax"] == "676.49"
    assert response.json()["qpp_total"] == "342.26"
