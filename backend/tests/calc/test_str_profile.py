"""STR required fields read from a stored profile (REQ-1203): financing rules come from the LTR Financing step."""
import pytest

from app.models.schemas.evaluations import EvaluationInputs
from app.services.calc.str_service import missing_fields, str_inputs_from_profile
from app.services.evaluation_service import apply_inputs, build_new_profile

STR_ALL = dict(
    adr=200, occupancy_pct=65, avg_stay_nights=3, cleaning_cost_per_turn=80, platform_fee_pct=3, management_pct=20,
    str_tax_pct=8, monthly_supplies=150, monthly_utilities=300, monthly_insurance=200, monthly_property_taxes=350,
    monthly_hoa=0, monthly_software=40, monthly_other_fixed=0, furnishing_cost=25000,
)
CASH = {"purchase_price": 300000, "property": {"state": "Texas"}, "financing": {"purchase_mode": "cash", "closing_costs_pct": 3}, "str": STR_ALL}
FINANCED = CASH | {"financing": {"purchase_mode": "financed", "ltv_pct": 80, "interest_rate_pct": 7, "term_years": 30, "closing_costs_pct": 3}}


def profile(inputs):
    return apply_inputs(build_new_profile("n", "1 Main St"), EvaluationInputs.model_validate(inputs))


def missing(inputs):
    return missing_fields(str_inputs_from_profile(profile(inputs)))


def test_new_profile_lists_every_unknown_without_ltr_only_fields():
    m = missing({})
    assert {"state", "purchase_price", "purchase_mode", "closing_costs_pct", "adr", "occupancy_pct", "avg_stay_nights", "furnishing_cost"} <= set(m)
    assert not {"sq_ft", "year_built", "market_phase", "monthly_rent", "vacancy_pct", "rent_ready_repairs"} & set(m)


def test_cash_complete_and_financed_complete():
    assert missing(CASH) == [] and missing(FINANCED) == []
    i = str_inputs_from_profile(profile(CASH))
    assert (i.closing_costs, i.down_payment, i.annual_debt_service) == (9000, 300000, 0.0)
    i = str_inputs_from_profile(profile(FINANCED))
    assert i.closing_costs == 9000 and i.down_payment == 60000 and i.annual_debt_service > 0


@pytest.mark.parametrize("path,names", [
    (("financing", "purchase_mode"), ["purchase_mode"]),
    (("financing", "closing_costs_pct"), ["closing_costs_pct"]),
])
def test_cash_financing_fields(path, names):
    body = {**CASH, "financing": {k: v for k, v in CASH["financing"].items() if k != path[1]}}
    assert missing(body) == names


@pytest.mark.parametrize("field,name", [("interest_rate_pct", "interest_rate_pct"), ("term_years", "term_years")])
def test_financed_terms_missing(field, name):
    body = {**FINANCED, "financing": {k: v for k, v in FINANCED["financing"].items() if k != field}}
    assert name in missing(body)
    assert str_inputs_from_profile(profile(body)).annual_debt_service is None


def test_financed_zero_loan_is_missing_loan_amount():
    body = {**FINANCED, "financing": FINANCED["financing"] | {"mode": "Down Payment $", "down_payment": 300000}}
    assert "loan_amount" in missing(body)


@pytest.mark.parametrize("field", list(STR_ALL))
def test_each_str_field_missing_zero_present(field):
    without = {**CASH, "str": {k: v for k, v in STR_ALL.items() if k != field}}
    names = {field} if field not in ("adr", "occupancy_pct") else {"adr", "occupancy_pct"}
    assert names <= set(missing(without))
    if field != "avg_stay_nights":  # the API refuses 0 stays (minimum 0.5)
        assert field not in missing({**CASH, "str": STR_ALL | {field: 0}})


def test_monthly_fallback_cases():
    base = {**CASH, "str": {k: v for k, v in STR_ALL.items() if k not in ("adr", "occupancy_pct")}}
    assert {"adr", "occupancy_pct"} <= set(missing(base))
    full = {**base, "str": base["str"] | {"adr_by_month": [200] * 12, "occupancy_by_month": [60] * 12}}
    assert missing(full) == []
    one_blank = {**base, "str": base["str"] | {"adr_by_month": [200] * 12, "occupancy_by_month": [60] * 11 + [None]}}
    assert {"adr", "occupancy_pct"} <= set(missing(one_blank))
    flat_known = {**CASH, "str": STR_ALL | {"occupancy_by_month": [None] * 12}}
    assert missing(flat_known) == []
