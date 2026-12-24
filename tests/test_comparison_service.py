import json

import pytest

from rental_platform.services.comparison_service import (
    load_saved_comparisons,
    rank_comparisons,
)


def _saved_deal(deal_id="complete", address="123 Main St"):
    return {
        "id": deal_id,
        "status": "Analysis",
        "property_details": {"address": address},
        "acquisition_details": {
            "purchase_price": 200000,
            "total_rehab_budget": 20000,
            "arv": 250000,
        },
        "capital_markets_details": {"annual_debt_service": 12000},
        "verdict_inputs": {
            "monthly_rent": 2000,
            "monthly_other_income": 0,
            "vacancy_pct": 5,
        },
        "expense_line_items": {
            "annual_property_taxes": 2400,
            "annual_insurance": 1200,
            "monthly_hoa": 100,
            "monthly_property_management": 100,
            "monthly_maintenance_reserve": 100,
            "monthly_owner_paid_utilities": 0,
            "monthly_other_expenses": 0,
        },
    }


def test_comparison_calculates_saved_deal_metrics_without_mutating_source(tmp_path):
    source_record = _saved_deal()
    original_json = json.dumps([source_record], indent=2)
    filepath = tmp_path / "deals.json"
    filepath.write_text(original_json, encoding="utf-8")

    result = load_saved_comparisons(str(filepath))

    assert len(result.rows) == 1
    metrics = result.rows[0].metrics
    assert metrics["all_in_cost"] == pytest.approx(220000)
    assert metrics["equity_capture"] == pytest.approx(30000)
    assert metrics["monthly_cash_flow"] == pytest.approx(300)
    assert metrics["cap_rate"] == pytest.approx(7.8)
    assert metrics["dscr"] == pytest.approx(1.3)
    assert filepath.read_text(encoding="utf-8") == original_json
    assert source_record["acquisition_details"]["total_rehab_budget"] == 20000


def test_unknown_metrics_stay_visible_but_are_excluded_from_ranking(tmp_path):
    complete = _saved_deal()
    incomplete = _saved_deal("incomplete", "456 Oak Ave")
    incomplete["acquisition_details"].pop("arv")
    incomplete["verdict_inputs"].pop("monthly_rent")
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([complete, incomplete]), encoding="utf-8")

    result = load_saved_comparisons(str(filepath))
    ranked = rank_comparisons(result.rows, "equity_capture")

    incomplete_row = next(row for row in ranked if row.deal_id == "incomplete")
    complete_row = next(row for row in ranked if row.deal_id == "complete")
    assert incomplete_row.metrics["equity_capture"] is None
    assert incomplete_row.metrics["monthly_cash_flow"] is None
    assert incomplete_row.rank is None
    assert complete_row.rank == 1


def test_explicit_zero_arv_is_distinct_from_unknown_arv(tmp_path):
    zero_arv = _saved_deal("zero-arv")
    zero_arv["acquisition_details"]["arv"] = 0
    unknown_arv = _saved_deal("unknown-arv")
    unknown_arv["acquisition_details"].pop("arv")
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([zero_arv, unknown_arv]), encoding="utf-8")

    result = load_saved_comparisons(str(filepath))

    zero_row = next(row for row in result.rows if row.deal_id == "zero-arv")
    unknown_row = next(row for row in result.rows if row.deal_id == "unknown-arv")
    assert zero_row.metrics["equity_capture"] == pytest.approx(-220000)
    assert unknown_row.metrics["equity_capture"] is None


def test_explicit_zero_rent_is_known_but_zero_debt_does_not_define_dscr(tmp_path):
    incomplete = _saved_deal()
    incomplete["verdict_inputs"]["monthly_rent"] = 0
    incomplete["capital_markets_details"]["annual_debt_service"] = 0
    incomplete["expense_line_items"]["monthly_property_management"] = 0
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([incomplete]), encoding="utf-8")

    row = load_saved_comparisons(str(filepath)).rows[0]

    assert row.metrics["equity_capture"] == pytest.approx(30000)
    assert row.metrics["monthly_cash_flow"] == pytest.approx(-500)
    assert row.metrics["cap_rate"] == pytest.approx(-3)
    assert row.metrics["dscr"] is None


