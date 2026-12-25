"""Webhook lead intake (Phase 5d, REQ-534 to REQ-538). Errors name fields, never values."""
import math
import re
from datetime import datetime, timezone

from pydantic import ValidationError

from app.models.schemas.evaluations import EvaluationInputs
from app.services import evaluation_service as svc
from app.services.crm_import_service import normalize_address
from app.services.property_csv_import_service import _row_inputs

MAX_BODY_BYTES = 64 * 1024
DELIVERY_ID_RE = re.compile(r"[\x20-\x7e]{1,128}")
_FACT_FIELDS = (
    "state", "asset_type", "sq_ft", "year_built", "purchase_price", "monthly_rent",
    "annual_property_taxes", "annual_insurance", "monthly_hoa",
)
_TEXT_LIMITS = {"contact_name": 100, "contact_phone": 40, "notes": 1000}
_ALLOWED = {"address", *_FACT_FIELDS, *_TEXT_LIMITS}


class PayloadError(ValueError):
    """Carries field names only."""

    def __init__(self, fields: list[str]):
        super().__init__("invalid fields")
        self.fields = sorted(set(fields))


def _cell(name: str, value) -> str:
    """Numbers and strictly numeric strings become a plain decimal cell; blank or null means unknown."""
    if value is None:
        return ""
    if isinstance(value, bool):
        raise ValueError
    if name in ("state", "asset_type"):
        if not isinstance(value, str):
            raise ValueError
        return value
    if isinstance(value, (int, float)):
        try:
            if not math.isfinite(value):
                raise ValueError
            return f"{value:f}"
        except OverflowError:  # integers beyond float range
            raise ValueError
    if isinstance(value, str):
        value = value.strip()
        if value and not re.fullmatch(r"\d+(\.\d+)?", value):  # negatives, signs, commas, symbols rejected
            raise ValueError
        return value
    raise ValueError


def parse_lead(payload) -> tuple[str, EvaluationInputs | None, dict]:
    """Return address, inputs and contact extras; raise PayloadError naming bad fields."""
    if not isinstance(payload, dict):
        raise PayloadError(["body"])
    bad = ["unknown_field" for k in payload if k not in _ALLOWED]  # sender key text is data; never echoed
    address = payload.get("address")
    if not isinstance(address, str) or not normalize_address(address.strip()) or len(address.strip()) > 300:
        bad.append("address")
    cells: dict[str, str] = {"address": "x"}
    for name in _FACT_FIELDS:
        try:
            cells[name] = _cell(name, payload.get(name))
        except ValueError:
            bad.append(name)
    extras: dict = {}
    for name, limit in _TEXT_LIMITS.items():
        value = payload.get(name)
        if value is None:
            continue
        if not isinstance(value, str) or len(value.strip()) > limit:
            bad.append(name)
        elif value.strip():
            extras[name] = value.strip()
    if bad:
        raise PayloadError(bad)
    try:
        inputs, bad = _row_inputs(cells)
    except ValidationError as exc:
        raise PayloadError([str(e["loc"][-1]) for e in exc.errors()])
    if bad:
        raise PayloadError(bad)
    return address.strip(), inputs, extras


def build_lead_profile(address: str, inputs: EvaluationInputs | None, extras: dict, delivery_id: str | None):
    profile = svc.build_new_profile(address, address)
    if inputs is not None:
        profile = svc.apply_inputs(profile, inputs, scoped_zero=False)
    lead = {"source": "webhook", "received_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}
    if delivery_id:
        lead["delivery_id"] = delivery_id
    profile.other_details["lead"] = lead | extras
    return profile
