"""Profit First Allocator page."""
import math
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction

import streamlit as st

from rental_platform.pages.components.tool_guidance import render_tool_guidance
from rental_platform.models import ProfitFirstOutputs
from rental_platform.services.profit_first_service import calculate_profit_first_allocations
from rental_platform.services.verdict_service import get_missing_fields_for_step
from rental_platform.session import mark_profile_mutated


_TAPS = (
    ("profit_tap_pct", "Profit"),
    ("owners_pay_tap_pct", "Owner Pay"),
    ("tax_tap_pct", "Tax"),
    ("opex_tap_pct", "OpEx"),
)


def _valid_amount(value):
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and (not isinstance(value, float) or math.isfinite(value))
        and value >= 0
    )


def _format_cents(cents):
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return f"{sign}${dollars:,}.{remainder:02d}"


def _rounded_cents(amount):
    return int(
        (Decimal(str(amount)) * 100).to_integral_value(rounding=ROUND_HALF_EVEN)
    )


def _allocate_cents(gross_cents, inputs):
    shares = [
        Fraction(gross_cents) * Fraction(str(getattr(inputs, field))) / 100
        for field, _ in _TAPS
    ]
    cents = [share.numerator // share.denominator for share in shares]
    order = sorted(range(len(shares)), key=lambda i: shares[i] - cents[i], reverse=True)
    for index in order[:gross_cents - sum(cents)]:
        cents[index] += 1
    return cents


def show_profit_first_allocator() -> None:
    st.header("Profit First Allocator")
    render_tool_guidance(st, "profit")
    st.markdown(
        "Apply the Profit First methodology to your rental income. "
        "Set Target Allocation Percentages (TAPs) for each bucket."
    )

    deal_profile = st.session_state["deal_profile"]
    pf_inputs = deal_profile.profit_first_inputs
    vi = deal_profile.verdict_inputs

    # Validate stored individual values before passing them to Streamlit widgets.
    try:
        calculate_profit_first_allocations(None, pf_inputs)
    except ValueError as exc:
        if "must total exactly" not in str(exc):
            deal_profile.profit_first_outputs = ProfitFirstOutputs()
            mark_profile_mutated()
            st.error(f"Invalid TAP: {exc}")
            return

    with st.container(border=True):
        st.subheader("Target Allocation Percentages (TAPs)")
        columns = st.columns(4)
        for column, (field, label) in zip(columns, _TAPS):
            with column:
                value = st.slider(
                    f"{label} (%)", 0.0, 100.0, float(getattr(pf_inputs, field)), 0.01
                )
            setattr(pf_inputs, field, value)

    # Clear previous results before validation so stale guidance cannot be reused.
    deal_profile.profit_first_outputs = ProfitFirstOutputs()
    mark_profile_mutated()
    try:
        calculate_profit_first_allocations(None, pf_inputs)
    except ValueError:
        total = sum(Decimal(str(getattr(pf_inputs, field))) for field, _ in _TAPS)
        for _, label in _TAPS:
            st.error(
                f"{label} (%): TAPs must total exactly 100% "
                f"(current total: {format(total.normalize(), 'f')}%)."
            )
        return

    if not _valid_amount(vi.monthly_rent) or not _valid_amount(vi.monthly_other_income):
        st.warning("Annual gross revenue unavailable: enter valid monthly rent and other income.")
        return

    gross_income = (vi.monthly_rent + vi.monthly_other_income) * 12
    if gross_income <= 0:
        st.warning("Annual gross revenue unavailable: enter positive rent or other income.")
        return

    true_opex = deal_profile.verdict_outputs.annual_operating_expenses
    # Underwriting's default zero does not distinguish missing expenses from known zero.
    opex_valid = (
        _valid_amount(true_opex)
        and true_opex > 0
        and not get_missing_fields_for_step("expenses", deal_profile)
    )
    try:
        pf_outputs = calculate_profit_first_allocations(
            gross_income, pf_inputs, true_opex if opex_valid else None
        )
    except (ValueError, OverflowError) as exc:
        st.warning(f"Annual gross revenue unavailable: {exc}")
        return
    deal_profile.profit_first_outputs = pf_outputs

    gross_cents = _rounded_cents(gross_income)
    profit_cents, owners_pay_cents, tax_cents, opex_cents = _allocate_cents(
        gross_cents, pf_inputs
    )

    with st.container(border=True):
        st.subheader(f"Annual Allocations (Gross: {_format_cents(gross_cents)}/year)")
        st.caption(
            "Displayed annual cents use largest-remainder allocation; ties go to "
            "Profit, Owner Pay, Tax, then OpEx."
        )
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Profit", _format_cents(profit_cents))
        c2.metric("Owner Pay", _format_cents(owners_pay_cents))
        c3.metric("Tax Reserve", _format_cents(tax_cents))
        c4.metric("OpEx", _format_cents(opex_cents))

        c1, c2 = st.columns(2)
        c1.metric("Annual OpEx Limit", f"${pf_outputs.opex_limit:,.0f}")
        c2.metric("True Annual OpEx", f"${true_opex:,.0f}" if opex_valid else "Unavailable")
        if not opex_valid:
            st.warning("OpEx status unavailable: complete valid operating expenses in underwriting.")
        elif pf_outputs.opex_status == "Operationally Bloated":
            st.warning("Operationally Bloated: true annual OpEx exceeds the modeled limit.")
        else:
            st.info("OpEx status: Within modeled limit.")

    with st.container(border=True):
        st.subheader("Monthly sweep guide")
        st.caption(
            "Planning estimates in USD: split each monthly allocation between the 10th "
            "and 25th; an extra cent goes to the 25th."
        )
        for key, label in (("profit", "Profit"), ("owners_pay", "Owner Pay"),
                           ("tax", "Tax"), ("opex", "OpEx")):
            monthly_cents = int(
                (Decimal(str(pf_outputs.monthly_sweeps[key])) * 100).to_integral_value(
                    rounding=ROUND_HALF_EVEN
                )
            )
            first_cents = monthly_cents // 2
            st.markdown(
                f"**{label}:** Monthly {_format_cents(monthly_cents)} · "
                f"10th {_format_cents(first_cents)} · "
                f"25th {_format_cents(monthly_cents - first_cents)}"
            )

    if pf_outputs.opex_status == "Within modeled limit":
        st.success("Profit allocation updated.")
