import pytest

from rental_platform.services.financing_service import calculate_loan_details, calculate_monthly_payment
from rental_platform.models import (
    CapitalMarketsDetails,
    DealProfile,
    ExpenseLineItems,
    PropertyDetails,
    VerdictInputs,
    VersionedAssessment,
)
from rental_platform.services.verdict_service import (
    apply_verdict_to_underwriting_fields,
    calculate_annual_operating_expenses,
    classify_verdict,
    evaluate_assessment,
    evaluate_deal_verdict,
    get_missing_fields_for_step,
    refresh_deal_calculations,
)


def test_versioned_assessment_preserves_unknown_and_explicit_zero():
    assessment = VersionedAssessment(
        purchase_price=250000,
        monthly_rent=None,
        monthly_expenses=0,
    )

    assert assessment.monthly_rent is None
    assert assessment.monthly_expenses == 0


def test_refresh_with_unknown_square_footage_and_rehab_updates_financing():
    deal = DealProfile()
    deal.property_details.sq_ft = None
    deal.acquisition_details.base_rehab_cost = None
    deal.acquisition_details.total_rehab_budget = None
    deal.acquisition_details.purchase_price = 300000

    refresh_deal_calculations(deal)

    assert deal.capital_markets_details.loan_amount == 225000
    assert deal.capital_markets_details.annual_debt_service > 0
    assert "sq_ft" in get_missing_fields_for_step("property", deal)
    assert deal.property_details.sq_ft is None
    assert deal.acquisition_details.total_rehab_budget is None
    assert deal.underwriting_outputs.cap_rate_purchase == deal.verdict_outputs.cap_rate


def test_evaluate_assessment_normalizes_monthly_and_annual_expenses_without_double_counting():
    monthly = VersionedAssessment(
        purchase_price=250000,
        monthly_rent=2500,
        expense_mode="monthly_total",
        monthly_expenses=900,
        purchase_mode="cash",
        closing_costs=7500,
        rent_ready_repairs=5000,
    )
    annual = VersionedAssessment(
        purchase_price=250000,
        monthly_rent=2500,
        expense_mode="annual_total",
        annual_expenses=10800,
        purchase_mode="cash",
        closing_costs=7500,
        rent_ready_repairs=5000,
    )

    assert evaluate_assessment(monthly).noi.value == pytest.approx(evaluate_assessment(annual).noi.value)
    assert evaluate_assessment(monthly).noi.value is not None


@pytest.mark.parametrize(
    ("mode", "field"),
    [("monthly_total", "monthly_expenses"), ("annual_total", "annual_expenses")],
)
@pytest.mark.parametrize(
    "value",
    [None, -1, True, "100", float("nan"), float("inf"), float("-inf"), 10**400, -(10**400)],
)
def test_invalid_total_expense_marks_dependent_results_unavailable(mode, field, value):
    assessment = VersionedAssessment(
        purchase_price=250_000,
        monthly_rent=2_500,
        expense_mode=mode,
        purchase_mode="financed",
        loan_amount=187_500,
        annual_interest_rate_pct=7.5,
        term_years=30,
        closing_costs=0,
        rent_ready_repairs=0,
    )
    setattr(assessment, field, value)

    evaluation = evaluate_assessment(assessment)

    assert field in evaluation.missing_fields
    assert evaluation.status == "investigate"
    for metric in (evaluation.noi, evaluation.monthly_cash_flow, evaluation.dscr,
                   evaluation.cap_rate, evaluation.cash_on_cash):
        assert metric.state == "unavailable"
        assert metric.value is None


@pytest.mark.parametrize(
    ("mode", "field"),
    [("monthly_total", "monthly_expenses"), ("annual_total", "annual_expenses")],
)
def test_zero_total_expense_remains_available(mode, field):
    assessment = VersionedAssessment(
        purchase_price=250_000, monthly_rent=2_500, expense_mode=mode,
        purchase_mode="cash", closing_costs=0, rent_ready_repairs=0,
    )
    setattr(assessment, field, 0)
    evaluation = evaluate_assessment(assessment)
    assert field not in evaluation.missing_fields
    assert evaluation.noi.state == "available"


def test_overflowing_monthly_expense_marks_dependent_results_unavailable():
    assessment = VersionedAssessment(
        purchase_price=250_000, monthly_rent=2_500, expense_mode="monthly_total",
        monthly_expenses=1e308, purchase_mode="cash", closing_costs=0, rent_ready_repairs=0,
    )
    evaluation = evaluate_assessment(assessment)
    assert "monthly_expenses" in evaluation.missing_fields
    assert evaluation.noi.state == "unavailable"


