"""Decision rules and error types for the decision loop (REQ-DEC-03, REQ-DEC-04)."""
from typing import Optional


class IncompleteDecisionError(Exception):
    def __init__(self, missing_fields: list[str], missing_fields_by_step: dict[str, list[str]]):
        super().__init__("Decision blocked: required fields are missing")
        self.missing_fields = missing_fields
        self.missing_fields_by_step = missing_fields_by_step


class WarningsNotAcknowledgedError(Exception):
    def __init__(self, warnings: list[dict]):
        super().__init__("Warnings must be acknowledged before this decision")
        self.warnings = warnings


def enforce_decision_rules(
    decision_type: str,
    payload: dict,
    acknowledged: Optional[list[str]],
    missing: Optional[list[str]] = None,
    by_step=None,
) -> None:
    """Pursue and pass need no missing fields and every current warning acknowledged.

    Investigate further is always allowed; missing fields and warnings are stored.
    `missing` is the strategy registry's list; it defaults to the payload's.
    """
    if decision_type == "investigate_further":
        return
    if missing is None:
        missing = payload["missing_fields"]
    if missing:
        if by_step is None:
            from app.services.calc.verdict_service import missing_fields_by_step as by_step

        raise IncompleteDecisionError(list(missing), by_step(missing))
    required = {warning["code"] for warning in payload["warnings"]}
    if required - set(acknowledged or []):
        raise WarningsNotAcknowledgedError(payload["warnings"])
