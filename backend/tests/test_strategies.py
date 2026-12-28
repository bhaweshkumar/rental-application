"""REQ-703, REQ-705: registry dispatch with a test-registered strategy."""
import pytest

from app.services import evaluation_service as svc
from app.services import strategies
from app.services.decision_service import IncompleteDecisionError, enforce_decision_rules
from tests.strategy_helpers import register_fake


def _profile(price=None):
    p = svc.build_new_profile("n", "1 Main St")
    p.acquisition_details.purchase_price = price
    return p


def test_all_five_strategies_enabled():
    assert [(s.name, s.enabled) for s in strategies.STRATEGIES.values()] == [
        ("ltr", True), ("flip", True), ("wholesale", True), ("str", True), ("multifamily", True),
    ]


def test_ltr_dispatch_equals_direct_functions():
    p = _profile(200000)
    direct = strategies.get("ltr").compute_results(p)
    assert svc.compute_results(p) == svc.compute_results(p, "ltr")
    # the dispatcher adds only the additive `*_source` keys (REQ-2606)
    assert {k: v for k, v in svc.compute_results(p)["criteria"].items() if not k.endswith("_source")} == direct["criteria"]
    assert svc.is_complete(p) is False


def test_fake_strategy_drives_missing_fields_results_and_completeness(monkeypatch):
    register_fake(monkeypatch, "flip")
    p = _profile(None)
    assert svc.compute_results(p, "flip")["missing_fields"] == ["purchase_price"]
    assert svc.is_complete(p, "flip") is False
    p = _profile(150000)
    assert svc.compute_results(p, "flip")["missing_fields"] == []
    assert svc.is_complete(p, "flip") is True
    # the same inputs under ltr are still incomplete (rent etc. missing)
    assert svc.is_complete(p, "ltr") is False


def test_enforce_decision_rules_uses_given_missing_fields(monkeypatch):
    payload = {"missing_fields": ["x"], "warnings": []}
    with pytest.raises(IncompleteDecisionError):
        enforce_decision_rules("pursue", payload, None)
    # registry-supplied missing list overrides the payload list
    enforce_decision_rules("pursue", payload, None, missing=[])
    with pytest.raises(IncompleteDecisionError):
        enforce_decision_rules("pass", {"missing_fields": [], "warnings": []}, None, missing=["purchase_price"])
    enforce_decision_rules("investigate_further", payload, None, missing=["purchase_price"])
