"""Service-level ports of the phase 2 workflow and missing-purchase page tests."""
import json
from dataclasses import asdict

import pytest

from rental_platform.models import DealProfile
from rental_platform.services.brrrr_service import calculate_brrrr_metrics
from rental_platform.services.comparison_service import (
    load_saved_comparisons,
    rank_comparisons,
)
from rental_platform.services.market_service import apply_market_assumptions
from rental_platform.services.rehab_service import calculate_rehab_costs
from rental_platform.services.verdict_service import refresh_deal_calculations

SCENARIOS = [
    ("positive", "Recovery", 5, 400000, 172400),
    ("trapped", "Recession", 8, 200000, -27600),
    ("zero", "Expansion", 5, 0, -227600),
    ("unknown", "Hyper-Supply", 8, None, None),
]


def _build_deal(deal_id, phase, arv):
    deal = DealProfile(id=deal_id)
    deal.acquisition_details.arv = arv
    prop = deal.property_details
    prop.address = f"{deal_id} address"
    prop.sq_ft = 1200
    prop.market_phase = phase
    apply_market_assumptions(deal)
    acq = deal.acquisition_details
    acq.purchase_price = 200000
    rehab = calculate_rehab_costs(prop.sq_ft, acq.rehab_level, acq.contingency_pct)
    acq.base_rehab_cost, _, acq.total_rehab_budget = rehab
    refresh_deal_calculations(deal)
    return deal


@pytest.mark.parametrize(("deal_id", "phase", "vacancy", "arv", "equity"), SCENARIOS)
def test_market_phase_vacancy_and_rehab_brrrr(deal_id, phase, vacancy, arv, equity):
    deal = _build_deal(deal_id, phase, arv)
    assert deal.verdict_inputs.vacancy_pct == vacancy
    assert deal.property_details.vacancy_pct == vacancy
    assert deal.acquisition_details.total_rehab_budget == pytest.approx(27600)
    assert deal.acquisition_details.arv == arv

    acq = deal.acquisition_details
    brrrr = calculate_brrrr_metrics(
        acq.purchase_price, acq.total_rehab_budget, acq.arv, acq.refi_ltv_pct
    )
    assert brrrr.all_in_cost == pytest.approx(227600)
    if equity is None:
        assert brrrr.equity_capture is None
        assert brrrr.refi_loan_amount is None
        assert brrrr.cash_out_proceeds is None
    else:
        assert brrrr.equity_capture == pytest.approx(equity)
        assert brrrr.refi_loan_amount == pytest.approx(arv * 0.75)


def test_saved_comparison_ranking_and_malformed_duplicate_handling(tmp_path):
    deals = [_build_deal(s[0], s[1], s[3]) for s in SCENARIOS]
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps([asdict(deal) for deal in deals]))
    records = json.loads(filepath.read_text())
    assert [r["verdict_inputs"]["vacancy_pct"] for r in records] == [5, 8, 5, 8]
    assert [r["acquisition_details"]["arv"] for r in records] == [400000, 200000, 0, None]

    records.extend([records[0], {"id": "malformed"}, "not a deal"])
    filepath.write_text(json.dumps(records, indent=2))
    saved = filepath.read_bytes()

    result = load_saved_comparisons(filepath)
    assert result.malformed_count == 2
    assert result.duplicate_count == 1
    assert result.source_error is None
    ranked = rank_comparisons(result.rows, "equity_capture")
    assert [(r.deal_id, r.rank, r.metrics["equity_capture"]) for r in ranked] == [
        ("positive", 1, pytest.approx(172400)),
        ("trapped", 2, pytest.approx(-27600)),
        ("zero", 3, pytest.approx(-227600)),
        ("unknown", None, None),
    ]
    assert all(r.metrics["all_in_cost"] == pytest.approx(227600) for r in ranked)
    assert filepath.read_bytes() == saved
    assert [r.deal_id for r in result.rows] == [d.id for d in deals]


def test_rank_comparisons_rejects_unknown_metric():
    with pytest.raises(ValueError):
        rank_comparisons([], "nope")


def test_missing_purchase_price_not_mutated_and_cash_metrics_unknown():
    deal = DealProfile()
    deal.acquisition_details.purchase_price = None
    refresh_deal_calculations(deal)
    assert deal.acquisition_details.purchase_price is None
    assert deal.capital_markets_details.loan_amount == 0.0
    assert deal.capital_markets_details.monthly_payment == 0.0
    out = deal.verdict_outputs
    assert out.total_cash_required is None
    assert out.cash_on_cash_return is None
    assert out.cap_rate is None
    assert out.dscr is None


def test_unknown_repairs_with_known_purchase_still_computes_precise_cash():
    """Service treats unknown repairs as 0; page hides the figure (page_only_logic)."""
    deal = DealProfile()
    deal.verdict_inputs.rent_ready_repairs = None
    refresh_deal_calculations(deal)
    assert deal.verdict_outputs.total_cash_required is not None