def test_monthly_integer_expense_that_overflows_when_annualized_is_unavailable():
    assessment = VersionedAssessment(
        purchase_price=250_000, monthly_rent=2_500, expense_mode="monthly_total",
        monthly_expenses=10**308, purchase_mode="cash", closing_costs=0, rent_ready_repairs=0,
    )
    evaluation = evaluate_assessment(assessment)
    assert "monthly_expenses" in evaluation.missing_fields
    assert evaluation.noi.state == "unavailable"


@pytest.mark.parametrize(
    ("mode", "field"),
    [("monthly_total", "monthly_expenses"), ("annual_total", "annual_expenses")],
)
def test_large_representable_integer_total_expense_remains_available(mode, field):
    assessment = VersionedAssessment(
        purchase_price=250_000, monthly_rent=2_500, expense_mode=mode,
        purchase_mode="cash", closing_costs=0, rent_ready_repairs=0,
    )
    setattr(assessment, field, 10**307)
    evaluation = evaluate_assessment(assessment)
    assert field not in evaluation.missing_fields
    assert evaluation.noi.state == "available"


def test_evaluate_assessment_cash_purchase_makes_dscr_not_applicable():
    assessment = VersionedAssessment(
        purchase_price=250000,
        monthly_rent=2500,
        expense_mode="annual_total",
        annual_expenses=10800,
        purchase_mode="cash",
        closing_costs=7500,
        rent_ready_repairs=5000,
    )

    evaluation = evaluate_assessment(assessment)

    assert evaluation.dscr.state == "not_applicable"
    assert evaluation.dscr.value is None
    assert evaluation.monthly_cash_flow.state == "available"


def test_evaluate_assessment_keeps_missing_acquisition_costs_unavailable():
    assessment = VersionedAssessment(
        purchase_price=250000,
        monthly_rent=2500,
        expense_mode="annual_total",
        annual_expenses=10800,
        purchase_mode="cash",
        closing_costs=None,
        rent_ready_repairs=0,
    )

    evaluation = evaluate_assessment(assessment)

    assert evaluation.total_cash_required.state == "unavailable"
    assert evaluation.cash_on_cash.state == "unavailable"
    assert "closing_costs" in evaluation.missing_fields


@pytest.mark.parametrize(
    "monthly_cash_flow, dscr, expected_status",
    [
        (100, 1.10, "pass"),
        (500, 1.20, "investigate"),
        (300, 1.50, "investigate"),
    ],
)
def test_evaluate_assessment_editable_criteria_boundaries(
    monthly_cash_flow, dscr, expected_status
):
    assessment = VersionedAssessment(
        purchase_price=250000,
        monthly_rent=2500,
        expense_mode="annual_total",
        annual_expenses=10800,
        purchase_mode="financed",
        down_payment=62500,
        loan_amount=187500,
        annual_interest_rate_pct=7.5,
        term_years=30,
        closing_costs=7500,
        rent_ready_repairs=5000,
        monthly_cash_flow_target=monthly_cash_flow,
        dscr_target=dscr,
    )
    evaluation = evaluate_assessment(assessment)

    assert evaluation.status == expected_status


def _build_capital_details(purchase_price: float, ltv_pct: int, rate_pct: float, term_years: int, closing_costs_pct: int) -> CapitalMarketsDetails:
    loan_amount, down_payment, closing_costs = calculate_loan_details(
        purchase_price, ltv_pct, closing_costs_pct
    )
    monthly_payment = calculate_monthly_payment(loan_amount, rate_pct, term_years)
    return CapitalMarketsDetails(
        loan_type="DSCR",
        ltv_pct=ltv_pct,
        interest_rate_pct=rate_pct,
        term_years=term_years,
        closing_costs_pct=closing_costs_pct,
        loan_amount=loan_amount,
        down_payment=down_payment,
        closing_costs=closing_costs,
        monthly_payment=monthly_payment,
        annual_debt_service=monthly_payment * 12,
    )


def test_calculate_annual_operating_expenses_from_line_items():
    expenses = ExpenseLineItems(
        annual_property_taxes=3600,
        annual_insurance=1200,
        monthly_hoa=75,
        monthly_property_management=150,
        monthly_maintenance_reserve=125,
        monthly_owner_paid_utilities=100,
        monthly_other_expenses=50,
    )

    total = calculate_annual_operating_expenses(expenses)

    assert total == pytest.approx(10800)


