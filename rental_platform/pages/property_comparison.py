"""Read-only comparison page for saved CRM assessments."""
import streamlit as st

from rental_platform.pages.components.tool_guidance import render_tool_guidance
from rental_platform.services.crm_service import local_deals_file
from rental_platform.services.comparison_service import (
    METRIC_LABELS,
    ComparisonRow,
    load_saved_comparisons,
    rank_comparisons,
)
from rental_platform.services.portfolio_sources import comparison_rows, load_portfolio, local_client

DEALS_FILE = "deals.json"


def _format_metric(metric: str, value: float | None) -> str:
    if value is None:
        return "Unknown"
    if metric in {"all_in_cost", "equity_capture", "monthly_cash_flow"}:
        return f"${value:,.2f}"
    if metric == "cap_rate":
        return f"{value:.2f}%"
    return f"{value:.2f}"


def _display_row(row: ComparisonRow) -> dict[str, str | int]:
    displayed: dict[str, str | int] = {
        "Rank": row.rank if row.rank is not None else "Not ranked",
        "Property": row.property_name,
        "Status": row.status,
        "ID": row.deal_id,
        "Source": row.source,
    }
    for metric, label in METRIC_LABELS.items():
        displayed[label] = _format_metric(metric, row.metrics.get(metric))
    return displayed


def show_property_comparison() -> None:
    deals_file = local_deals_file(DEALS_FILE)
    st.header("Saved Property Comparison")
    render_tool_guidance(st, "comparison")
    st.markdown(
        "Compare saved assessment snapshots. Unknown values stay visible and "
        "are excluded from the selected ranking."
    )
    result = load_saved_comparisons(deals_file)
    portfolio = load_portfolio(local_client(), deals_file)
    if portfolio.mapping_error:
        st.error("Import status unavailable. Showing local JSON separately to avoid duplicate comparisons.")
    if portfolio.backend_error:
        st.error(portfolio.backend_error)
    if portfolio.backend_partial:
        st.warning("Backend deal list may be incomplete.")

    if result.source_error:
        st.error(f"Could not read the saved CRM data: {result.source_error}")
    if result.malformed_count:
        st.warning(
            f"Skipped {result.malformed_count} malformed saved "
            f"assessment(s)."
        )
    if result.duplicate_count:
        st.warning(
            f"Skipped {result.duplicate_count} duplicate assessment(s) by ID."
        )
    if portfolio.mappings is None:
        rows = list(result.rows)
    else:
        rows = comparison_rows(portfolio)
    if not rows:
        st.info("No matching saved assessments are available to compare.")
        return

    rows_by_id = {f"{row.source}:{row.deal_id}": row for row in rows}
    selected_ids = st.multiselect(
        "Saved assessments",
        options=list(rows_by_id),
        default=list(rows_by_id),
        format_func=lambda deal_id: (
            f"{rows_by_id[deal_id].property_name} ({deal_id})"
        ),
    )
    if not selected_ids:
        st.info("No matching saved assessments selected.")
        return

    metric = st.selectbox(
        "Rank by",
        options=list(METRIC_LABELS),
        format_func=lambda key: METRIC_LABELS[key],
    )
    direction = "lowest first" if metric == "all_in_cost" else "highest first"
    st.caption(
        f"Ranking: {METRIC_LABELS[metric]} ({direction}). Unknown values "
        "remain unranked."
    )
    ranked = rank_comparisons(
        [rows_by_id[deal_id] for deal_id in selected_ids],
        metric,
    )
    st.dataframe(
        [_display_row(row) for row in ranked],
        hide_index=True,
        use_container_width=True,
    )
