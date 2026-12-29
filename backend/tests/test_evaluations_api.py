"""Contract tests for /api/v1/evaluations."""
import time
import uuid
from dataclasses import asdict

import pytest
from fastapi.testclient import TestClient

from app.models.domain.domain import DealProfile
from app.services.calc.verdict_service import (
    refresh_deal_calculations,
)

URL = "/api/v1/evaluations"

FILLED = {
    "property": {"state": "Texas", "asset_type": "Single-Family", "sq_ft": 1500, "year_built": 1995, "market_phase": "Expansion"},
    "purchase_price": 200000,
    "financing": {"purchase_mode": "financed", "mode": "LTV %", "ltv_pct": 75, "interest_rate_pct": 7.0, "term_years": 30, "closing_costs_pct": 3},
    "income": {"monthly_rent": 2400, "monthly_other_income": 50, "vacancy_pct": 6},
    "expenses": {
        "annual_property_taxes": 3000, "annual_insurance": 1200, "monthly_hoa": 0,
        "monthly_property_management": 200, "monthly_maintenance_reserve": 100,
        "monthly_owner_paid_utilities": 0, "monthly_other_expenses": 25,
    },
    "rent_ready_repairs": 1500,
}


def _user(client: TestClient) -> dict:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": f"{uuid.uuid4().hex}@example.com", "display_name": "T", "password": "securepassword"},
    )
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


@pytest.fixture(name="h")
def h_fixture(client):
    return _user(client)


def _create(client, h, name="Oak", address="1 Oak St") -> dict:
    r = client.post(URL, headers=h, json={"name": name, "address": address})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def _put(client, h, id_, rev, inputs, **extra):
    return client.put(f"{URL}/{id_}", headers=h, json={"expected_revision": rev, "inputs": inputs, **extra})


def _expected(inputs: dict, mode="LTV %") -> dict:
    """Build results independently from DealProfile + refresh_deal_calculations."""
    p = DealProfile()
    p.property_details.address = "1 Oak St"
    p.property_details.state = inputs["property"]["state"]
    p.property_details.sq_ft = inputs["property"]["sq_ft"]
    p.property_details.year_built = inputs["property"]["year_built"]
    p.acquisition_details.purchase_price = inputs["purchase_price"]
    f, i, e = inputs["financing"], inputs["income"], inputs["expenses"]
    c = p.capital_markets_details
    c.ltv_pct, c.interest_rate_pct = f["ltv_pct"], f["interest_rate_pct"]
    c.term_years, c.closing_costs_pct = f["term_years"], f["closing_costs_pct"]
    c.down_payment = f.get("down_payment", 0.0)
    c.closing_costs_explicit = True
    p.other_details["wizard_financing_mode"] = mode
    p.other_details["wizard_purchase_mode"] = f.get("purchase_mode")
    v = p.verdict_inputs
    v.monthly_rent, v.monthly_other_income = i["monthly_rent"], i["monthly_other_income"]
    v.rent_ready_repairs = inputs["rent_ready_repairs"]
    for k, val in e.items():
        setattr(p.expense_line_items, k, val)
    pd = p.property_details
    pd.vacancy_override = pd.vacancy_override_pct = i["vacancy_pct"]
    pd.vacancy_is_override = True
    v.vacancy_pct = i["vacancy_pct"]
    refresh_deal_calculations(p)
    return asdict(p)


def _assert_matches(results: dict, exp: dict):
    vo, cm = exp["verdict_outputs"], exp["capital_markets_details"]
    o = results["outputs"]
    for k in ("effective_gross_income", "noi", "annual_operating_expenses", "monthly_cash_flow",
              "dscr", "cap_rate", "cash_on_cash_return", "total_cash_required"):
        assert o[k] == vo[k], k
    for k in ("loan_amount", "down_payment", "closing_costs", "monthly_payment", "annual_debt_service"):
        assert results["financing"][k] == cm[k], k
    # Status vocabulary is the single engine's (ADR-2); legacy Pass/Caution/Fail is not compared.
    assert results["verdict"]["status"] in {"pass", "fail", "investigate"}


def test_create_and_get(client, h):
    d = _create(client, h)
    assert d["revision"] == 1 and d["current_step"] == "property" and d["name"] == "Oak"
    assert d["inputs"]["property"]["address"] == "1 Oak St"
    assert d["results"]["engine_version"]
    r = client.get(f"{URL}/{d['id']}", headers=h)
    assert r.status_code == 200
    assert r.json()["data"] == d
    assert r.json()["success"] is True


@pytest.mark.parametrize("body", [
    {"name": "", "address": "x"}, {"name": "x", "address": ""},
    {"name": "x" * 121, "address": "x"}, {"name": "x", "address": "x" * 301},
    {"name": "x"}, {"name": "x", "address": "y", "extra": 1},
])
def test_create_invalid(client, h, body):
    assert client.post(URL, headers=h, json=body).status_code == 422


