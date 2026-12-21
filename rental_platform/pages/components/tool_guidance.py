"""Shared explanations for optional analysis tools."""


TOOL_GUIDE = (
    ("market", "Market & regulatory", "Review property and market context.",
     "Property location and market phase.", "Vacancy can be overridden.",
     "Vacancy and regulatory risk assumptions."),
    ("rehab", "Acquisition & rehab", "Estimate the purchase and renovation budget.",
     "Purchase price, property size and rehab scope; after-repair value for equity.",
     "Contingency and refinance LTV can be adjusted.",
     "Estimated all-in cost, rehab budget and equity."),
    ("finance", "Capital markets", "Explore financing for a purchase.",
     "A positive purchase price, loan type, interest rate and term.",
     "Loan-to-value and closing-cost assumptions can be adjusted.",
     "Estimated payment, debt service and cash required."),
    ("underwriting", "Underwriting", "Evaluate the property's income and expenses.",
     "A positive purchase price and debt service, plus rent and operating expenses.",
     "Vacancy can be adjusted.", "Estimated NOI, cap rate, DSCR and cash-on-cash return."),
    ("proforma", "Proforma & DCF", "Explore a longer-term cash-flow scenario.",
     "Available operating inputs, discount rate and exit cap rate.",
     "Growth rates and holding period can be adjusted.",
     "Estimated annual projections and discounted cash flow."),
    ("tax", "Tax & refinance", "Explore depreciation or refinancing.",
     "Property purchase data for depreciation; value, financing and costs for refinancing.",
     "Land value, depreciation and refinance assumptions can be adjusted.",
     "Depreciation and refinance estimates when the required inputs are available."),
    ("profit", "Profit allocation", "Model how rental revenue could be allocated.",
     "Positive rental or other income.", "Allocation percentages can be adjusted.",
     "Estimated annual allocations and monthly sweeps."),
    ("comparison", "Compare properties", "Compare saved properties side by side.",
     "Saved local JSON or backend properties and a metric to rank.", "The selected properties can be changed.",
     "A comparison of available estimates; unknown values remain unranked."),
)


def render_tool_details(st, purpose: str, inputs: str, assumptions: str, output: str) -> None:
    st.write(f"**Use when:** {purpose}")
    st.write(f"**Inputs:** {inputs}")
    st.write(f"**Adjustable assumptions:** {assumptions}")
    st.write(f"**Output:** {output}")


def render_tool_guidance(st, key: str) -> None:
    _, _, purpose, inputs, assumptions, output = next(
        guide for guide in TOOL_GUIDE if guide[0] == key
    )
    if key != "comparison":
        deal = st.session_state["deal_profile"]
        st.caption(f"Current deal: {deal.property_details.address or 'Untitled deal'}")
    with st.expander("About this tool"):
        render_tool_details(st, purpose, inputs, assumptions, output)
