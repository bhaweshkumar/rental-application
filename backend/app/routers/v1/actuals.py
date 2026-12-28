"""Estimated vs actual: monthly actuals under an evaluation (Phase 24, REQ-2501 to REQ-2505)."""
import json
import re
from datetime import datetime, timezone
from decimal import Decimal
from itertools import groupby

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.deal_actuals import LINE_COLUMNS
from app.models.db.user import User
from app.repositories.actuals_repo import actuals_repo
from app.repositories.deal_repo import RevisionConflictError
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.routers.v1.evaluations import _archived_error, _load, _revision_error, _utc_z
from app.services.calc import actuals_service as calc

router = APIRouter(prefix="/evaluations/{evaluation_id}/actuals", tags=["actuals"])

_PERIOD = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_NUMERIC = re.compile(r"^\d+(\.\d+)?$")
_MAX_DOLLARS = Decimal("99999999.99")
_FIELDS = dict(zip(calc.LINES, LINE_COLUMNS))  # line name -> cents column


def _error(code: int, name: str, **extra) -> HTTPException:
    return HTTPException(status_code=code, detail={"code": name, **extra})


def _no_constant(name: str):
    raise ValueError(name)


async def _body(request: Request) -> dict:
    """Raw JSON with floats kept as exact Decimal text, never binary floats (REQ-2501)."""
    try:
        data = json.loads(await request.body() or b"{}", parse_float=Decimal, parse_constant=_no_constant)
    except ValueError:
        raise _error(422, "INVALID_BODY", message="The request body is not valid JSON.")
    if not isinstance(data, dict):
        raise _error(422, "INVALID_BODY", message="The request body must be an object.")
    return data


def _expected(data: dict) -> int:
    value = data.get("expected_revision")
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _error(422, "INVALID_REVISION", field="expected_revision", message="expected_revision must be an integer, 0 or more.")
    return value