def test_requires_auth(client):
    assert client.get(URL).status_code in (401, 403)


def test_list_counts_order_and_exclusions(client, h):
    a = _create(client, h, "A")
    b = _create(client, h, "B")
    assert _put(client, h, a["id"], 1, FILLED).status_code == 200  # A touched last
    body = client.get(URL, headers=h).json()["data"]
    assert [s["name"] for s in body["items"]] == ["A", "B"]
    assert body["counts"] == {"total": 2, "incomplete": 1, "by_status": {"analysis": 2, "under_contract": 0, "closed": 0, "rejected": 0}, "unread_leads": 0}
    assert [s["complete"] for s in body["items"]] == [True, False]
    assert set(body["items"][0]) == {"id", "name", "address", "current_step", "complete", "updated_at", "revision", "archived", "status", "lead_received_at", "lead_unread", "strategy", "latest_analysis_at"}
    # soft-deleted and archived deals are not listed
    # ADR-9: /deals refuses evaluation deals, so archive directly in the test database.
    from sqlmodel import Session

    from app.database import get_db
    from app.models.db.deal import Deal
    from tests.conftest import test_engine

    with Session(test_engine) as session:
        session.get(Deal, b["id"]).archived = True
        session.commit()
    assert client.post(f"/api/v1/deals/{b['id']}/archive", headers=h).status_code == 409
    body = client.get(URL, headers=h).json()["data"]
    assert [s["name"] for s in body["items"]] == ["A"]
    assert body["counts"]["total"] == 1


def test_list_ignores_non_evaluation_deals(client, h):
    client.post("/api/v1/deals", headers=h, json={"address": "x", "asset_type": None, "deal_data": {"a": 1}})
    assert client.get(URL, headers=h).json()["data"]["counts"]["total"] == 0


def test_put_valid_bumps_revision_and_syncs_columns(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, {**FILLED, "property": {**FILLED["property"], "address": "9 Elm", "asset_type": "Condo"}},
             current_step="income")
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["revision"] == 2 and data["current_step"] == "income"
    assert data["inputs"]["property"]["address"] == "9 Elm"
    deal = client.get(f"/api/v1/deals/{d['id']}", headers=h).json()["data"]
    assert deal["address"] == "9 Elm" and deal["asset_type"] == "Condo"
    assert client.get(f"{URL}/{d['id']}", headers=h).json()["data"] == data


def test_put_partial_keeps_other_values(client, h):
    d = _create(client, h)
    _put(client, h, d["id"], 1, FILLED)
    r = _put(client, h, d["id"], 2, {"income": {"monthly_rent": 3000}})
    data = r.json()["data"]
    assert data["inputs"]["income"]["monthly_rent"] == 3000
    assert data["inputs"]["income"]["monthly_other_income"] == 50
    assert data["inputs"]["purchase_price"] == 200000


def test_put_invalid_422_field_level(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, {"income": {"vacancy_pct": 150}, "purchase_price": -5})
    assert r.status_code == 422
    fields = {e["field"] for e in r.json()["error"]["detail"]}
    assert any(f.endswith("vacancy_pct") for f in fields)
    assert any(f.endswith("purchase_price") for f in fields)
    assert client.get(f"{URL}/{d['id']}", headers=h).json()["data"]["revision"] == 1


def test_put_unknown_field_422(client, h):
    d = _create(client, h)
    assert _put(client, h, d["id"], 1, {"nope": 1}).status_code == 422
    r = client.put(f"{URL}/{d['id']}", headers=h, json={"expected_revision": 1, "inputs": {}, "zzz": 1})
    assert r.status_code == 422
    assert _put(client, h, d["id"], 0, {}).status_code == 422
    assert _put(client, h, d["id"], 1, {}, current_step="bogus").status_code == 422


def test_put_stale_revision_409(client, h):
    d = _create(client, h)
    assert _put(client, h, d["id"], 1, FILLED).status_code == 200
    r = _put(client, h, d["id"], 1, FILLED)
    assert r.status_code == 409
    error = r.json()["error"]
    assert error["code"] == "REVISION_CONFLICT"
    assert error["detail"][0]["current_revision"] == 2
    assert error["detail"][0]["expected_revision"] == 1


def test_duplicate_is_independent(client, h):
    d = _create(client, h)
    _put(client, h, d["id"], 1, FILLED)
    r = client.post(f"{URL}/{d['id']}/duplicate", headers=h)
    assert r.status_code == 200
    c = r.json()["data"]
    assert c["id"] != d["id"] and c["revision"] == 1 and c["name"] == "Oak (copy)"
    orig = client.get(f"{URL}/{d['id']}", headers=h).json()["data"]
    assert c["inputs"] == orig["inputs"]
    assert _put(client, h, c["id"], 1, {"income": {"monthly_rent": 1}}).status_code == 200
    after = client.get(f"{URL}/{d['id']}", headers=h).json()["data"]
    assert after == orig
    assert client.get(URL, headers=h).json()["data"]["counts"]["total"] == 2


