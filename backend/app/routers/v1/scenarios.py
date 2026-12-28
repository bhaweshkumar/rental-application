"""Scenario routes (Phase 28): named input overrides per LTR deal, compared with the base case. Read-only compare."""
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.deal import Deal
from app.models.db.deal_scenario import DealScenario
from app.models.db.user import User
from app.models.domain.serialization import deal_from_record
from app.repositories.scenario_repo import ScenarioNameTaken, scenario_repo
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.routers.v1.evaluations import _load
from app.services import evaluation_service as svc
from app.services.calc import scenario_service as sc
from app.services.calc.extras_service import CombinedLtvError, check_combined_ltv
from app.services.calc.verdict_service import refresh_deal_calculations
from app.services.calc.sensitivity_service import IncompleteBase, NotSupported

router = APIRouter(prefix="/evaluations", tags=["scenarios"])


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ScenarioCreate(_Body):
    name: str = Field(min_length=1, max_length=sc.NAME_MAX)
    overrides: dict[str, Any] = Field(default_factory=dict)


class ScenarioPatch(_Body):
    name: Optional[str] = Field(default=None, min_length=1, max_length=sc.NAME_MAX)
    overrides: Optional[dict[str, Any]] = None


class CompareBody(_Body):
    scenario_ids: Optional[list[str]] = None


def _err(code: int, name: str, **extra) -> HTTPException:
    return HTTPException(status_code=code, detail={"code": name, **extra})


def _parse(model, body):
    try:
        return model.model_validate(body)
    except ValidationError:
        raise _err(422, "invalid_request")


def _check_overrides(profile, overrides: dict) -> None:
    if len(overrides) > sc.MAX_OVERRIDES:
        raise _err(422, "override_limit_reached")
    try:
        sc.validate_overrides(overrides)
    except sc.UnknownOverride as exc:
        raise _err(422, "unknown_override", field=str(exc.args[0]))
    except sc.InvalidOverride as exc:
        raise _err(422, "invalid_override", field=str(exc.args[0]))
    if "heloc_amount" in overrides:  # combined LTV is checked against the current base
        p, _ = sc.apply_overrides(profile, overrides, True)
        if p is not None and (p.acquisition_details.purchase_price or 0) > 0:
            refresh_deal_calculations(p)
            try:
                check_combined_ltv(svc._extras_for(p))
            except CombinedLtvError as exc:
                raise _err(422, "invalid_override", field=str(exc.args[0]))


def _ltr_deal(db: Session, current_user, evaluation_id: str) -> tuple[Deal, str]:
    owner_id = _deal_owner_id(db, current_user, create=False)
    deal, _ = _load(db, evaluation_id, owner_id)
    if deal.strategy != "ltr":
        raise _err(409, "scenarios_not_supported", message="Scenarios are available for long-term rental evaluations only.")
    return deal, owner_id


def _row(r: DealScenario) -> dict:
    return {"id": r.id, "name": r.name, "overrides": r.overrides,
            "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat()}


def _get(db, deal, owner_id, scenario_id) -> DealScenario:
    row = scenario_repo.get(db, deal_id=deal.id, user_id=owner_id, scenario_id=scenario_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation not found")
    return row


@router.get("/{evaluation_id}/scenarios")
def list_scenarios(evaluation_id: str, db: Session = Depends(get_db),
                   current_user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    deal, owner_id = _ltr_deal(db, current_user, evaluation_id)
    return _envelope({"items": [_row(r) for r in scenario_repo.list_for_deal(db, deal_id=deal.id, user_id=owner_id)]})


@router.post("/{evaluation_id}/scenarios", status_code=201)
def create_scenario(evaluation_id: str, body: Any = Body(...), db: Session = Depends(get_db),
                    current_user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    deal, owner_id = _ltr_deal(db, current_user, evaluation_id)
    data = _parse(ScenarioCreate, body)
    if not data.name.strip():
        raise _err(422, "invalid_request")
    _check_overrides(deal_from_record(deal.deal_data), data.overrides)
    if len(scenario_repo.list_for_deal(db, deal_id=deal.id, user_id=owner_id)) >= sc.MAX_SCENARIOS:
        raise _err(422, "scenario_limit_reached")
    try:
        row = scenario_repo.create(db, deal_id=deal.id, user_id=owner_id, name=data.name.strip(),
                                   overrides=data.overrides)
    except ScenarioNameTaken:
        raise _err(409, "scenario_name_taken")
    return _envelope(_row(row))


@router.patch("/{evaluation_id}/scenarios/{scenario_id}")
def patch_scenario(evaluation_id: str, scenario_id: str, body: Any = Body(...), db: Session = Depends(get_db),
                   current_user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    deal, owner_id = _ltr_deal(db, current_user, evaluation_id)
    row = _get(db, deal, owner_id, scenario_id)
    data = _parse(ScenarioPatch, body)
    if data.name is not None and not data.name.strip():
        raise _err(422, "invalid_request")
    if data.overrides is not None:
        _check_overrides(deal_from_record(deal.deal_data), data.overrides)
    try:
        row = scenario_repo.update(db, row=row, name=data.name and data.name.strip(), overrides=data.overrides)
    except ScenarioNameTaken:
        raise _err(409, "scenario_name_taken")
    return _envelope(_row(row))


@router.delete("/{evaluation_id}/scenarios/{scenario_id}")
def delete_scenario(evaluation_id: str, scenario_id: str, db: Session = Depends(get_db),
                    current_user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    deal, owner_id = _ltr_deal(db, current_user, evaluation_id)
    scenario_repo.delete(db, row=_get(db, deal, owner_id, scenario_id))
    return _envelope({"deleted": True})


@router.post("/{evaluation_id}/scenarios/compare")
def compare_scenarios(evaluation_id: str, body: Any = Body(default=None), db: Session = Depends(get_db),
                      current_user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    """Read-only: writes nothing to the evaluation, snapshots, decisions or activity feed."""
    deal, owner_id = _ltr_deal(db, current_user, evaluation_id)
    data = _parse(CompareBody, body or {})
    rows = list(scenario_repo.list_for_deal(db, deal_id=deal.id, user_id=owner_id))
    ids = data.scenario_ids
    truncated = False
    if ids:
        if len(ids) > sc.MAX_COMPARE:
            raise _err(422, "compare_limit_exceeded")
        by_id = {r.id: r for r in rows}
        if any(i not in by_id for i in ids):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation not found")
        chosen = [by_id[i] for i in ids]
    else:
        chosen = rows[:sc.MAX_COMPARE]
        truncated = len(rows) > sc.MAX_COMPARE
    try:
        out = sc.compare(
            deal_from_record(deal.deal_data), deal.strategy,
            [{"id": r.id, "name": r.name, "overrides": r.overrides} for r in chosen],
            lambda p: svc.compute_ltr_results(p, always_extras=True),
        )
    except NotSupported:
        raise _err(409, "scenarios_not_supported")
    except IncompleteBase as exc:
        raise _err(409, "evaluation_incomplete", message="Complete the evaluation inputs before comparing scenarios.",
                   missing_fields=exc.missing_fields)
    return _envelope(out | {"truncated": truncated, "total_scenarios": len(rows)})