@pytest.mark.parametrize(
    "overrides",
    [
        {"annual_property_taxes": 1e308, "annual_insurance": 1e308},
        {"monthly_hoa": 1e308, "monthly_property_management": 1e308},
        {"monthly_hoa": 10**308, "monthly_property_management": 10**308,
         "monthly_other_expenses": 1.0},
        {"monthly_hoa": 1e308},
        {"annual_property_taxes": 1e308, "monthly_hoa": 1e307},
    ],
)
def test_itemized_expense_overflow_is_unavailable_in_all_evaluation_paths(overrides):
    expenses = ExpenseLineItems(
        annual_property_taxes=1,
        annual_insurance=1,
        monthly_hoa=1,
        monthly_property_management=1,
        monthly_maintenance_reserve=1,
        monthly_owner_paid_utilities=1,
        monthly_other_expenses=1,
    )
    for field, value in overrides.items():
        setattr(expenses, field, value)

    with pytest.raises(ValueError, match="finite non-negative"):
        calculate_annual_operating_expenses(expenses)

    assessment = VersionedAssessment(
        purchase_price=250000, monthly_rent=2500, purchase_mode="financed",
        loan_amount=187500, annual_interest_rate_pct=7.5, term_years=30,
        closing_costs=7500, rent_ready_repairs=5000, expense_mode="itemized",
        expense_items=expenses,
    )
    evaluation = evaluate_assessment(assessment)
    assert "expense_items" in evaluation.missing_fields
    assert evaluation.status == "investigate"
    assert evaluation.effective_gross_income.state == "available"
    assert evaluation.total_cash_required.state == "available"
    for metric in (evaluation.noi, evaluation.monthly_cash_flow, evaluation.dscr,
                   evaluation.cap_rate, evaluation.cash_on_cash):
        assert metric.state == "unavailable"
        assert metric.value is None

    deal = DealProfile(expense_line_items=expenses)
    deal.acquisition_details.purchase_price = 250000
    deal.verdict_inputs.monthly_rent = 2500
    assert "expense_items" in get_missing_fields_for_step("expenses", deal)
    refresh_deal_calculations(deal)
    outputs = deal.verdict_outputs
    assert outputs.annual_operating_expenses is None
    assert outputs.noi is None
    assert outputs.monthly_cash_flow is None
    assert outputs.dscr is None
    assert outputs.cap_rate is None
    assert outputs.cash_on_cash_return is None
    assert outputs.total_cash_required is not None
    assert outputs.verdict_status == "Fail"
    assert deal.underwriting_inputs.opex_pct is None
    assert deal.underwriting_outputs.noi is None
    assert deal.underwriting_outputs.dscr is None


@pytest.mark.parametrize(
    "value",
    [None, True, "100", float("nan"), float("inf"), float("-inf"), 10**400, -(10**400)],
)
@pytest.mark.parametrize(
    "field",
    [
        "annual_property_taxes",
        "annual_insurance",
        "monthly_hoa",
        "monthly_property_management",
        "monthly_maintenance_reserve",
        "monthly_owner_paid_utilities",
        "monthly_other_expenses",
    ],
)
def test_invalid_expense_amounts_are_missing_and_not_summed(field, value):
    expenses = ExpenseLineItems(
        annual_property_taxes=3000,
        annual_insurance=1200,
        monthly_hoa=100,
        monthly_property_management=150,
        monthly_maintenance_reserve=125,
        monthly_owner_paid_utilities=75,
        monthly_other_expenses=50,
    )
    setattr(expenses, field, value)
    deal = DealProfile(expense_line_items=expenses)

    assert field in get_missing_fields_for_step("expenses", deal)
    with pytest.raises(ValueError, match=field):
        calculate_annual_operating_expenses(expenses)


@pytest.mark.parametrize("value", [None, -1, True, "100", float("nan"), float("inf"), 10**400])
def test_invalid_itemized_assessment_marks_expenses_and_dependent_values_unavailable(value):
    expenses = ExpenseLineItems(annual_insurance=value, monthly_hoa=-1)
    assessment = VersionedAssessment(
        purchase_price=250000, monthly_rent=2500, purchase_mode="financed",
        loan_amount=187500, annual_interest_rate_pct=7.5, term_years=30,
        closing_costs=7500, rent_ready_repairs=5000, expense_mode="itemized",
        expense_items=expenses,
    )

    evaluation = evaluate_assessment(assessment)

    assert {"annual_insurance", "monthly_hoa"} <= set(evaluation.missing_fields)
    assert evaluation.effective_gross_income.state == "available"
    assert evaluation.total_cash_required.state == "available"
    for metric in (evaluation.noi, evaluation.monthly_cash_flow, evaluation.dscr,
                   evaluation.cap_rate, evaluation.cash_on_cash):
        assert metric.state == "unavailable"
        assert metric.value is None