def test_ownership(client, h):
    other = _user(client)
    d = _create(client, h)
    assert client.get(f"{URL}/{d['id']}", headers=other).status_code == 404
    assert _put(client, other, d["id"], 1, FILLED).status_code == 404
    assert client.post(f"{URL}/{d['id']}/duplicate", headers=other).status_code == 404
    assert client.get(URL, headers=other).json()["data"]["counts"]["total"] == 0
    assert client.get(f"{URL}/{d['id']}", headers=h).json()["data"]["revision"] == 1


def test_regression_financed(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, FILLED).json()["data"]
    _assert_matches(r["results"], _expected(FILLED))
    assert r["results"]["outputs"]["noi"] is not None


CASH_INPUTS = {
    **FILLED,
    "financing": {"purchase_mode": "cash", "closing_costs_pct": 3},
}


def test_cash_purchase_complete_without_loan_inputs(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, CASH_INPUTS)
    assert r.status_code == 200, r.text
    res = r.json()["data"]["results"]
    assert res["complete"] is True and res["missing_fields"] == []
    o = res["outputs"]
    assert res["financing"]["loan_amount"] == 0
    assert res["financing"]["monthly_payment"] == 0
    # closing costs and rent-ready repairs still gate initial cash
    assert o["total_cash_required"] == 200000 + 6000 + 1500
    assert r.json()["data"]["inputs"]["financing"]["purchase_mode"] == "cash"


def test_cash_dscr_not_applicable(client, h):
    d = _create(client, h)
    res = _put(client, h, d["id"], 1, CASH_INPUTS).json()["data"]["results"]
    assert res["output_states"]["dscr"] == "not_applicable"
    assert res["outputs"]["dscr"] is None


def test_mode_switch_keeps_loan_inputs_ignored(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, FILLED)
    fin = _put(client, h, d["id"], 2, {"financing": {"purchase_mode": "cash"}}).json()["data"]
    assert fin["results"]["complete"] is True
    assert fin["results"]["financing"]["loan_amount"] == 0
    assert fin["inputs"]["financing"]["ltv_pct"] == 75  # retained, ignored
    back = _put(client, h, d["id"], 3, {"financing": {"purchase_mode": "financed"}}).json()["data"]
    assert back["results"]["financing"]["loan_amount"] == 150000


def test_mode_switch_round_trip_down_payment_mode(client, h):
    d = _create(client, h)
    dp = {**FILLED, "financing": {**FILLED["financing"], "mode": "Down Payment $", "down_payment": 50000}}
    _put(client, h, d["id"], 1, dp)
    cash = _put(client, h, d["id"], 2, {"financing": {"purchase_mode": "cash"}}).json()["data"]
    assert cash["inputs"]["financing"]["down_payment"] == 50000
    back = _put(client, h, d["id"], 3, {"financing": {"purchase_mode": "financed"}}).json()["data"]
    assert back["results"]["financing"]["loan_amount"] == 150000
    assert back["results"]["financing"]["down_payment"] == 50000


def test_unset_purchase_mode_is_missing(client, h):
    d = _create(client, h)
    no_mode = {**FILLED, "financing": {k: v for k, v in FILLED["financing"].items() if k != "purchase_mode"}}
    res = _put(client, h, d["id"], 1, no_mode).json()["data"]["results"]
    assert "purchase_mode" in res["missing_fields"]
    assert "purchase_mode" in res["missing_fields_by_step"]["financing"]


def test_new_evaluation_has_no_placeholder_purchase_price(client, h):
    d = _create(client, h)
    assert d["inputs"]["purchase_price"] is None
    assert d["results"]["complete"] is False
    assert "purchase_price" in d["results"]["missing_fields"]
    assert "purchase_price" in d["results"]["missing_fields_by_step"]["property"]
    assert d["results"]["financing"]["loan_amount"] is None


def test_regression_zero_vacancy(client, h):
    inp = {**FILLED, "income": {**FILLED["income"], "vacancy_pct": 0}}
    d = _create(client, h)
    data = _put(client, h, d["id"], 1, inp).json()["data"]
    _assert_matches(data["results"], _expected(inp))
    assert data["inputs"]["income"]["vacancy_pct"] == 0
    assert data["inputs"]["income"]["vacancy_is_override"] is True


