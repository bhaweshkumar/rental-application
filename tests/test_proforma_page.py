from unittest.mock import MagicMock

import pytest

from rental_platform.models import DealProfile
from rental_platform.pages import proforma_generator


@pytest.mark.parametrize(("debt", "monthly_rent"), [
    (None, 2000),
    (0, 1e308),
    (0, 1.4e307),
])
def test_unavailable_proforma_has_warning_and_no_success_or_next_step(monkeypatch, debt, monthly_rent):
    deal = DealProfile()
    deal.underwriting_outputs.noi = 1
    deal.capital_markets_details.annual_debt_service = debt
    deal.underwriting_inputs.monthly_gross_rent = monthly_rent
    st = MagicMock()
    st.session_state = {"deal_profile": deal}
    st.columns.return_value = [MagicMock(), MagicMock(), MagicMock()]
    st.slider.side_effect = lambda label, minimum, maximum, value, step, **kwargs: value
    st.number_input.side_effect = lambda label, **kwargs: kwargs["value"]
    monkeypatch.setattr(proforma_generator, "st", st)
    monkeypatch.setattr(proforma_generator, "mark_profile_mutated", lambda: None)

    proforma_generator.show_proforma_generator()

    assert "unavailable" in st.warning.call_args.args[0].lower()
    st.success.assert_not_called()
    st.info.assert_not_called()
    st.dataframe.assert_not_called()


@pytest.mark.parametrize(("field", "value"), [
    ("monthly_gross_rent", None),
    ("monthly_gross_rent", "2000"),
    ("monthly_gross_rent", True),
    ("monthly_gross_rent", float("nan")),
    ("monthly_gross_rent", -1),
    ("opex_pct", None),
    ("opex_pct", "40"),
    ("opex_pct", True),
    ("opex_pct", float("inf")),
    ("opex_pct", -1),
    ("vacancy_pct", None),
    ("vacancy_pct", "5"),
    ("vacancy_pct", -1),
    ("vacancy_pct", 101),
])
def test_invalid_operating_inputs_show_unavailable(monkeypatch, field, value):
    deal = DealProfile()
    deal.underwriting_outputs.noi = 1
    setattr(deal.underwriting_inputs, field, value)
    st = MagicMock()
    st.session_state = {"deal_profile": deal}
    st.columns.return_value = [MagicMock(), MagicMock(), MagicMock()]
    st.slider.side_effect = lambda label, minimum, maximum, value, step, **kwargs: value
    st.number_input.side_effect = lambda label, **kwargs: kwargs["value"]
    monkeypatch.setattr(proforma_generator, "st", st)
    monkeypatch.setattr(proforma_generator, "mark_profile_mutated", lambda: None)

    proforma_generator.show_proforma_generator()

    assert "unavailable" in st.warning.call_args.args[0].lower()
    st.success.assert_not_called()
    st.info.assert_not_called()
    st.dataframe.assert_not_called()


@pytest.mark.parametrize(("field", "value"), [
    ("monthly_gross_rent", 2000),
    ("monthly_gross_rent", 0),
    ("opex_pct", 0),
    ("vacancy_pct", 0),
    ("vacancy_pct", 100),
])
def test_available_proforma_is_shown_even_if_dcf_irr_is_unavailable(monkeypatch, field, value):
    deal = DealProfile()
    deal.underwriting_outputs.noi = 1
    deal.underwriting_outputs.total_cash_invested = 100000
    setattr(deal.underwriting_inputs, field, value)
    st = MagicMock()
    st.session_state = {"deal_profile": deal}
    st.columns.return_value = [MagicMock(), MagicMock(), MagicMock()]
    st.slider.side_effect = lambda label, minimum, maximum, value, step, **kwargs: value
    st.number_input.side_effect = lambda label, **kwargs: kwargs["value"]
    monkeypatch.setattr(proforma_generator, "st", st)
    monkeypatch.setattr(proforma_generator, "mark_profile_mutated", lambda: None)

    proforma_generator.show_proforma_generator()

    assert st.dataframe.call_count == 2
    if (field, value) in [("monthly_gross_rent", 0), ("vacancy_pct", 100)]:
        st.success.assert_not_called()
        st.info.assert_not_called()
    else:
        st.success.assert_called_once()
        st.info.assert_called_once()
