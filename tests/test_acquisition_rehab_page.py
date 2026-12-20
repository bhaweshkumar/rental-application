import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile


def _page(deal):
    at = AppTest.from_file(__file__)
    at.session_state["deal_profile"] = deal
    return at


def _metrics(at):
    return {metric.label: metric.value for metric in at.metric}


@pytest.mark.parametrize(
    ("sq_ft", "message"),
    [(0, "unavailable"), (-1, "square footage cannot be negative")],
)
def test_missing_or_invalid_rehab_does_not_render_stale_brrrr(sq_ft, message):
    deal = DealProfile()
    at = _page(deal).run()
    assert not at.exception
    assert _metrics(at)["Total Rehab Budget"] == "$23,000"

    deal.property_details.sq_ft = sq_ft
    at.run()

    assert not at.exception
    assert any(message in item.value.lower() for item in [*at.warning, *at.error, *at.info])
    assert "Total Rehab Budget" not in _metrics(at)
    assert "All-In Cost" not in _metrics(at)
    assert deal.acquisition_details.base_rehab_cost is None
    assert deal.acquisition_details.total_rehab_budget is None

    deal.property_details.sq_ft = 1000
    at.run()
    assert not at.exception
    assert _metrics(at)["Total Rehab Budget"] == "$23,000"
    assert _metrics(at)["All-In Cost"] == "$273,000"


def test_explicit_zero_rehab_remains_a_valid_estimate():
    deal = DealProfile()
    deal.acquisition_details.rehab_level = "None"
    at = _page(deal).run()
    assert not at.exception
    assert _metrics(at)["Total Rehab Budget"] == "$0"
    assert _metrics(at)["All-In Cost"] == "$250,000"


if __name__ == "__main__":
    from rental_platform.pages.acquisition_rehab_modeler import show_acquisition_rehab_modeler

    show_acquisition_rehab_modeler()