def test_regression_down_payment_mode(client, h):
    fin = {**FILLED["financing"], "mode": "Down Payment $", "down_payment": 60000}
    inp = {**FILLED, "financing": fin}
    d = _create(client, h)
    data = _put(client, h, d["id"], 1, inp).json()["data"]
    _assert_matches(data["results"], _expected({**inp, "financing": {**fin}}, mode="Down Payment $"))
    assert data["results"]["financing"]["down_payment"] == 60000
    assert data["inputs"]["financing"]["mode"] == "Down Payment $"


def test_unavailable_values_are_null_not_zero(client, h):
    d = _create(client, h)
    res = _put(client, h, d["id"], 1, {"purchase_price": None}).json()["data"]
    assert res["inputs"]["purchase_price"] is None
    r = res["results"]
    for k in ("dscr", "monthly_cash_flow", "cap_rate", "cash_on_cash_return", "total_cash_required"):
        assert r["outputs"][k] is None
    for k in r["financing"]:
        assert r["financing"][k] is None
    assert "purchase_price" in r["missing_fields_by_step"]["property"]


def test_completeness_flag_and_missing_fields(client, h):
    d = _create(client, h)
    r = client.get(f"{URL}/{d['id']}", headers=h).json()["data"]["results"]
    assert r["complete"] is False
    assert set(r["missing_fields_by_step"]) == {"property", "income", "financing", "expenses"}
    assert "monthly_rent" in r["missing_fields"]
    data = _put(client, h, d["id"], 1, FILLED).json()["data"]
    assert data["results"]["complete"] is True
    assert data["results"]["missing_fields"] == []
    summary = client.get(URL, headers=h).json()["data"]["items"][0]
    assert summary["complete"] is data["results"]["complete"]


def test_results_fast(client, h):
    d = _create(client, h)
    _put(client, h, d["id"], 1, FILLED)
    t = time.perf_counter()
    assert client.get(f"{URL}/{d['id']}", headers=h).status_code == 200
    assert time.perf_counter() - t < 0.5


def test_errors_have_no_traceback_or_paths(client, h):
    d = _create(client, h)
    bodies = [
        client.get(f"{URL}/missing", headers=h),
        _put(client, h, d["id"], 1, {"purchase_price": "abc"}),
        _put(client, h, d["id"], 7, {}),
        client.post(f"{URL}/missing/duplicate", headers=h),
        client.post(URL, headers=h, json={}),
    ]
    for r in bodies:
        assert r.status_code >= 400
        assert "Traceback" not in r.text and ".py" not in r.text and "/Users" not in r.text


# --- D-1: unsent financing defaults are echoed as null (Q-1) ---
_FIN = ("interest_rate_pct", "term_years", "closing_costs_pct")


def _fin_view(client, h, id_):
    return client.get(f"{URL}/{id_}", headers=h).json()["data"]


def test_fresh_evaluation_echoes_null_for_unconfirmed_financing_defaults(client, h):
    d = _create(client, h)
    fin = _fin_view(client, h, d["id"])["inputs"]["financing"]
    assert all(fin[k] is None for k in _FIN)


def test_saved_default_values_echo_back_and_leave_missing(client, h):
    d = _create(client, h)
    body = {"financing": {"purchase_mode": "financed", "interest_rate_pct": 7.5, "term_years": 30, "closing_costs_pct": 3}}
    r = _put(client, h, d["id"], d["revision"], body).json()["data"]
    assert [r["inputs"]["financing"][k] for k in _FIN] == [7.5, 30, 3]
    missing = r["results"]["missing_fields"]
    assert not {"annual_interest_rate_pct", "term_years", "closing_costs"} & set(missing)


def test_explicit_zero_echoes_zero_not_null(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], d["revision"], {"financing": {"interest_rate_pct": 0, "closing_costs_pct": 0}}).json()["data"]
    fin = r["inputs"]["financing"]
    assert (fin["interest_rate_pct"], fin["closing_costs_pct"], fin["term_years"]) == (0, 0, None)


def test_legacy_profile_without_flags_echoes_null():
    from app.models.domain.serialization import deal_from_record
    from app.services import evaluation_service as svc
    p = deal_from_record({"capital_markets_details": {"interest_rate_pct": 7.5, "term_years": 30, "closing_costs_pct": 3}})
    fin = svc.detail_inputs_view(p)["financing"]
    assert all(fin[k] is None for k in _FIN)
    assert svc.inputs_view(p)["financing"]["interest_rate_pct"] == 7.5  # snapshot view unchanged


def test_h1_create_rejects_blank_name_or_address(client):
    h = _user(client)
    for body in ({"name": "   ", "address": "1 A St"}, {"name": "A", "address": "   "}):
        assert client.post("/api/v1/evaluations", headers=h, json=body).status_code == 422, body
    d = client.post("/api/v1/evaluations", headers=h, json={"name": "  A  ", "address": " 1 A St "}).json()["data"]
    assert d["name"] == "A"