def test_dscr_ranking_excludes_cash_purchase_with_zero_debt(tmp_path):
    cash = _saved_deal("cash")
    cash["capital_markets_details"]["annual_debt_service"] = 0
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([cash, _saved_deal()]), encoding="utf-8")

    ranked = rank_comparisons(load_saved_comparisons(filepath).rows, "dscr")

    assert [(row.deal_id, row.rank) for row in ranked] == [
        ("complete", 1), ("cash", None)
    ]
    assert ranked[0].metrics["dscr"] == pytest.approx(1.3)
    assert ranked[1].metrics["dscr"] is None


@pytest.mark.parametrize(
    ("debt_service", "expected_cash_flow"),
    [(0, 1300), (-1, None), (None, None)],
)
def test_cash_flow_requires_nonnegative_known_debt_service(
    tmp_path, debt_service, expected_cash_flow
):
    deal = _saved_deal()
    if debt_service is None:
        deal["capital_markets_details"].pop("annual_debt_service")
    else:
        deal["capital_markets_details"]["annual_debt_service"] = debt_service
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([deal]), encoding="utf-8")

    row = load_saved_comparisons(filepath).rows[0]

    if expected_cash_flow is None:
        assert row.metrics["monthly_cash_flow"] is None
    else:
        assert row.metrics["monthly_cash_flow"] == pytest.approx(expected_cash_flow)
        assert rank_comparisons([row], "monthly_cash_flow")[0].rank == 1
    assert row.metrics["dscr"] is None


def test_ranking_uses_metric_direction_and_keeps_unknown_rows_unranked(tmp_path):
    complete = _saved_deal()
    less_expensive = _saved_deal("lower-cost", "456 Oak Ave")
    less_expensive["acquisition_details"]["purchase_price"] = 150000
    unknown = _saved_deal("unknown-cost", "789 Pine St")
    unknown["acquisition_details"].pop("total_rehab_budget")
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([complete, less_expensive, unknown]), encoding="utf-8")

    result = load_saved_comparisons(str(filepath))

    by_cost = rank_comparisons(result.rows, "all_in_cost")
    assert [(row.deal_id, row.rank) for row in by_cost] == [
        ("lower-cost", 1),
        ("complete", 2),
        ("unknown-cost", None),
    ]

    by_equity = rank_comparisons(result.rows, "equity_capture")
    assert [(row.deal_id, row.rank) for row in by_equity] == [
        ("lower-cost", 1),
        ("complete", 2),
        ("unknown-cost", None),
    ]


def test_malformed_and_duplicate_records_are_reported_and_not_compared_twice(tmp_path):
    duplicate = _saved_deal()
    malformed = {"id": "missing-property"}
    filepath = tmp_path / "deals.json"
    filepath.write_text(
        json.dumps([duplicate, _saved_deal(), malformed, "not a deal"]),
        encoding="utf-8",
    )

    result = load_saved_comparisons(str(filepath))

    assert [row.deal_id for row in result.rows] == ["complete"]
    assert result.duplicate_count == 1
    assert result.malformed_count == 2


def test_oversized_numeric_input_is_unknown_without_blocking_other_deals(tmp_path):
    oversized = _saved_deal("oversized")
    oversized["acquisition_details"]["purchase_price"] = 10**400
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([oversized, _saved_deal()]), encoding="utf-8")

    result = load_saved_comparisons(filepath)

    assert [row.deal_id for row in result.rows] == ["oversized", "complete"]
    assert result.rows[0].metrics["all_in_cost"] is None
    assert result.rows[0].metrics["equity_capture"] is None
    assert result.rows[0].metrics["cap_rate"] is None
    assert result.rows[1].metrics["all_in_cost"] == pytest.approx(220000)


