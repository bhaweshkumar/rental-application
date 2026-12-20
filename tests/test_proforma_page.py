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
    st.slider.side_effect = lambda label, minimum, maximum, value, step: value
    monkeypatch.setattr(proforma_generator, "st", st)
    monkeypatch.setattr(proforma_generator, "mark_profile_mutated", lambda: None)

    proforma_generator.show_proforma_generator()

    assert "unavailable" in st.warning.call_args.args[0].lower()
    st.success.assert_not_called()
    st.info.assert_not_called()
    st.dataframe.assert_not_called()


def test_available_proforma_shows_success_and_next_step(monkeypatch):
    deal = DealProfile()
    deal.underwriting_outputs.noi = 1
    st = MagicMock()
    st.session_state = {"deal_profile": deal}
    st.columns.return_value = [MagicMock(), MagicMock(), MagicMock()]
    st.slider.side_effect = lambda label, minimum, maximum, value, step: value
    monkeypatch.setattr(proforma_generator, "st", st)
    monkeypatch.setattr(proforma_generator, "mark_profile_mutated", lambda: None)

    proforma_generator.show_proforma_generator()

    st.dataframe.assert_called_once()
    st.success.assert_called_once()
    st.info.assert_called_once()