@pytest.mark.parametrize("value", [None, -1, True, "100", float("nan"), float("inf"), 10**400])
def test_invalid_expenses_clear_verdict_and_refreshed_underwriting(value):
    deal = DealProfile()
    deal.acquisition_details.purchase_price = 250000
    deal.verdict_inputs.monthly_rent = 2500
    refresh_deal_calculations(deal)
    assert deal.verdict_outputs.noi is not None
    deal.expense_line_items.monthly_hoa = value

    outputs = evaluate_deal_verdict(deal)
    assert "monthly_hoa" in get_missing_fields_for_step("expenses", deal)
    assert outputs.annual_operating_expenses is None
    assert outputs.noi is None
    assert outputs.monthly_cash_flow is None
    assert outputs.dscr is None
    assert outputs.cap_rate is None
    assert outputs.cash_on_cash_return is None
    assert outputs.total_cash_required is not None
    assert outputs.verdict_status == "Fail"
    assert "missing" in outputs.verdict_reasons[0]

    refresh_deal_calculations(deal)
    assert deal.verdict_outputs.annual_operating_expenses is None
    assert deal.underwriting_inputs.opex_pct is None
    assert deal.underwriting_outputs.noi is None
    assert deal.underwriting_outputs.dscr is None

    deal.expense_line_items.monthly_hoa = 0
    refresh_deal_calculations(deal)
    assert deal.verdict_outputs.noi is not None
    assert deal.underwriting_inputs.opex_pct == 0


def test_verdict_summary_renders_invalid_expenses_as_unavailable(monkeypatch):
    from unittest.mock import MagicMock
    from rental_platform.pages.components import verdict_summary

    streamlit = MagicMock()
    details = [MagicMock() for _ in range(3)]
    streamlit.columns.side_effect = [[MagicMock() for _ in range(5)], details]
    monkeypatch.setattr(verdict_summary, "st", streamlit)
    deal = DealProfile()
    deal.expense_line_items.monthly_hoa = -1

    verdict_summary.render_verdict_summary(deal)

    details[1].metric.assert_called_once_with("Operating Expenses", "Unavailable")
    details[2].metric.assert_called_once_with("Net Operating Income", "Unavailable")


@pytest.mark.parametrize(
    "field",
    [
        "annual_property_taxes",
        "annual_insurance",
        "monthly_property_management",
        "monthly_maintenance_reserve",
    ],
)
def test_zero_required_expenses_remain_incomplete(field):
    expenses = ExpenseLineItems(
        annual_property_taxes=3000,
        annual_insurance=1200,
        monthly_property_management=150,
        monthly_maintenance_reserve=125,
    )
    setattr(expenses, field, 0)
    deal = DealProfile(expense_line_items=expenses)

    assert field in get_missing_fields_for_step("expenses", deal)


@pytest.mark.parametrize("cash_flow, dscr", [(None, 1.5), (500, None)])
def test_classify_verdict_with_unavailable_metric_is_incomplete(cash_flow, dscr):
    status, reasons = classify_verdict(cash_flow, dscr)
    assert status == "Fail"
    assert reasons == ["Required inputs are missing for a complete verdict."]


@pytest.mark.parametrize(
    "monthly_cash_flow, dscr, expected_status",
    [
        (300, 1.20, "Pass"),
        (299.99, 1.25, "Caution"),
        (100, 1.19, "Caution"),
        (-1, 1.30, "Fail"),
        (500, 0.99, "Fail"),
    ],
)
def test_classify_verdict_status_thresholds(monthly_cash_flow, dscr, expected_status):
    status, reasons = classify_verdict(monthly_cash_flow=monthly_cash_flow, dscr=dscr)

    assert status == expected_status
    assert reasons


