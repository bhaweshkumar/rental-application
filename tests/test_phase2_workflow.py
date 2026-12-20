import json

import pandas as pd
from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile
from rental_platform.services.crm_service import save_deals


def _metrics(app):
    return {metric.label: metric.value for metric in app.metric}


def test_market_rehab_and_saved_comparison_workflow(tmp_path):
    scenarios = [
        ("positive", "Recovery", 5, 400000, "$172,400"),
        ("trapped", "Recession", 8, 200000, "$-27,600"),
        ("zero", "Expansion", 5, 0, "$-227,600"),
        ("unknown", "Hyper-Supply", 8, None, "Unavailable"),
    ]
    deals = []

    for deal_id, phase, vacancy, arv, expected_equity in scenarios:
        deal = DealProfile(id=deal_id)
        deal.acquisition_details.arv = arv
        app = AppTest.from_file(__file__, default_timeout=30)
        app.session_state["deal_profile"] = deal
        app.run()
        assert not app.exception

        app.text_input[0].set_value(f"{deal_id} address")
        app.number_input[0].set_value(1200)
        app.selectbox[1].select(phase).run()
        assert not app.exception
        assert _metrics(app)["Assumed Vacancy"] == f"{vacancy}%"
        assert deal.verdict_inputs.vacancy_pct == vacancy

        app.session_state["test_page"] = "rehab"
        app.run()
        app.number_input(key="acquisition_purchase_price").set_value(200000).run()
        assert not app.exception
        assert _metrics(app)["Total Rehab Budget"] == "$27,600"
        assert _metrics(app)["All-In Cost"] == "$227,600"
        assert _metrics(app)["Equity Captured"] == expected_equity
        assert deal.acquisition_details.arv == arv
        assert deal.verdict_inputs.vacancy_pct == vacancy
        if arv == 0:
            assert any("ARV is zero" in warning.value for warning in app.warning)
        if arv is None:
            assert _metrics(app)["Refi Loan Amount"] == "Unavailable"
            assert _metrics(app)["Cash Out"] == "Unavailable"
        deals.append(deal)

    filepath = tmp_path / "deals.json"
    save_deals(deals, str(filepath))
    records = json.loads(filepath.read_text())
    assert [record["verdict_inputs"]["vacancy_pct"] for record in records] == [5, 8, 5, 8]
    assert [record["acquisition_details"]["arv"] for record in records] == [
        400000, 200000, 0, None,
    ]
    records.extend([records[0], {"id": "malformed"}, "not a deal"])
    filepath.write_text(json.dumps(records, indent=2))
    saved = filepath.read_bytes()

    app.session_state["comparison_file"] = str(filepath)
    app.session_state["test_page"] = "comparison"
    app.run()
    assert not app.exception
    app.selectbox[0].select("equity_capture").run()
    assert not app.exception
    assert any("2 malformed" in warning.value for warning in app.warning)
    assert any("1 duplicate" in warning.value for warning in app.warning)
    table = app.dataframe[0].value
    assert isinstance(table, pd.DataFrame)
    rows = table.to_dict("records")
    assert [(row["ID"], row["Rank"], row["Equity Capture"]) for row in rows] == [
        ("positive", "1", "$172,400.00"),
        ("trapped", "2", "$-27,600.00"),
        ("zero", "3", "$-227,600.00"),
        ("unknown", "Not ranked", "Unknown"),
    ]
    assert all(row["All-In Cost"] == "$227,600.00" for row in rows)
    assert filepath.read_bytes() == saved
    assert [record["id"] for record in records[:4]] == [deal.id for deal in deals]


if __name__ == "__main__":
    import streamlit as st

    from rental_platform.pages import property_comparison
    from rental_platform.pages.acquisition_rehab_modeler import show_acquisition_rehab_modeler
    from rental_platform.pages.market_regulatory_intake import show_market_regulatory_intake
    from rental_platform.session import initialize_session_state

    initialize_session_state()
    page = st.session_state.get("test_page")
    if page == "rehab":
        show_acquisition_rehab_modeler()
    elif page == "comparison":
        original_file = property_comparison.DEALS_FILE
        property_comparison.DEALS_FILE = st.session_state["comparison_file"]
        try:
            property_comparison.show_property_comparison()
        finally:
            property_comparison.DEALS_FILE = original_file
    else:
        show_market_regulatory_intake()
