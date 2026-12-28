"""Property CSV import (Phase 5c, REQ-501 to REQ-507): facts and operating figures only.

Blank cell = unknown, never 0. Reports carry row numbers and field names, never cell values.
"""
import csv
import io
import math
import re
from dataclasses import dataclass, field
from typing import Callable

from pydantic import ValidationError

from app.models.schemas.evaluations import EvaluationInputs
from app.services import evaluation_service as svc
from app.services.crm_import_service import normalize_address
from app.constants import ASSET_TYPE_OPTIONS, US_STATES

MAX_ROWS = 2000

_ALIASES = {
    "address": ("address", "property address", "street address"),
    "state": ("state",),
    "asset_type": ("asset_type", "property type", "type"),
    "sq_ft": ("sq_ft", "sqft", "square feet", "living area"),
    "year_built": ("year_built", "year"),
    "purchase_price": ("purchase_price", "price", "asking price", "list price"),
    "monthly_rent": ("monthly_rent", "rent", "estimated rent"),
    "annual_property_taxes": ("annual_property_taxes", "taxes", "property taxes"),
    "annual_insurance": ("annual_insurance", "insurance"),
    "monthly_hoa": ("monthly_hoa", "hoa"),
}
_INT_FIELDS = {"sq_ft", "year_built"}
_MONEY_FIELDS = {"purchase_price", "monthly_rent", "annual_property_taxes", "annual_insurance", "monthly_hoa"}


def _norm(header: str) -> str:
    return re.sub(r"[^a-z0-9]", "", header.lower())


_LOOKUP = {_norm(a): canon for canon, names in _ALIASES.items() for a in names}
_STATE_CODES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
_STATES = {s.lower(): s for s in US_STATES if s}
_ASSETS = {a.lower(): a for a in ASSET_TYPE_OPTIONS}


class RowError(ValueError):
    """Row message we wrote ourselves; safe to report. Any other exception gets a generic message."""


class CsvFileError(ValueError):
    """Whole-file rejection (422). Messages never contain file content."""


@dataclass
class ParsedCsv:
    columns: dict[int, str]  # column position -> canonical field
    ignored: list[str]
    rows: list[tuple[int, list[str]]] = field(default_factory=list)  # (file data row number, cells); blank lines omitted


def parse_property_csv(raw: bytes) -> ParsedCsv:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CsvFileError("File is not valid UTF-8")
    try:
        reader = csv.reader(io.StringIO(text, newline=""))
        header = next(reader, None)
        if not header:
            raise CsvFileError("File has no header row")
        columns: dict[int, str] = {}
        ignored: list[str] = []
        for pos, name in enumerate(header):
            canon = _LOOKUP.get(_norm(name))
            if canon is None:
                if name.strip():
                    ignored.append(name.strip())
            elif canon in columns.values():
                raise CsvFileError(f"Two columns map to the same field: {canon}")
            else:
                columns[pos] = canon
        if "address" not in columns.values():
            found = ", ".join(n.strip() for n in header if n.strip()) or "none"
            raise CsvFileError(f"No address column found. Headers found: {found}")
        rows: list[tuple[int, list[str]]] = []
        for number, row in enumerate(reader, start=1):
            if not any(c.strip() for c in row):
                continue  # blank line: skipped, numbering still follows the file
            rows.append((number, row))
            if len(rows) > MAX_ROWS:
                raise CsvFileError(f"File has more than {MAX_ROWS} data rows")
    except csv.Error:
        raise CsvFileError("File is not valid CSV (a cell may be too large)")
    return ParsedCsv(columns, ignored, rows)


def _number(cell: str) -> float:
    s = re.sub(r"[$\s]", "", cell)
    if not re.fullmatch(r"\d{1,3}(,\d{3})*(\.\d+)?|\d+(\.\d+)?", s):  # no locale guessing
        raise ValueError
    s = s.replace(",", "")
    value = float(s)
    if not math.isfinite(value):
        raise ValueError
    return value


def _row_inputs(values: dict[str, str]) -> tuple[EvaluationInputs | None, list[str]]:
    """Return inputs and the names of fields whose cells could not be read."""
    bad: list[str] = []
    prop: dict = {}
    top: dict = {}
    income: dict = {}
    expenses: dict = {}
    for name, cell in values.items():
        cell = cell.strip()
        if name == "address" or not cell:
            continue
        try:
            if name == "state":
                full = _STATE_CODES.get(cell.upper()) or _STATES.get(cell.lower())
                if not full:
                    raise ValueError
                prop[name] = full
            elif name == "asset_type":
                if cell.lower() not in _ASSETS:
                    raise ValueError
                prop[name] = _ASSETS[cell.lower()]
            elif name in _INT_FIELDS:
                n = _number(cell)
                if n != int(n):
                    raise ValueError
                prop[name] = int(n)
            elif name == "purchase_price":
                top[name] = _number(cell)
            elif name == "monthly_rent":
                income[name] = _number(cell)
            else:
                expenses[name] = _number(cell)
        except ValueError:
            bad.append(name)
    if bad:
        return None, bad
    data = {**top}
    for key, group in (("property", prop), ("income", income), ("expenses", expenses)):
        if group:
            data[key] = group
    return EvaluationInputs.model_validate(data), []


def import_csv_rows(parsed: ParsedCsv, existing: dict[str, str], create: Callable) -> dict:
    """existing maps normalized address -> evaluation id (archived included). Row index starts at 1."""
    result: dict = {"imported": [], "skipped": [], "failed": [], "ignored_columns": parsed.ignored}
    seen: dict[str, int] = {}
    for index, row in parsed.rows:
        try:
            values = {name: (row[pos] if pos < len(row) else "") for pos, name in parsed.columns.items()}
            address = values["address"].strip()
            if not (key := normalize_address(address)):
                raise RowError("address is required")
            if len(address) > 300:
                raise RowError("address is too long")
            if key in existing:
                result["skipped"].append({"index": index, "reason": "duplicate of existing evaluation", "existing_id": existing[key]})
                continue
            if key in seen:
                result["skipped"].append({"index": index, "reason": f"duplicate of row {seen[key]} in this file"})
                continue
            inputs, bad = _row_inputs(values)
            if bad:
                raise RowError("invalid fields: " + ", ".join(sorted(bad)))
            profile = svc.build_new_profile(address, address)
            if inputs is not None:
                profile = svc.apply_inputs(profile, inputs, scoped_zero=False)
            deal = create(profile)
        except ValidationError as exc:  # field paths only, never values
            paths = sorted({".".join(str(p) for p in err["loc"]) for err in exc.errors()})
            result["failed"].append({"index": index, "error": "invalid fields: " + ", ".join(paths)})
        except Exception as exc:  # noqa: BLE001 - one bad row must not abort the rest
            msg = str(exc) if isinstance(exc, RowError) else "row could not be imported"
            result["failed"].append({"index": index, "error": msg})
        else:
            seen[key] = index
            entry = {"index": index, "name": address}
            if deal is not None:  # dry run: create is a no-op returning None, so no id
                entry["id"] = deal.id
            result["imported"].append(entry)
    return result