@pytest.mark.parametrize(
    "overrides",
    [
        {"annual_property_taxes": 1e308, "annual_insurance": 1e308},
        {"monthly_hoa": 1e308, "monthly_property_management": 1e308},
        {"monthly_hoa": 1e308},
        {"annual_property_taxes": 1e308, "monthly_hoa": 1e307},
    ],
)
def test_overflowing_expense_total_makes_operating_metrics_unavailable(tmp_path, overrides):
    overflow = _saved_deal("overflow")
    overflow["expense_line_items"] = {
        key: 0 for key in overflow["expense_line_items"]
    }
    overflow["expense_line_items"].update(overrides)
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([overflow, _saved_deal()]), encoding="utf-8")

    rows = load_saved_comparisons(filepath).rows
    assert rows[0].metrics["all_in_cost"] == pytest.approx(220000)
    assert rows[0].metrics["equity_capture"] == pytest.approx(30000)
    for metric in ("monthly_cash_flow", "cap_rate", "dscr"):
        assert rows[0].metrics[metric] is None
        assert [(row.deal_id, row.rank) for row in rank_comparisons(rows, metric)] == [
            ("complete", 1), ("overflow", None)
        ]


def test_large_finite_expense_total_remains_available(tmp_path):
    deal = _saved_deal()
    deal["expense_line_items"]["monthly_hoa"] = 1e300
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([deal]), encoding="utf-8")

    metrics = load_saved_comparisons(filepath).rows[0].metrics

    assert metrics["monthly_cash_flow"] == pytest.approx(-1e300)
    assert metrics["cap_rate"] == pytest.approx(-6e297)
    assert metrics["dscr"] == pytest.approx(-1e297)


@pytest.mark.parametrize(
    ("section", "overrides", "unavailable"),
    [
        ("acquisition_details", {"purchase_price": 1e308, "total_rehab_budget": 1e308},
         ("all_in_cost", "equity_capture")),
        ("verdict_inputs", {"monthly_rent": 1e308, "monthly_other_income": 1e308},
         ("monthly_cash_flow", "cap_rate", "dscr")),
        ("verdict_inputs", {"monthly_rent": 1e308, "vacancy_pct": 100},
         ("monthly_cash_flow", "cap_rate", "dscr")),
        ("acquisition_details", {"purchase_price": 1e-308},
         ("cap_rate",)),
        ("acquisition_details", {"purchase_price": 1e-303},
         ("cap_rate",)),
        ("capital_markets_details", {"annual_debt_service": 1e-308},
         ("dscr",)),
    ],
)
def test_overflowed_metrics_are_unavailable_and_unranked(
    tmp_path, section, overrides, unavailable
):
    overflow = _saved_deal("overflow")
    overflow[section].update(overrides)
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([overflow, _saved_deal()]), encoding="utf-8")

    rows = load_saved_comparisons(filepath).rows
    for metric in unavailable:
        assert rows[0].metrics[metric] is None
        assert [(row.deal_id, row.rank) for row in rank_comparisons(rows, metric)] == [
            ("complete", 1), ("overflow", None)
        ]


def test_cash_flow_overflow_does_not_hide_finite_other_metrics(tmp_path):
    overflow = _saved_deal("overflow")
    overflow["verdict_inputs"]["monthly_rent"] = 0
    overflow["expense_line_items"] = {
        key: 0 for key in overflow["expense_line_items"]
    }
    overflow["expense_line_items"]["annual_property_taxes"] = 1e308
    overflow["capital_markets_details"]["annual_debt_service"] = 1e308
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([overflow]), encoding="utf-8")

    metrics = load_saved_comparisons(filepath).rows[0].metrics

    assert metrics["monthly_cash_flow"] is None
    assert metrics["cap_rate"] == pytest.approx(-5e304)
    assert metrics["dscr"] == pytest.approx(-1)


@pytest.mark.parametrize("purchase_price", [None, 0, -1])
@pytest.mark.parametrize("debt_service", [0, 12000])
def test_invalid_purchase_price_excludes_all_purchase_dependent_metrics_from_ranking(
    tmp_path, purchase_price, debt_service
):
    invalid = _saved_deal("invalid")
    invalid["acquisition_details"]["purchase_price"] = purchase_price
    invalid["capital_markets_details"]["annual_debt_service"] = debt_service
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([invalid, _saved_deal()]), encoding="utf-8")

    rows = load_saved_comparisons(filepath).rows
    for metric in ("all_in_cost", "equity_capture", "monthly_cash_flow", "cap_rate", "dscr"):
        ranked = rank_comparisons(rows, metric)
        assert [(row.deal_id, row.rank) for row in ranked] == [
            ("complete", 1), ("invalid", None)
        ]
        assert ranked[1].metrics[metric] is None


