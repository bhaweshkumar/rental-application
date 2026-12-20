import streamlit as st

from rental_platform.pages.deal_verdict_wizard import show_deal_verdict_wizard
from rental_platform.pages.market_regulatory_intake import show_market_regulatory_intake
from rental_platform.session import initialize_session_state

initialize_session_state()
if st.session_state.get("test_page") == "wizard":
    show_deal_verdict_wizard()
else:
    show_market_regulatory_intake()