@pytest.mark.parametrize(
    "monthly_rent, expected_status",
    [
        (2500, "Pass"),
        (2400, "Caution"),
        (2000, "Fail"),
    ],
)
def test_evaluate_deal_verdict_status_thresholds(monthly_rent, expected_status):
    purchase_price = 250000
    deal = DealProfile(
        property_details=PropertyDetails(
            address="123 Main St",
            asset_type="Single-Family",
            sq_ft=1400,
            year_built=1998,
            state="Texas",
        ),
        capital_markets_details=_build_capital_details(
            purchase_price=purchase_price,
            ltv_pct=75,
            rate_pct=7.5,
            term_years=30,
            closing_costs_pct=3,
        ),
        verdict_inputs=VerdictInputs(
            monthly_rent=monthly_rent,
            monthly_other_income=0,
            vacancy_pct=5,
            rent_ready_repairs=5000,
        ),
        expense_line_items=ExpenseLineItems(
            annual_property_taxes=3600,
            annual_insurance=1200,
            monthly_hoa=0,
            monthly_property_management=150,
            monthly_maintenance_reserve=125,
            monthly_owner_paid_utilities=75,
            monthly_other_expenses=0,
        ),
    )
    deal.acquisition_details.purchase_price = purchase_price

    outputs = evaluate_deal_verdict(deal)

    assert outputs.verdict_status == expected_status
    assert outputs.verdict_reasons


def test_evaluate_deal_verdict_computes_monthly_cash_flow_and_total_cash_required():
    purchase_price = 250000
    deal = DealProfile(
        property_details=PropertyDetails(address="123 Main St", state="Texas"),
        capital_markets_details=_build_capital_details(
            purchase_price=purchase_price,
            ltv_pct=75,
            rate_pct=7.5,
            term_years=30,
            closing_costs_pct=3,
        ),
        verdict_inputs=VerdictInputs(
            monthly_rent=2500,
            monthly_other_income=100,
            vacancy_pct=5,
            rent_ready_repairs=5000,
        ),
        expense_line_items=ExpenseLineItems(
            annual_property_taxes=3600,
            annual_insurance=1200,
            monthly_hoa=0,
            monthly_property_management=150,
            monthly_maintenance_reserve=125,
            monthly_owner_paid_utilities=75,
            monthly_other_expenses=0,
        ),
    )
    deal.acquisition_details.purchase_price = purchase_price

    outputs = evaluate_deal_verdict(deal)

    assert outputs.monthly_cash_flow == pytest.approx(408.97, abs=0.01)
    assert outputs.total_cash_required == pytest.approx(75000, abs=0.01)
    assert outputs.dscr == pytest.approx(1.31, abs=0.01)
    assert outputs.cap_rate == pytest.approx(8.26, abs=0.01)
    assert outputs.cash_on_cash_return == pytest.approx(6.54, abs=0.01)


def test_get_missing_fields_for_step_blocks_progression_until_required_inputs_present():
    deal = DealProfile()

    assert "address" in get_missing_fields_for_step("property", deal)

    deal.property_details.address = "123 Main St"
    deal.property_details.state = "Texas"
    deal.property_details.sq_ft = 1200
    deal.property_details.year_built = 1990
    deal.acquisition_details.purchase_price = 200000

    assert get_missing_fields_for_step("property", deal) == []
    assert "monthly_rent" in get_missing_fields_for_step("rent", deal)

    deal.verdict_inputs.monthly_rent = 2500
    assert "loan_amount" in get_missing_fields_for_step("financing", deal)

    deal.capital_markets_details.loan_amount = 150000
    deal.capital_markets_details.monthly_payment = 1200
    deal.capital_markets_details.annual_debt_service = 14400
    assert "annual_property_taxes" in get_missing_fields_for_step("expenses", deal)


@pytest.mark.parametrize("asset_type", ["Condo", "Townhome"])
def test_get_missing_fields_for_step_requires_hoa_for_condo_and_townhome(asset_type):
    deal = DealProfile()
    deal.property_details.asset_type = asset_type
    deal.expense_line_items.annual_property_taxes = 3000
    deal.expense_line_items.annual_insurance = 1200
    deal.expense_line_items.monthly_property_management = 150
    deal.expense_line_items.monthly_maintenance_reserve = 125

    missing = get_missing_fields_for_step("expenses", deal)

    assert "monthly_hoa" in missing


def test_get_missing_fields_for_step_does_not_require_hoa_for_single_family():
    deal = DealProfile()
    deal.property_details.asset_type = "Single-Family"
    deal.expense_line_items.annual_property_taxes = 3000
    deal.expense_line_items.annual_insurance = 1200
    deal.expense_line_items.monthly_property_management = 150
    deal.expense_line_items.monthly_maintenance_reserve = 125

    missing = get_missing_fields_for_step("expenses", deal)

    assert "monthly_hoa" not in missing