@pytest.mark.parametrize("asset_type", [[], {}, 42, None])
def test_non_string_asset_type_does_not_block_comparison(tmp_path, asset_type):
    invalid = _saved_deal("invalid")
    invalid["property_details"]["asset_type"] = asset_type
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([invalid, _saved_deal()]), encoding="utf-8")

    result = load_saved_comparisons(filepath)

    assert [row.deal_id for row in result.rows] == ["invalid", "complete"]
    assert result.rows[0].metrics == result.rows[1].metrics
    assert result.malformed_count == 0


@pytest.mark.parametrize("asset_type", ["Condo", "Townhome"])
def test_zero_expenses_are_known_for_operating_metrics(tmp_path, asset_type):
    deal = _saved_deal()
    deal["property_details"]["asset_type"] = asset_type
    deal["expense_line_items"] = {key: 0 for key in deal["expense_line_items"]}
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([deal]), encoding="utf-8")

    metrics = load_saved_comparisons(filepath).rows[0].metrics

    assert metrics["all_in_cost"] == pytest.approx(220000)
    assert metrics["monthly_cash_flow"] == pytest.approx(900)
    assert metrics["cap_rate"] == pytest.approx(11.4)
    assert metrics["dscr"] == pytest.approx(1.9)
    del deal["expense_line_items"]["monthly_hoa"]
    filepath.write_text(json.dumps([deal]), encoding="utf-8")
    assert load_saved_comparisons(filepath).rows[0].metrics["monthly_cash_flow"] is None


def test_empty_or_missing_saved_file_returns_no_matches(tmp_path):
    result = load_saved_comparisons(str(tmp_path / "not-created.json"))

    assert result.rows == ()
    assert result.malformed_count == 0
    assert result.duplicate_count == 0


def test_malformed_json_is_reported_as_malformed_input(tmp_path):
    filepath = tmp_path / "deals.json"
    filepath.write_text("{invalid json", encoding="utf-8")

    result = load_saved_comparisons(str(filepath))

    assert result.rows == ()
    assert result.malformed_count == 1
    assert result.source_error


def test_invalid_utf8_is_reported_as_malformed_input_without_mutation(tmp_path):
    filepath = tmp_path / "deals.json"
    original = b'[{"id": "\xff"}]'
    filepath.write_bytes(original)

    result = load_saved_comparisons(filepath)

    assert result.rows == ()
    assert result.malformed_count == 1
    assert result.source_error
    assert filepath.read_bytes() == original


from rental_platform.services.comparison_service import rank_metric_values  # noqa: E402


def test_values_descending_and_ascending_directions():
    assert rank_metric_values([1, 3, 2], "cap_rate") == [(1, 1), (2, 2), (0, 3)]
    assert rank_metric_values([1, 3, 2], "all_in_cost") == [(0, 1), (2, 2), (1, 3)]


def test_values_ties_use_standard_competition_ranking_stable_by_input():
    assert rank_metric_values([5, 9, 5, 1], "dscr") == [(1, 1), (0, 2), (2, 2), (3, 4)]


def test_values_unknown_last_in_input_order_never_ranked():
    assert rank_metric_values([None, 2, None, 4], "dscr") == [(3, 1), (1, 2), (0, None), (2, None)]


def test_values_explicit_zero_is_ranked():
    assert rank_metric_values([None, 0, -1], "monthly_cash_flow") == [(1, 1), (2, 2), (0, None)]


def test_values_all_unknown_and_bad_metric():
    assert rank_metric_values([None, None], "dscr") == [(0, None), (1, None)]
    with pytest.raises(ValueError):
        rank_metric_values([1], "bogus")
