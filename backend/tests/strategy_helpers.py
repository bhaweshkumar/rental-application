"""Test-only helper: enable a fake strategy. Never imported by app code."""
from app.services import strategies


def disable(monkeypatch, name: str = "str"):
    """Replace the registry entry `name` with a test-only disabled one (every real strategy is enabled)."""
    monkeypatch.setitem(strategies.STRATEGIES, name, strategies.Strategy(name, f"Disabled {name}", False))


def register_fake(monkeypatch, name: str = "flip", *, required: str = "purchase_price", results: dict | None = None):
    """Replace the registry entry `name` with an enabled one whose only required field is `required`."""
    def missing(profile):
        return [] if getattr(profile.acquisition_details, required, None) else [required]

    def compute(profile, **_kw):
        return {
            "engine_version": "fake", "complete": not missing(profile), "missing_fields": missing(profile),
            "missing_fields_by_step": {}, "criteria": {}, "criteria_results": {},
            "verdict": {"status": "Insufficient Data", "reasons": []},
            "outputs": {}, "output_states": {}, "market": {}, "value_add": {}, "projection": {},
            "refinance": {}, "depreciation": {}, "profit_first": {}, "financing": {},
            **(results or {}),
        }

    monkeypatch.setitem(
        strategies.STRATEGIES, name,
        strategies.Strategy(name, f"Fake {name}", True, missing, compute),
    )