def test_evaluate_deal_verdict_counts_hoa_in_profitability():
    purchase_price = 250000
    deal = DealProfile(
        property_details=PropertyDetails(
            address="123 Main St",
            asset_type="Condo",
            state="Texas",
            sq_ft=1100,
            year_built=2001,
        ),
        capital_markets_details=_build_capital_details(
            purchase_price=purchase_price,
            ltv_pct=75,
            rate_pct=7.5,
            term_years=30,
            closing_costs_pct=3,
        ),
        verdict_inputs=VerdictInputs(
            monthly_rent=2500,
            monthly_other_income=0,
            vacancy_pct=5,
            rent_ready_repairs=5000,
        ),
        expense_line_items=ExpenseLineItems(
            annual_property_taxes=3600,
            annual_insurance=1200,
            monthly_hoa=250,
            monthly_property_management=150,
            monthly_maintenance_reserve=125,
            monthly_owner_paid_utilities=75,
            monthly_other_expenses=0,
        ),
    )
    deal.acquisition_details.purchase_price = purchase_price

    outputs = evaluate_deal_verdict(deal)

    assert outputs.annual_operating_expenses == pytest.approx(12000, abs=0.01)
    assert outputs.monthly_cash_flow == pytest.approx(63.97, abs=0.01)


def test_apply_verdict_to_underwriting_fields_keeps_legacy_pages_in_sync():
    purchase_price = 250000
    deal = DealProfile(
        property_details=PropertyDetails(address="123 Main St", state="Texas"),
        capital_markets_details=_build_capital_details(
            purchase_price=purchase_price,
            ltv_pct=75,
            rate_pct=7.5,
            term_years=30,
            closing_costs_pct=3,
        ),
        verdict_inputs=VerdictInputs(
            monthly_rent=2500,
            monthly_other_income=100,
            vacancy_pct=5,
            rent_ready_repairs=5000,
        ),
        expense_line_items=ExpenseLineItems(
            annual_property_taxes=3600,
            annual_insurance=1200,
            monthly_hoa=0,
            monthly_property_management=150,
            monthly_maintenance_reserve=125,
            monthly_owner_paid_utilities=75,
            monthly_other_expenses=0,
        ),
    )
    deal.acquisition_details.purchase_price = purchase_price
    deal.verdict_outputs = evaluate_deal_verdict(deal)

    apply_verdict_to_underwriting_fields(deal)

    assert deal.underwriting_inputs.monthly_gross_rent == pytest.approx(2600)
    assert deal.underwriting_inputs.vacancy_pct == 5
    assert deal.underwriting_inputs.opex_pct == pytest.approx(30.36, abs=0.01)
    assert deal.underwriting_outputs.noi == pytest.approx(deal.verdict_outputs.noi)
    assert deal.underwriting_outputs.dscr == pytest.approx(deal.verdict_outputs.dscr)
    assert deal.underwriting_outputs.cap_rate_purchase == pytest.approx(deal.verdict_outputs.cap_rate)
    assert deal.underwriting_outputs.cash_on_cash_return == pytest.approx(
        deal.verdict_outputs.cash_on_cash_return
    )


@pytest.mark.parametrize("override", [None, 0, 3])
def test_refresh_preserves_independently_edited_verdict_vacancy(override):
    deal = DealProfile(
        property_details=PropertyDetails(
            market_phase="Recession",
            vacancy_override=override,
            vacancy_is_override=override is not None,
        ),
        verdict_inputs=VerdictInputs(monthly_rent=2000, vacancy_pct=11),
    )

    refresh_deal_calculations(deal)

    assert deal.property_details.vacancy_override == override
    assert deal.verdict_inputs.vacancy_pct == 11
    assert deal.underwriting_inputs.vacancy_pct == 11
    assert deal.verdict_outputs.effective_gross_income == pytest.approx(21360)


