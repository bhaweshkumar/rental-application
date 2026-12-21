"""
Rental Platform — main Streamlit entry point.

Run with:
  streamlit run app.py
"""
import streamlit as st

from rental_platform.pages.acquisition_rehab_modeler import show_acquisition_rehab_modeler
from rental_platform.pages.capital_markets_simulator import show_capital_markets_simulator
from rental_platform.pages.crm_funnel import show_crm_funnel
from rental_platform.pages.dashboard import show_dashboard
from rental_platform.pages.deal_summary_report import show_deal_summary_report
from rental_platform.pages.deal_verdict_wizard import show_deal_verdict_wizard
from rental_platform.pages.market_regulatory_intake import show_market_regulatory_intake
from rental_platform.pages.property_comparison import show_property_comparison
from rental_platform.pages.proforma_generator import show_proforma_generator
from rental_platform.pages.profit_first_allocator import show_profit_first_allocator
from rental_platform.pages.settings_page import show_settings_page
from rental_platform.pages.tax_optimizer import show_tax_optimizer
from rental_platform.pages.underwriting_engine import show_underwriting_engine
from rental_platform.session import initialize_session_state


def main() -> None:
    st.set_page_config(
        page_title="Passive Real Estate Underwriting Engine",
        layout="wide",
    )
    initialize_session_state()

    pages = {
        "Home": [
            st.Page(show_dashboard, title="Home", default=True),
        ],
        "Deals": [
            st.Page(show_crm_funnel, title="Deal pipeline"),
            st.Page(show_property_comparison, title="Compare properties"),
        ],
        "Analyze": [
            st.Page(show_deal_verdict_wizard, title="Guided analysis"),
        ],
        "Advanced tools": [
            st.Page(show_market_regulatory_intake, title="Market & regulatory"),
            st.Page(show_acquisition_rehab_modeler, title="Acquisition & rehab"),
            st.Page(show_capital_markets_simulator, title="Capital markets"),
            st.Page(show_underwriting_engine, title="Underwriting"),
            st.Page(show_proforma_generator, title="Proforma & DCF"),
            st.Page(show_tax_optimizer, title="Tax & refinance"),
            st.Page(show_profit_first_allocator, title="Profit allocation"),
        ],
        "Reports": [
            st.Page(show_deal_summary_report, title="Deal summary"),
        ],
        "Settings": [
            st.Page(show_settings_page, title="Settings & integrations"),
        ],
    }

    st.session_state["_navigation_targets"] = {
        "analysis": pages["Analyze"][0],
        "deals": pages["Deals"][0],
        "comparison": pages["Deals"][1],
        "market": pages["Advanced tools"][0],
        "rehab": pages["Advanced tools"][1],
        "finance": pages["Advanced tools"][2],
        "underwriting": pages["Advanced tools"][3],
        "proforma": pages["Advanced tools"][4],
        "tax": pages["Advanced tools"][5],
        "profit": pages["Advanced tools"][6],
    }
    pg = st.navigation(pages)
    pg.run()


if __name__ == "__main__":
    main()
