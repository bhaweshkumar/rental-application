"""results.projection and inputs.projection (Amendment A1: REQ-006, REQ-007, REQ-010)."""
import pytest

from tests.test_evaluation_decisions_api import FILLED, URL, _create, _filled, _put, h_fixture  # noqa: F401

h = h_fixture
FIELDS = ["holding_period_years", "rent_growth_pct", "expense_growth_pct", "discount_rate_pct", "exit_cap_rate_pct"]
SENT = {"holding_period_years": 7, "rent_growth_pct": 4, "expense_growth_pct": 2.5, "discount_rate_pct": 8, "exit_cap_rate_pct": 6}


def _get(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]


def test_defaults_and_sources_financed(client, h):
    eid, _ = _filled(client, h)
    p = _get(client, h, eid)["results"]["projection"]
    assert p["status"] == "available" and p["reasons"] == []
    assert {k: v["value"] for k, v in p["assumptions"].items()} == {
        "holding_period_years": 5, "rent_growth_pct": 3.0, "expense_growth_pct": 2.0,
        "discount_rate_pct": 5.0, "exit_cap_rate_pct": 5.0}
    assert {v["source"] for v in p["assumptions"].values()} == {"default"}
    assert len(p["years"]) == 5 and p["years"][0]["debt_service"] > 0
    assert p["outstanding_loan_principal"] > 0 and p["selling_costs_included"] is False
    assert p["net_present_value"] is not None and p["irr_pct"] is not None


def test_saved_overrides_and_null_reverts(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"projection": {"holding_period_years": 7, "exit_cap_rate_pct": 6}}).json()["data"]
    a = r["results"]["projection"]["assumptions"]
    assert a["holding_period_years"] == {"value": 7, "source": "saved"}
    assert a["rent_growth_pct"]["source"] == "default" and len(r["results"]["projection"]["years"]) == 7
    assert r["inputs"]["projection"] == dict.fromkeys(FIELDS) | {"holding_period_years": 7, "exit_cap_rate_pct": 6}
    r = _put(client, h, eid, r["revision"], {"projection": {"holding_period_years": None}}).json()["data"]
    assert r["results"]["projection"]["assumptions"]["holding_period_years"] == {"value": 5, "source": "default"}
    r = _put(client, h, eid, r["revision"], {"projection": {"exit_cap_rate_pct": None}}).json()["data"]
    assert r["inputs"]["projection"] == dict.fromkeys(FIELDS)


def test_cash_purchase_has_no_debt_or_payoff(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"financing": {"purchase_mode": "cash"}}).json()["data"]["results"]["projection"]
    assert r["status"] == "available"
    assert all(y["debt_service"] == 0 for y in r["years"]) and r["outstanding_loan_principal"] == 0


@pytest.mark.parametrize("years", [1, 10])
def test_holding_period_bounds(client, h, years):
    eid, rev = _filled(client, h)
    p = _put(client, h, eid, rev, {"projection": {"holding_period_years": years}}).json()["data"]["results"]["projection"]
    assert len(p["years"]) == years and p["status"] in ("available", "unavailable")


def test_unknown_rent_is_unavailable_not_zero(client, h):
    d = _create(client, h)
    p = _get(client, h, d["id"])["results"]["projection"]
    assert p["status"] == "unavailable" and p["years"] == []
    assert any("gross rent" in r for r in p["reasons"])
    assert p["net_present_value"] is None and p["irr_pct"] is None and p["initial_cash_required"] is None


@pytest.mark.parametrize("bad", [
    {"holding_period_years": 0}, {"holding_period_years": 11}, {"holding_period_years": 2.5},
    {"rent_growth_pct": 101}, {"expense_growth_pct": -1}, {"rent_growth_pct": -2}, {"discount_rate_pct": -1},
    {"discount_rate_pct": 101}, {"exit_cap_rate_pct": 0}, {"exit_cap_rate_pct": 101}, {"bogus": 1},
])
def test_invalid_values_422(client, h, bad):
    eid, rev = _filled(client, h)
    assert _put(client, h, eid, rev, {"projection": bad}).status_code == 422


def test_corrupt_saved_value_does_not_500(client, h):
    from sqlalchemy.orm.attributes import flag_modified
    from sqlmodel import Session

    from app.models.db import Deal
    from tests.conftest import test_engine

    eid, _ = _filled(client, h)
    with Session(test_engine) as db:
        deal = db.get(Deal, eid)
        deal.deal_data["other_details"]["projection"] = {"exit_cap_rate_pct": 0}
        flag_modified(deal, "deal_data")
        db.commit()
    r = client.get(f"{URL}/{eid}", headers=h)
    assert r.status_code == 200 and r.json()["data"]["results"]["projection"]["status"] == "invalid"


def test_completeness_and_verdict_unchanged_by_projection(client, h):
    eid, rev = _filled(client, h)
    before = _get(client, h, eid)["results"]
    r = _put(client, h, eid, rev, {"projection": SENT}).json()["data"]["results"]
    for k in ("complete", "missing_fields", "missing_fields_by_step", "verdict", "criteria_results", "outputs", "financing"):
        assert r[k] == before[k]
    d = _create(client, h)
    _put(client, h, d["id"], 1, {"projection": SENT})
    assert _get(client, h, d["id"])["results"]["complete"] is False