def test_refresh_deal_calculations_recomputes_financing_verdict_and_underwriting():
    deal = DealProfile(
        property_details=PropertyDetails(
            address="123 Main St",
            asset_type="Single-Family",
            sq_ft=1400,
            year_built=1998,
            state="Texas",
        ),
        verdict_inputs=VerdictInputs(
            monthly_rent=2500,
            monthly_other_income=100,
            vacancy_pct=5,
            rent_ready_repairs=5000,
        ),
        expense_line_items=ExpenseLineItems(
            annual_property_taxes=3600,
            annual_insurance=1200,
            monthly_hoa=0,
            monthly_property_management=150,
            monthly_maintenance_reserve=125,
            monthly_owner_paid_utilities=75,
            monthly_other_expenses=0,
        ),
    )
    deal.acquisition_details.purchase_price = 250000
    deal.capital_markets_details.loan_type = "DSCR"
    deal.capital_markets_details.ltv_pct = 75
    deal.capital_markets_details.interest_rate_pct = 7.5
    deal.capital_markets_details.term_years = 30
    deal.capital_markets_details.closing_costs_pct = 3
    deal.other_details["wizard_financing_mode"] = "LTV %"

    refresh_deal_calculations(deal)

    assert deal.capital_markets_details.loan_amount == pytest.approx(187500.0)
    assert deal.capital_markets_details.down_payment == pytest.approx(62500.0)
    assert deal.capital_markets_details.closing_costs == pytest.approx(7500.0)
    assert deal.capital_markets_details.monthly_payment == pytest.approx(1311.03, abs=0.01)
    assert deal.verdict_outputs.verdict_status == "Pass"
    assert deal.verdict_outputs.monthly_cash_flow == pytest.approx(408.97, abs=0.01)
    assert deal.underwriting_outputs.noi == pytest.approx(deal.verdict_outputs.noi)
    assert deal.underwriting_outputs.dscr == pytest.approx(deal.verdict_outputs.dscr)


@pytest.mark.parametrize("financing_mode", ["LTV %", "Down Payment $"])
@pytest.mark.parametrize("purchase_price", [None, 0, -1])
def test_refresh_unknown_purchase_price_clears_purchase_dependent_outputs(financing_mode, purchase_price):
    deal = DealProfile()
    deal.other_details["wizard_financing_mode"] = financing_mode
    deal.capital_markets_details.down_payment = 50000
    deal.verdict_inputs.monthly_rent = 2500
    deal.verdict_inputs.rent_ready_repairs = 5000
    refresh_deal_calculations(deal)
    assert deal.capital_markets_details.down_payment > 0
    assert deal.verdict_outputs.total_cash_required > 0

    deal.acquisition_details.purchase_price = purchase_price
    refresh_deal_calculations(deal)

    assert deal.acquisition_details.purchase_price == purchase_price
    capital = deal.capital_markets_details
    expected_down_payment = 50000 if financing_mode == "Down Payment $" else 0
    assert capital.down_payment == expected_down_payment
    assert capital.loan_amount == capital.closing_costs == 0
    assert capital.monthly_payment == capital.annual_debt_service == 0
    assert deal.verdict_outputs.cap_rate is None
    assert deal.underwriting_outputs.cap_rate_purchase is None
    assert deal.verdict_outputs.total_cash_required is None
    assert deal.verdict_outputs.cash_on_cash_return is None
    assert deal.verdict_outputs.monthly_cash_flow is None
    assert deal.verdict_outputs.dscr is None
    assert deal.underwriting_outputs.dscr is None
    assert deal.underwriting_outputs.total_cash_invested is None
    assert deal.underwriting_outputs.cash_on_cash_return is None
    assert deal.verdict_outputs.verdict_status != "Pass"


@pytest.mark.parametrize("purchase_price", [None, 0, -1])
def test_refresh_restores_investor_down_payment_after_unknown_purchase(purchase_price):
    deal = DealProfile()
    deal.other_details["wizard_financing_mode"] = "Down Payment $"
    deal.acquisition_details.purchase_price = 250000
    deal.capital_markets_details.down_payment = 50000
    refresh_deal_calculations(deal)

    deal.acquisition_details.purchase_price = purchase_price
    refresh_deal_calculations(deal)
    refresh_deal_calculations(deal)
    assert deal.capital_markets_details.down_payment == 50000

    deal.acquisition_details.purchase_price = 300000
    refresh_deal_calculations(deal)

    assert deal.capital_markets_details.down_payment == 50000
    assert deal.capital_markets_details.loan_amount == 250000
    assert deal.capital_markets_details.ltv_pct == 83
    assert deal.capital_markets_details.monthly_payment > 0
    assert deal.verdict_outputs.total_cash_required is not None


@pytest.mark.parametrize("purchase_price", [None, 0, -1])
def test_evaluate_invalid_purchase_price_has_unavailable_purchase_metrics(purchase_price):
    deal = DealProfile()
    deal.acquisition_details.purchase_price = purchase_price
    deal.verdict_inputs.monthly_rent = 2500
    deal.verdict_inputs.rent_ready_repairs = 5000
    deal.capital_markets_details.down_payment = 50000

    outputs = evaluate_deal_verdict(deal)
    assert outputs.cap_rate is None
    assert outputs.total_cash_required is None
    assert outputs.cash_on_cash_return is None
    assert outputs.monthly_cash_flow is None
    assert outputs.dscr is None