def _amount(value) -> int | None:
    """Dollars to exact cents. Raises ValueError with a plain message for anything not allowed."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("Enter a number.")
    if isinstance(value, str):
        text = value.strip()
        if not _NUMERIC.match(text):
            raise ValueError("Enter a non-negative amount with at most two decimals.")
        value = Decimal(text)
    elif not isinstance(value, (int, Decimal)):
        raise ValueError("Enter a number.")
    d = Decimal(value)
    if not d.is_finite() or d < 0:
        raise ValueError("Enter a non-negative amount.")
    if d.normalize().as_tuple().exponent < -2:
        raise ValueError("Use at most two decimal places.")
    if d > _MAX_DOLLARS:
        raise ValueError("The amount is too large (maximum 99,999,999.99).")
    return int(d * 100)


def _validate_month(period: str, data: dict) -> dict:
    """Period then fields; returns line name -> cents or None. 422 lists every bad field."""
    if not _PERIOD.match(period):
        raise _error(422, "INVALID_PERIOD", field="period", message="Use a month as YYYY-MM.")
    if period > datetime.now(timezone.utc).strftime("%Y-%m"):
        raise _error(422, "PERIOD_IN_FUTURE", field="period", message="Future months cannot be recorded.")
    errors, cents = [], {}
    for key in data:
        if key != "expected_revision" and key not in calc.LINES:
            errors.append({"field": key, "message": "Unknown field."})
    for line in calc.LINES:
        try:
            cents[line] = _amount(data.get(line))
        except ValueError as exc:
            errors.append({"field": line, "message": str(exc)})
    if errors:
        raise _error(422, "INVALID_AMOUNT", field=errors[0]["field"], message=errors[0]["message"], errors=errors)
    return cents


def _row_cents(row) -> dict:
    return {line: getattr(row, col) for line, col in _FIELDS.items()}


def _month(row, base: calc.Baseline) -> dict:
    cents = _row_cents(row)
    return {
        "period": row.period,
        "lines": {line: calc.to_dollars(v) for line, v in cents.items()},
        "comparison": calc.compare_month(cents, base),
        "updated_at": _utc_z(row.updated_at),
    }


def _payload(db: Session, deal) -> dict:
    header = actuals_repo.get_header(db, deal.id)
    latest = actuals_repo.latest_snapshot(db, deal.id)
    out = {"revision": 0, "baseline": None, "months": [], "ytd": []} | {
        "can_record": latest is not None, "strategy_supported": deal.strategy == "ltr", "archived": bool(deal.archived),
    }
    if header is None:
        return out
    pinned = actuals_repo.get_snapshot(db, deal.id, header.baseline_snapshot_id)
    base = calc.baseline_from_payload(pinned.payload)
    rows = actuals_repo.list_months(db, deal.id)
    ytd = [
        {"year": int(year), **calc.compare_ytd([_row_cents(r) for r in group], base)}
        for year, group in ((y, list(g)) for y, g in groupby(rows, key=lambda r: r.period[:4]))
    ]
    return out | {
        "revision": header.revision,
        "baseline": {
            "snapshot_id": pinned.id, "assessment_revision": pinned.assessment_revision,
            "created_at": _utc_z(pinned.created_at), "newer_available": latest.id != pinned.id,
        },
        "months": [_month(r, base) for r in rows],
        "ytd": ytd,
    }


def _writable(db: Session, evaluation_id: str, current_user):
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user, create=False))
    if deal.archived:
        raise _archived_error()
    if deal.strategy != "ltr":
        raise _error(422, "ACTUALS_UNSUPPORTED_STRATEGY", message="Actuals are available for long-term rental deals only.")
    return deal


def _check_revision(deal_id: str, header, expected: int) -> None:
    current = header.revision if header else 0
    if expected != current:
        raise _revision_error(RevisionConflictError(deal_id, expected, current))


@router.get("")
def list_actuals(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user, create=False))
    return _envelope(_payload(db, deal))


@router.put("/{period}")
async def put_month(
    evaluation_id: str,
    period: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal = _writable(db, evaluation_id, current_user)
    header = actuals_repo.get_header(db, deal.id)
    latest = actuals_repo.latest_snapshot(db, deal.id)
    if header is None and latest is None:
        raise _error(409, "NO_BASELINE", message="Save an analysis first.")
    data = await _body(request)
    expected = _expected(data)
    _check_revision(deal.id, header, expected)
    cents = _validate_month(period, data)
    try:
        actuals_repo.upsert_month(
            db, deal_id=deal.id, period=period, expected=expected,
            cents={_FIELDS[line]: v for line, v in cents.items()}, baseline_snapshot_id=latest.id if latest else "",
        )
    except RevisionConflictError as exc:
        raise _revision_error(exc)
    payload = _payload(db, deal)
    return _envelope({"revision": payload["revision"], "month": next(m for m in payload["months"] if m["period"] == period)})


@router.delete("/{period}")
def delete_month(
    evaluation_id: str,
    period: str,
    expected_revision: int = Query(..., ge=0),
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal = _writable(db, evaluation_id, current_user)
    header = actuals_repo.get_header(db, deal.id)
    _check_revision(deal.id, header, expected_revision)
    row = actuals_repo.get_month(db, deal.id, period) if _PERIOD.match(period) else None
    if row is None:
        raise _error(404, "ACTUALS_MONTH_NOT_FOUND", message="No actuals recorded for that month.")
    try:
        actuals_repo.delete_month(db, deal_id=deal.id, row=row, expected=expected_revision)
    except RevisionConflictError as exc:
        raise _revision_error(exc)
    return _envelope(_payload(db, deal))


@router.post("/rebaseline")
async def rebaseline(
    evaluation_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal = _writable(db, evaluation_id, current_user)
    header = actuals_repo.get_header(db, deal.id)
    if header is None:
        raise _error(409, "NO_BASELINE", message="Record a month first.")
    expected = _expected(await _body(request))
    _check_revision(deal.id, header, expected)
    latest = actuals_repo.latest_snapshot(db, deal.id)
    if latest.id != header.baseline_snapshot_id:
        try:
            actuals_repo.rebaseline(db, deal_id=deal.id, snapshot_id=latest.id, expected=expected)
        except RevisionConflictError as exc:
            raise _revision_error(exc)
    return _envelope(_payload(db, deal))
