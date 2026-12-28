"""Request schema for owner default targets (Phase 25). Reuses CriteriaInputs limits (D7)."""
from app.models.schemas.evaluations import CriteriaInputs


class CriteriaDefaultsRequest(CriteriaInputs):
    """PUT replaces the whole row; null means unset, 0 is a value (D8)."""