@pytest.mark.parametrize("purchase_price", [None, 0, -1])
def test_verdict_summary_renders_unavailable_purchase_metrics(monkeypatch, purchase_price):
    import sys
    from unittest.mock import MagicMock

    streamlit = MagicMock()
    monkeypatch.setitem(sys.modules, "streamlit", streamlit)
    from rental_platform.pages.components import verdict_summary

    metrics = [MagicMock() for _ in range(5)]
    streamlit.columns.side_effect = [metrics, [MagicMock() for _ in range(3)]]
    monkeypatch.setattr(verdict_summary, "st", streamlit)
    deal = DealProfile()
    deal.acquisition_details.purchase_price = purchase_price

    verdict_summary.render_verdict_summary(deal)

    metrics[0].metric.assert_called_once_with("Monthly Cash Flow", "Unavailable")
    metrics[1].metric.assert_called_once_with("DSCR", "Unavailable")
    metrics[2].metric.assert_called_once_with("Cap Rate", "Unavailable")
    metrics[3].metric.assert_called_once_with("Cash-on-Cash", "Unavailable")
    metrics[4].metric.assert_called_once_with("Cash Required", "Unavailable")


@pytest.mark.parametrize("purchase_price", [None, 0, -1])
def test_live_preview_renders_unavailable_purchase_metrics(monkeypatch, purchase_price):
    import sys
    from unittest.mock import MagicMock

    streamlit = MagicMock()
    monkeypatch.setitem(sys.modules, "streamlit", streamlit)
    from rental_platform.pages import deal_verdict_wizard

    metrics = [MagicMock() for _ in range(4)]
    streamlit.columns.return_value = metrics
    monkeypatch.setattr(deal_verdict_wizard, "st", streamlit)
    deal = DealProfile()
    deal.acquisition_details.purchase_price = purchase_price
    refresh_deal_calculations(deal)

    deal_verdict_wizard._render_live_verdict_preview(deal)

    metrics[0].metric.assert_called_once_with("Monthly Cash Flow", "Unavailable")
    metrics[1].metric.assert_called_once_with("DSCR", "Unavailable")
    metrics[2].metric.assert_called_once_with("Cash Required", "Unavailable")
    metrics[3].metric.assert_called_once_with("Cap Rate", "Unavailable")


@pytest.mark.parametrize(
    "ltv_pct, cash_flow, cash_required",
    [(0, "$0", "$250,000"), (100, "$-1,748", "$0")],
)
def test_valid_purchase_renders_zero_metrics_as_numbers(monkeypatch, ltv_pct, cash_flow, cash_required):
    import sys
    from unittest.mock import MagicMock

    streamlit = MagicMock()
    monkeypatch.setitem(sys.modules, "streamlit", streamlit)
    from rental_platform.pages import deal_verdict_wizard
    from rental_platform.pages.components import verdict_summary

    monkeypatch.setattr(deal_verdict_wizard, "st", streamlit)
    monkeypatch.setattr(verdict_summary, "st", streamlit)
    deal = DealProfile()
    deal.acquisition_details.purchase_price = 250000
    deal.capital_markets_details.ltv_pct = ltv_pct
    deal.capital_markets_details.closing_costs_pct = 0
    deal.verdict_inputs.rent_ready_repairs = 0
    summary = [MagicMock() for _ in range(5)]
    preview = [MagicMock() for _ in range(4)]
    streamlit.columns.side_effect = [summary, [MagicMock() for _ in range(3)], preview]

    verdict_summary.render_verdict_summary(deal)
    deal_verdict_wizard._render_live_verdict_preview(deal)

    summary[0].metric.assert_called_once_with("Monthly Cash Flow", cash_flow)
    summary[1].metric.assert_called_once_with("DSCR", "0.00")
    summary[2].metric.assert_called_once_with("Cap Rate", "0.00%")
    summary[3].metric.assert_called_once_with("Cash-on-Cash", "0.00%")
    summary[4].metric.assert_called_once_with("Cash Required", cash_required)
    preview[0].metric.assert_called_once_with("Monthly Cash Flow", cash_flow)
    preview[1].metric.assert_called_once_with("DSCR", "0.00")
    preview[2].metric.assert_called_once_with("Cash Required", cash_required)
    preview[3].metric.assert_called_once_with("Cap Rate", "0.00%")
