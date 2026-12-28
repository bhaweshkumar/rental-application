"""REQ-1801 and NFR-1801: comps calculation."""
import random
import subprocess
import sys

import pytest

from app.services.calc.comps_service import calculate_comps


def _c(price, adj=(), sq_ft=1000):
    return {"sale_price": price, "sq_ft": sq_ft, "adjustments": [{"amount": a} for a in adj]}


def _arv(prices):
    return calculate_comps([_c(p) for p in prices])


def test_req_1801_adjustments_sum_with_sign():
    r = calculate_comps([_c(400000, [8000, -3000], sq_ft=1500)])
    assert r["comps"][0]["adjusted_price"] == 405000.0
    assert r["comps"][0]["adjusted_ppsf"] == 270.0


def test_req_1801_ppsf_rounds_half_up():
    assert calculate_comps([_c(100000, sq_ft=3)])["comps"][0]["adjusted_ppsf"] == 33333.33
    assert calculate_comps([_c(1.01, sq_ft=2)])["comps"][0]["adjusted_ppsf"] == 0.51  # 0.505 half up


@pytest.mark.parametrize(
    "prices,median,low,high",
    [
        ([100, 200, 300], 200, 150, 250),
        ([100, 200, 300, 400], 250, 175, 325),
        ([100, 200, 300, 400, 500], 300, 200, 400),
        ([100, 200, 300, 400, 500, 600], 350, 225, 475),
    ],
)
def test_req_1801_median_and_type7_percentiles(prices, median, low, high):
    r = _arv(prices)
    assert (r["arv_suggestion"], r["range_low"], r["range_high"]) == (median, low, high)


def test_req_1801_fewer_than_three_is_unknown_not_zero():
    r = _arv([100, 200])
    assert r["arv_suggestion"] is None and r["range_low"] is None and r["range_high"] is None
    assert r["confidence"] is None and "at least 3" in r["reason"]


def test_req_1801_non_positive_adjusted_excluded_and_not_counted():
    r = calculate_comps([_c(100, [-100]), _c(100, [-150]), _c(200), _c(300)])
    assert [c["excluded"] for c in r["comps"]] == ["non_positive_adjusted_price"] * 2 + [None, None]
    assert r["included_count"] == 2 and r["arv_suggestion"] is None


def test_req_1801_half_cent_median_rounds_half_up():
    r = _arv([405000.005, 405000.005, 405000.005])
    assert r["arv_suggestion"] == 405000.01


def test_req_1801_confidence_high_when_tight():
    assert _arv([100, 100, 100, 100, 100])["confidence"] == "high"
    assert _arv([95, 100, 100, 100, 105])["confidence"] == "high"


def test_req_1801_confidence_boundaries():
    # spread exactly 0.10 with 5 comps: P25=95, P75=105, median 100 -> high
    assert _arv([90, 95, 100, 105, 110])["confidence"] == "high"
    # just above 0.10 -> medium
    assert _arv([90, 95, 100, 105.5, 110])["confidence"] == "medium"
    # spread exactly 0.20 with 3 comps: low 90 high 110 median 100
    assert _arv([80, 100, 120])["confidence"] == "medium"  # P25=90 P75=110 -> 0.20
    assert _arv([79, 100, 121])["confidence"] == "low"  # 0.21
    # 4 comps cannot be high even when tight
    assert _arv([100, 100, 100, 100])["confidence"] == "medium"
    assert _arv([100, 100])["confidence"] is None  # count 2


def test_req_1801_order_and_repeat_do_not_change_result():
    items = [_c(p, [a]) for p, a in [(300000, 5000), (310000, -2000), (295000, 0.1), (320000, 0.2), (305000, 1)]]
    first = calculate_comps(items)
    shuffled = items[:]
    random.Random(1).shuffle(shuffled)
    assert calculate_comps(shuffled)["arv_suggestion"] == first["arv_suggestion"]
    assert {k: v for k, v in calculate_comps(items).items() if k != "comps"} == {k: v for k, v in first.items() if k != "comps"}


def test_nfr_1801_no_float_drift_and_two_decimals():
    r = calculate_comps([_c(0.1, [0.2], sq_ft=1)])
    assert r["comps"][0]["adjusted_price"] == 0.3
    r = _arv([100.01, 200.02, 300.04])
    for key in ("arv_suggestion", "range_low", "range_high"):
        assert round(r[key], 2) == r[key]


def test_nfr_1801_module_is_framework_free():
    code = "import sys, app.services.calc.comps_service; bad=[m for m in ('fastapi','sqlmodel','pydantic') if m in sys.modules]; sys.exit(1 if bad else 0)"
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
