"""Explicit import of legacy CRM JSON deals (FR-06) as incomplete evaluations.

Legacy record shape (asdict(DealProfile), see comparison_service.load_saved_comparisons):
{id, status, property_details{address,asset_type,state,sq_ft,year_built},
 acquisition_details{purchase_price}, verdict_inputs{monthly_rent,monthly_other_income},
 expense_line_items{...}}. Only fields present in a record are mapped; the rest stay unknown.
"""
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pydantic import ValidationError

from app.models.schemas.evaluations import EvaluationInputs
from app.services import evaluation_service as svc

MAX_IMPORT_BYTES = 5 * 1024 * 1024  # 5 MB; larger uploads are rejected with 413.

_EXPENSE_KEYS = (
    "annual_property_taxes", "annual_insurance", "monthly_hoa", "monthly_property_management",
    "monthly_maintenance_reserve", "monthly_owner_paid_utilities", "monthly_other_expenses",
)


def normalize_address(address: str) -> str:
    """Duplicate key (Q-3): lowercase, punctuation stripped, whitespace collapsed."""
    return " ".join(re.sub(r"[^\w\s]", "", address.lower()).split())


def preserve_source(directory: str | Path, raw: bytes, prefix: str = "crm-import", extension: str = "json") -> Path:
    """Write the raw bytes unchanged under a generated name (never the client filename)."""
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(directory, 0o700)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"{prefix}-{stamp}-{secrets.token_hex(4)}.{extension}"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(raw)
    return path


def _section(record: dict, key: str) -> dict:
    value = record.get(key)
    return value if isinstance(value, dict) else {}


def _inputs(record: dict) -> EvaluationInputs:
    prop, acq = _section(record, "property_details"), _section(record, "acquisition_details")
    vi, exp = _section(record, "verdict_inputs"), _section(record, "expense_line_items")
    data: dict = {}
    if (p := {k: prop[k] for k in ("asset_type", "state", "sq_ft", "year_built") if prop.get(k) is not None}):
        data["property"] = p
    if acq.get("purchase_price") is not None:
        data["purchase_price"] = acq["purchase_price"]
    if (i := {k: vi[k] for k in ("monthly_rent", "monthly_other_income") if vi.get(k) is not None}):
        data["income"] = i
    if (e := {k: exp[k] for k in _EXPENSE_KEYS if exp.get(k) is not None}):
        data["expenses"] = e
    return EvaluationInputs.model_validate(data)


def import_records(records: list, existing: dict[str, str], create: Callable) -> dict:
    """existing maps normalized address -> evaluation id (archived included).

    create(profile) persists one profile atomically and returns an object with .id.
    """
    result: dict = {"imported": [], "skipped": [], "failed": []}
    seen: dict[str, int] = {}
    for index, record in enumerate(records):
        try:
            address = _section(record, "property_details").get("address") if isinstance(record, dict) else None
            if not isinstance(address, str) or not (key := normalize_address(address)):
                raise ValueError("record has no usable address")
            if len(address.strip()) > 300:
                raise ValueError("address is too long")
            if key in existing:
                result["skipped"].append({"index": index, "reason": "duplicate of existing evaluation", "existing_id": existing[key]})
                continue
            if key in seen:
                result["skipped"].append({"index": index, "reason": f"duplicate of record {seen[key]} in this file"})
                continue
            inputs = _inputs(record)
            name = address.strip()
            profile = svc.apply_inputs(svc.build_new_profile(name, name), inputs)
            deal = create(profile)
        except ValidationError as exc:  # report field paths only, never values
            paths = sorted({".".join(str(p) for p in err["loc"]) for err in exc.errors()})
            result["failed"].append({"index": index, "error": "invalid fields: " + ", ".join(paths)})
        except Exception as exc:  # noqa: BLE001 - one bad record must not abort the rest
            msg = str(exc) if isinstance(exc, ValueError) else "record could not be imported"
            result["failed"].append({"index": index, "error": msg})
        else:
            seen[key] = index
            result["imported"].append({"index": index, "id": deal.id, "name": name})
    return result
