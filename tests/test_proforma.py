import pytest
from rental_platform.services.proforma_service import generate_proforma
from rental_platform.models import ProformaAssumptions

def test_generate_proforma():
    """Tests the multi-year proforma generation logic."""
    # Inputs
    initial_gross_rent = 24000  # From underwriting_inputs.monthly_gross_rent * 12
    initial_opex = 9120         # From (EGI * opex_pct) -> (24000 * 0.95) * 0.40
    vacancy_pct = 5             # From underwriting_inputs
    annual_debt_service = 10000 # From capital_markets_details
    assumptions = ProformaAssumptions(
        holding_period_years=3,
        rent_growth_pct=3.0,
        expense_growth_pct=2.0,
    )

    proforma = generate_proforma(
        initial_gross_rent, initial_opex, vacancy_pct, annual_debt_service, assumptions
    )

    assert len(proforma) == 3

    # Year 1
    year1 = proforma[0]
    assert year1.year == 1
    assert year1.gross_potential_rent == pytest.approx(24000)
    assert year1.vacancy_loss == pytest.approx(1200) # 24000 * 0.05
    assert year1.effective_gross_income == pytest.approx(22800)
    assert year1.operating_expenses == pytest.approx(9120)
    assert year1.noi == pytest.approx(13680) # 22800 - 9120
    assert year1.debt_service == pytest.approx(10000)
    assert year1.cash_flow_before_tax == pytest.approx(3680)

    # Year 2
    year2 = proforma[1]
    assert year2.year == 2
    assert year2.gross_potential_rent == pytest.approx(24720) # 24000 * 1.03
    assert year2.vacancy_loss == pytest.approx(1236) # 24720 * 0.05
    assert year2.effective_gross_income == pytest.approx(23484)
    assert year2.operating_expenses == pytest.approx(9302.4) # 9120 * 1.02
    assert year2.noi == pytest.approx(14181.6)
    assert year2.debt_service == pytest.approx(10000)
    assert year2.cash_flow_before_tax == pytest.approx(4181.6)

    # Year 3
    year3 = proforma[2]
    assert year3.year == 3
    assert year3.gross_potential_rent == pytest.approx(25461.6) # 24720 * 1.03
    assert year3.operating_expenses == pytest.approx(9488.448) # 9302.4 * 1.02
    assert year3.noi == pytest.approx(14700.072)
    assert year3.cash_flow_before_tax == pytest.approx(4700.072)


@pytest.mark.parametrize("years", [1, 10])
def test_holding_period_boundaries(years):
    result = generate_proforma(24000, 9120, 5, 10000, ProformaAssumptions(
        holding_period_years=years, rent_growth_pct=0, expense_growth_pct=0
    ))
    assert len(result) == years
    assert result[-1].year == years
    assert result[-1].cash_flow_before_tax == pytest.approx(3680)


@pytest.mark.parametrize("field", [
    "initial_gross_rent", "initial_opex", "vacancy_pct", "annual_debt_service",
])
def test_unknown_operating_input_makes_projection_unavailable(field):
    inputs = dict(initial_gross_rent=24000, initial_opex=9120,
                  vacancy_pct=5, annual_debt_service=10000)
    inputs[field] = None
    assert generate_proforma(**inputs, assumptions=ProformaAssumptions()) == []


@pytest.mark.parametrize(("field", "value"), [
    ("initial_gross_rent", -1),
    ("initial_opex", -1),
    ("vacancy_pct", -1),
    ("vacancy_pct", 101),
    ("annual_debt_service", -1),
    ("initial_gross_rent", float("nan")),
    ("initial_opex", float("inf")),
    ("vacancy_pct", float("nan")),
    ("annual_debt_service", float("inf")),
    ("initial_gross_rent", "24000"),
])
def test_invalid_operating_input_names_field(field, value):
    inputs = dict(initial_gross_rent=24000, initial_opex=9120,
                  vacancy_pct=5, annual_debt_service=10000)
    inputs[field] = value
    with pytest.raises(ValueError, match=field):
        generate_proforma(**inputs, assumptions=ProformaAssumptions())


@pytest.mark.parametrize(("field", "value"), [
    ("holding_period_years", 0), ("holding_period_years", 11),
    ("holding_period_years", 1.5), ("holding_period_years", None),
    ("holding_period_years", True),
    ("rent_growth_pct", -101), ("expense_growth_pct", -101),
    ("rent_growth_pct", -0.5), ("expense_growth_pct", -0.5),
    ("rent_growth_pct", None), ("expense_growth_pct", None),
    ("rent_growth_pct", float("nan")), ("expense_growth_pct", float("inf")),
])
def test_invalid_assumption_names_field(field, value):
    assumptions = ProformaAssumptions()
    setattr(assumptions, field, value)
    with pytest.raises(ValueError, match=field):
        generate_proforma(24000, 9120, 5, 10000, assumptions)


def test_explicit_zero_operating_inputs_are_available():
    result = generate_proforma(0, 0, 0, 0, ProformaAssumptions(holding_period_years=1))
    assert len(result) == 1
    assert result[0].cash_flow_before_tax == 0


def test_invalid_input_is_rejected_even_when_another_is_unknown():
    with pytest.raises(ValueError, match="initial_opex"):
        generate_proforma(None, -1, 5, 10000, ProformaAssumptions())


def test_unknown_assumptions_are_rejected():
    with pytest.raises(ValueError, match="assumptions"):
        generate_proforma(24000, 9120, 5, 10000, None)


@pytest.mark.parametrize(("rent", "opex", "debt", "assumptions"), [
    (1e308, 0, 0, ProformaAssumptions(holding_period_years=2, rent_growth_pct=100)),
    (0, 1e308, 0, ProformaAssumptions(holding_period_years=2, expense_growth_pct=100)),
    (0, 1e308, 1e308, ProformaAssumptions(holding_period_years=1)),
])
def test_nonfinite_projection_is_unavailable(rent, opex, debt, assumptions):
    assert generate_proforma(rent, opex, 0, debt, assumptions) == []
