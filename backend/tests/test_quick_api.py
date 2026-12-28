"""POST /api/v1/evaluations/quick-analyze (REQ-1603)."""
from sqlmodel import Session, func, select

from app.models.db.analysis_snapshot import AnalysisSnapshot
from app.models.db.deal import Deal
from tests.test_evaluations_api import _user

URL = "/api/v1/evaluations/quick-analyze"
BODY = {"mode": "QUICK", "strategy": "ltr", "use_suggestions": True, "purchase_price": 200000,
        "monthly_rent": 2400, "monthly_expenses": 900, "purchase_mode": "financed", "down_payment": 50000}


def test_returns_envelope_and_stores_nothing(client, engine):
    h = _user(client)
    def counts():
        with Session(engine) as s:
            return s.exec(select(func.count()).select_from(Deal)).one(), s.exec(select(func.count()).select_from(AnalysisSnapshot)).one()
    before = counts()
    r = client.post(URL, headers=h, json=BODY)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert r.json()["success"] and d["complete"] and d["scope"] == "QUICK" and len(d["assumptions"]) == 5
    assert counts() == before


def test_requires_auth(client):
    assert client.post(URL, json=BODY).status_code in (401, 403)


def test_strategy_mode_and_strict_schema(client):
    h = _user(client)
    r = client.post(URL, headers=h, json=BODY | {"strategy": "flip"})
    assert r.status_code == 422 and "strategy_not_available" in r.text and "flip" in r.text
    r = client.post(URL, headers=h, json=BODY | {"mode": "FULL"})
    assert r.status_code == 422 and "mode_not_supported" in r.text
    assert client.post(URL, headers=h, json=BODY | {"bogus": 1}).status_code == 422
    assert client.post(URL, headers=h, json={k: v for k, v in BODY.items() if k != "use_suggestions"}).status_code == 422
    assert client.post(URL, headers=h, json=BODY | {"use_suggestions": "yes"}).status_code == 422
    assert client.post(URL, headers=h, json=BODY | {"monthly_rent": -1}).status_code == 422


def test_explicit_zero_rent_accepted(client):
    r = client.post(URL, headers=_user(client), json=BODY | {"monthly_rent": 0})
    assert r.status_code == 200 and r.json()["data"]["outputs"]["monthly_cash_flow"] is not None
