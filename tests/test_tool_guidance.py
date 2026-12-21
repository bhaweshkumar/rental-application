import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.parametrize(
    ("module", "function"),
    [
        ("market_regulatory_intake", "show_market_regulatory_intake"),
        ("acquisition_rehab_modeler", "show_acquisition_rehab_modeler"),
        ("capital_markets_simulator", "show_capital_markets_simulator"),
        ("underwriting_engine", "show_underwriting_engine"),
        ("proforma_generator", "show_proforma_generator"),
        ("tax_optimizer", "show_tax_optimizer"),
        ("profit_first_allocator", "show_profit_first_allocator"),
        ("property_comparison", "show_property_comparison"),
    ],
)
def test_advanced_tool_explains_its_purpose_and_inputs(module, function):
    script = f"""
from rental_platform.session import initialize_session_state
from rental_platform.pages.{module} import {function}
initialize_session_state()
{function}()
"""
    page = AppTest.from_string(script, default_timeout=30).run()

    assert not page.exception
    guide = next(item for item in page.expander if item.label == "About this tool")
    text = " ".join(item.value for item in guide.markdown)
    assert "Use when:" in text
    assert "Inputs:" in text
    assert "Output:" in text


def test_comparison_guidance_mentions_both_deal_sources():
    page = AppTest.from_string("""
from rental_platform.session import initialize_session_state
from rental_platform.pages.property_comparison import show_property_comparison
initialize_session_state()
show_property_comparison()
""", default_timeout=30).run()

    assert not page.exception
    guide = next(item for item in page.expander if item.label == "About this tool")
    text = " ".join(item.value for item in guide.markdown)
    assert "local JSON" in text
    assert "backend" in text