def test_noop_keeps_revision(client, h):
    eid, rev = _filled(client, h)
    rev = _put(client, h, eid, rev, {"projection": {"holding_period_years": 6}}).json()["data"]["revision"]
    r = _put(client, h, eid, rev, {"projection": {"holding_period_years": 6}}).json()["data"]
    assert r["revision"] == rev


def _save(client, h, eid, rev):
    import uuid
    return client.post(f"{URL}/{eid}/analyses", headers=h, json={"expected_revision": rev, "operation_id": str(uuid.uuid4())})


def test_snapshot_carries_projection_and_saved_inputs_only_when_saved(client, h):
    eid, rev = _filled(client, h)
    plain = _save(client, h, eid, rev).json()["data"]["payload"]
    assert plain["schema_version"] == 2 and plain["results"]["projection"]["status"] == "available"
    assert "projection" not in plain["inputs"]["evaluation"]
    rev = _get(client, h, eid)["revision"]
    _put(client, h, eid, rev, {"projection": {"holding_period_years": 7, "discount_rate_pct": 8}})
    rev = _get(client, h, eid)["revision"]
    snap = _save(client, h, eid, rev).json()["data"]
    p = snap["payload"]
    assert p["inputs"]["evaluation"]["projection"] == {"holding_period_years": 7, "discount_rate_pct": 8}
    assert len(p["results"]["projection"]["years"]) == 7
    assert client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]["payload"] == p


def test_legacy_snapshot_without_projection_reopens_unchanged(client, h):
    import copy

    from sqlalchemy import update
    from sqlmodel import Session

    from app.models.db.analysis_snapshot import AnalysisSnapshot
    from tests.conftest import test_engine

    eid, rev = _filled(client, h)
    snap = _save(client, h, eid, rev).json()["data"]
    old = copy.deepcopy(snap["payload"])
    del old["results"]["projection"]
    with Session(test_engine) as sess:
        sess.execute(update(AnalysisSnapshot).where(AnalysisSnapshot.id == snap["id"]).values(payload=old))
        sess.commit()
    assert client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]["payload"] == old


def test_snapshot_projection_is_deterministic(client, h):
    eid, rev = _filled(client, h)
    a = _save(client, h, eid, rev).json()["data"]["payload"]["results"]["projection"]
    b = _save(client, h, eid, rev).json()["data"]["payload"]["results"]["projection"]
    assert a == b


def test_block_matches_direct_services_for_known_financed_case(client, h):
    from rental_platform.models import DcfAssumptions, ProformaAssumptions
    from rental_platform.services.dcf_service import calculate_dcf
    from rental_platform.services.proforma_service import generate_proforma
    from rental_platform.services.verdict_service import calculate_monthly_payment

    eid, _ = _filled(client, h)
    r = _get(client, h, eid)["results"]
    p = r["projection"]
    loan, ds = 150000.0, calculate_monthly_payment(150000.0, annual_rate_pct=7.0, term_years=30) * 12
    gpr, egi = (2400 + 50) * 12, (2400 + 50) * 12 * 0.94
    rows = generate_proforma(gpr, r["outputs"]["annual_operating_expenses"], 6, ds, ProformaAssumptions(5, 3.0, 2.0))
    cash = r["outputs"]["total_cash_required"]
    d = calculate_dcf(rows, DcfAssumptions(5, 5.0, 5.0), cash, loan, 7.0, 30)
    assert p["purchase_mode"] == "financed" and d.status == "available"
    assert p["net_present_value"] == pytest.approx(d.net_present_value)
    assert p["irr_pct"] == pytest.approx(d.irr_pct)
    assert p["terminal_sale_value"] == pytest.approx(d.terminal_sale_value)
    assert p["outstanding_loan_principal"] == pytest.approx(d.outstanding_loan_principal)
    assert p["years"][0]["effective_gross_income"] == pytest.approx(egi)


def test_financed_unconfirmed_rate_is_unavailable_without_zero_debt(client, h):
    d = _create(client, h)
    fin = {"purchase_mode": "financed", "mode": "LTV %", "ltv_pct": 75}
    r = _put(client, h, d["id"], 1, {k: v for k, v in FILLED.items() if k != "financing"} | {"financing": fin}).json()["data"]
    p = r["results"]["projection"]
    assert p["status"] == "unavailable" and p["years"] == [] and any("debt service" in x for x in p["reasons"])


def test_matured_loan_is_financed_with_zero_principal(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"financing": FILLED["financing"] | {"term_years": 5}}).json()["data"]
    r = _put(client, h, eid, r["revision"], {"projection": {"holding_period_years": 5}}).json()["data"]
    p = r["results"]["projection"]
    assert p["purchase_mode"] == "financed" and p["outstanding_loan_principal"] == 0


def test_purchase_mode_cash_and_unknown(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"financing": {"purchase_mode": "cash"}}).json()["data"]
    assert r["results"]["projection"]["purchase_mode"] == "cash"
    assert _get(client, h, _create(client, h)["id"])["results"]["projection"]["purchase_mode"] is None


def test_identical_requests_give_identical_projection(client, h):
    eid, _ = _filled(client, h)
    assert _get(client, h, eid)["results"]["projection"] == _get(client, h, eid)["results"]["projection"]
