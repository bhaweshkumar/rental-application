"""Evaluation endpoints: guided rental evaluations stored as deals."""
import copy
import uuid
from dataclasses import asdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, select

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.deal import Deal, DealStatus
from app.models.db.user import User
from app.models.db.deal_verdict import DealVerdict
from app.models.db.analysis_snapshot import AnalysisSnapshot
from app.models.schemas.decisions import DecisionRequest, SaveAnalysisRequest
from app.models.schemas.evaluations import (
    CompareResponse,
    CompsAcceptRequest,
    CompsPut,
    CompsResponse,
    EvaluationCreate,
    EvaluationDetail,
    EvaluationInputs,
    EvaluationStatusUpdate,
    EvaluationUpdate,
    ValueAddInputs,
)
from app.models.schemas.envelope import ResponseEnvelope
from app.models.schemas.quick import QuickRequest
from app.services.quick_service import compute_quick_results
from app.models.schemas.sensitivity import SensitivityRequest
from app.repositories.deal_repo import (
    LeadArchivedError,
    IdempotencyConflictError,
    RevisionConflictError,
    SnapshotLimitError,
    deal_repo,
)
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.services import evaluation_service as svc
from app.services import strategies
from app.services.decision_service import (
    IncompleteDecisionError,
    WarningsNotAcknowledgedError,
    enforce_decision_rules,
)
from app.models.domain.serialization import deal_from_record
from app.services.calc.comparison_service import (
    METRIC_LABELS,
    METRIC_DIRECTIONS,
    rank_metric_values,
)
from app.services.calc import sensitivity_service
from app.services.calc.extras_service import CombinedLtvError
from app.services.calc.analysis_history import build_snapshot_payload
from app.services.calc import comps_service
from app.services.criteria_defaults_service import default_sources, resolve_criteria_defaults
from app.services.calc.verdict_service import get_warnings

router = APIRouter(prefix="/evaluations", tags=["evaluations"])


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation not found")


def _meta(deal: Deal) -> dict | None:
    return ((deal.deal_data or {}).get("other_details") or {}).get("evaluation")


def _load(db: Session, deal_id: str, owner_id: str) -> tuple[Deal, dict]:
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner_id)
    meta = _meta(deal) if deal is not None else None
    if meta is None:
        raise _not_found()
    return deal, meta


PIPELINE_STATUSES = ("analysis", "under_contract", "closed", "rejected")


def _lead(deal: Deal) -> dict:
    return ((deal.deal_data or {}).get("other_details") or {}).get("lead") or {}


def _lead_unread(deal: Deal) -> bool:
    lead = _lead(deal)
    return bool(lead) and not lead.get("seen_at")


def _pipeline_status(deal: Deal) -> str:
    """Status value for the pipeline; anything outside the four (legacy, deleted) reads as analysis."""
    value = getattr(deal.status, "value", deal.status)
    return value if value in PIPELINE_STATUSES else "analysis"


def _defaults(db: Session, current_user) -> dict:
    """Owner default targets for one request (REQ-2601). A lookup failure raises; it never falls back to built-ins."""
    owner_id = _deal_owner_id(db, current_user, create=False)
    cf, dscr = resolve_criteria_defaults(db, owner_id)
    return {"default_monthly_cash_flow_target": cf, "default_dscr_target": dscr}


def _sources(db: Session, current_user) -> tuple[str, str]:
    return default_sources(db, _deal_owner_id(db, current_user, create=False))


def _detail(deal: Deal, db: Session, current_user) -> dict:
    profile = deal_from_record(deal.deal_data)
    meta = _meta(deal)
    return {
        "id": deal.id,
        "name": meta["name"],
        "current_step": meta["current_step"],
        "revision": deal.revision,
        "strategy": deal.strategy,
        "archived": bool(deal.archived),
        "status": _pipeline_status(deal),
        "inputs": svc.detail_inputs_view(profile) | ({"lead": lead} if (lead := profile.other_details.get("lead")) else {}),
        "results": svc.compute_results(
            profile, deal.strategy, **_defaults(db, current_user), default_sources=_sources(db, current_user),
        ),
    }


def _store(profile) -> dict:
    return asdict(profile)


def _require_enabled(strategy: str) -> None:
    """Known but not enabled strategies are 422 `strategy_not_available` (REQ-702)."""
    if not strategies.STRATEGIES[strategy].enabled:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "strategy_not_available", "strategy": strategy},
        )


def _is_complete(deal: Deal) -> bool:
    try:
        return svc.is_complete(deal_from_record(deal.deal_data), deal.strategy)
    except strategies.StrategyNotAvailable:
        return False  # a stored strategy that is not enabled is never complete


def _with_strategy(payload: dict) -> dict:
    """Snapshots written before the strategy key existed read as ltr (REQ-704); the stored row is untouched."""
    return {**payload, "strategy": payload.get("strategy", "ltr")}


def _create_deal(db: Session, owner_id: str, profile, strategy: str = "ltr") -> Deal:
    deal_id = str(uuid.uuid4())
    profile.id = deal_id
    return deal_repo.create(
        db,
        obj=Deal(
            id=deal_id,
            user_id=owner_id,
            address=profile.property_details.address,
            asset_type=profile.property_details.asset_type,
            strategy=strategy,
            deal_data=_store(profile),
        ),
    )


@router.post("")
def create_evaluation(
    request: EvaluationCreate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    strategy = request.strategy or "ltr"
    _require_enabled(strategy)
    owner_id = _deal_owner_id(db, current_user)
    name, address = request.name.strip(), request.address.strip()
    if not name or not address:  # min_length passes whitespace-only text
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "name and address must not be blank")
    profile = svc.build_new_profile(name, address)
    return _envelope(_detail(_create_deal(db, owner_id, profile, strategy), db, current_user))


@router.post("/quick-analyze")
def quick_analyze(
    request: QuickRequest,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Stateless Quick verdict (REQ-1603): reads nothing, stores nothing, writes no activity."""
    if request.mode != "QUICK":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"code": "mode_not_supported", "mode": request.mode})
    if request.strategy != "ltr":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "strategy_not_available", "strategy": request.strategy},
        )
    return _envelope(compute_quick_results(request, **_defaults(db, current_user), default_sources=_sources(db, current_user)))


@router.get("")
def list_evaluations(
    archived: bool = False,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """List evaluations; `archived` selects the archived (true) or active (false, default) set.

    `counts` always describes the returned set: total items and how many are incomplete.
    """
    owner_id = _deal_owner_id(db, current_user, create=False)
    # shortcut: loads up to 10000 rows and sorts in Python; paginate when lists grow.
    deals = [
        d for d in deal_repo.list_by_user_id(db, user_id=owner_id, limit=10000)
        if bool(d.archived) == archived and _meta(d) is not None
    ]
    deals.sort(key=lambda d: d.updated_at or d.created_at, reverse=True)
    # Phase 14 D5: one query for every listed deal; only origin "save" counts as an analysis.
    latest: dict[str, object] = {}
    if deals:
        for s in db.exec(select(AnalysisSnapshot).where(AnalysisSnapshot.deal_id.in_([d.id for d in deals]))).all():
            if s.payload.get("origin") == "save" and (s.deal_id not in latest or _naive(s.created_at) > _naive(latest[s.deal_id])):
                latest[s.deal_id] = s.created_at
    items = []
    for d in deals:
        meta = _meta(d)
        items.append({
            "id": d.id,
            "name": meta["name"],
            "address": d.address,
            "current_step": meta["current_step"],
            "complete": _is_complete(d),
            "strategy": d.strategy,
            "updated_at": d.updated_at or d.created_at,
            "revision": d.revision,
            "archived": bool(d.archived),
            "status": _pipeline_status(d),
            "lead_received_at": _lead(d).get("received_at"),
            "lead_unread": not d.archived and _lead_unread(d),
            "latest_analysis_at": _utc_z(latest.get(d.id)),
        })
    incomplete = sum(1 for i in items if not i["complete"])
    by_status = {s: sum(1 for i in items if i["status"] == s) for s in PIPELINE_STATUSES}
    return _envelope({
        "items": items,
        "counts": {
            "total": len(items), "incomplete": incomplete, "by_status": by_status,
            "unread_leads": sum(1 for i in items if i["lead_unread"]),
        },
    })


def _compare_metrics(results: dict) -> dict:
    out, va = results["outputs"], results["value_add"]
    return {
        "all_in_cost": va.get("all_in_cost"),
        "equity_capture": va.get("equity_capture"),
        "monthly_cash_flow": out.get("monthly_cash_flow"),
        "cap_rate": out.get("cap_rate"),
        "dscr": out.get("dscr"),
    }


@router.get("/compare", response_model=ResponseEnvelope[CompareResponse])
def compare_evaluations(
    ids: list[str] = Query(default=[]),
    metric: str = "",
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Read-only ranking of saved evaluations (incl. archived) by one metric (REQ-005, REQ-010)."""
    if metric not in METRIC_LABELS:
        raise HTTPException(status_code=422, detail=f"metric must be one of {sorted(METRIC_LABELS)}")
    unique = list(dict.fromkeys(ids))
    if not 2 <= len(unique) <= 6:
        raise HTTPException(status_code=422, detail="Select 2 to 6 distinct evaluations")
    owner_id = _deal_owner_id(db, current_user, create=False)
    defaults = _defaults(db, current_user)
    loaded, excluded = [], []
    for eid in unique:
        try:
            loaded.append(_load(db, eid, owner_id))
        except HTTPException:
            excluded.append({"id": eid, "reason": "not_found"})
    rows = []
    for deal, meta in loaded:
        if deal.strategy != "ltr":  # Compare ranks LTR metrics only (REQ-912); never a server error
            excluded.append({"id": deal.id, "reason": "unsupported_strategy"})
            continue
        try:
            results = svc.compute_results(deal_from_record(deal.deal_data), deal.strategy, **defaults)
            complete, metrics = results["complete"], _compare_metrics(results)
        except Exception:  # REQ-013: unreadable saved data is an Unknown row, never a 500
            complete, metrics = False, dict.fromkeys(METRIC_LABELS)
        rows.append({
            "id": deal.id, "name": meta["name"], "address": deal.address,
            "archived": bool(deal.archived), "complete": complete, "metrics": metrics,
        })
    order = rank_metric_values([r["metrics"][metric] for r in rows], metric)
    ranked = [
        {**rows[i], "rank": rank, "status": "ranked" if rank is not None else "unknown"}
        for i, rank in order
    ]
    return _envelope(CompareResponse(
        metric=metric, direction=METRIC_DIRECTIONS[metric], rows=ranked, excluded=excluded,
    ).model_dump())


def _unread_leads(db: Session, owner_id: str) -> list[Deal]:
    # shortcut: scans up to 10000 rows per call (same cap as the list); add a counter if lists grow.
    return [
        d for d in deal_repo.list_by_user_id(db, user_id=owner_id, limit=10000)
        if not d.archived and _meta(d) is not None and _lead_unread(d)
    ]


@router.get("/lead-notifications")
def lead_notifications(
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Unread active lead count (REQ-541); never returns contact data."""
    owner_id = _deal_owner_id(db, current_user, create=False)
    return _envelope({"unread": len(_unread_leads(db, owner_id)) if owner_id else 0})


@router.post("/lead-notifications/seen-all")
def lead_notifications_seen_all(
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Mark every unread active lead seen (REQ-543); one failure does not stop the rest."""
    owner_id = _deal_owner_id(db, current_user, create=False)
    marked = failed = 0
    for deal in _unread_leads(db, owner_id) if owner_id else []:
        try:
            deal_repo.set_lead_seen(db, deal_id=deal.id, user_id=owner_id)
            marked += 1
        except Exception:  # noqa: BLE001 - per-item isolation; no contact data is logged
            db.rollback()
            failed += 1
    return _envelope({"marked": marked, "failed": failed})


@router.get("/strategies")
def list_strategies(current_user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    """Declared before `/{evaluation_id}` so it is not shadowed. `enabled` drives the picker."""
    return _envelope([
        {"name": s.name, "label": s.label, "enabled": s.enabled} for s in strategies.STRATEGIES.values()
    ])


@router.get("/{evaluation_id}")
def get_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user, create=False))
    return _envelope(_detail(deal, db, current_user))


def _set_archived(db: Session, evaluation_id: str, current_user, value: bool) -> dict:
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user, create=False))
    # Idempotent; archiving never touches revision, snapshots, or decisions.
    if bool(deal.archived) != value:
        deal = deal_repo.update(db, db_obj=deal, updates={"archived": value})
    return _envelope(_detail(deal, db, current_user))


@router.post("/{evaluation_id}/archive")
def archive_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    return _set_archived(db, evaluation_id, current_user, True)


@router.post("/{evaluation_id}/unarchive")
def unarchive_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    return _set_archived(db, evaluation_id, current_user, False)


@router.patch("/{evaluation_id}/status")
def set_evaluation_status(
    evaluation_id: str,
    request: EvaluationStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Pipeline status change (A1). Never bumps revision; one status_changed event per real change."""
    owner_id = _deal_owner_id(db, current_user)
    deal, _ = _load(db, evaluation_id, owner_id)
    if deal.archived:
        raise _archived_error()
    try:
        updated = deal_repo.set_status_with_activity(
            db, deal_id=evaluation_id, user_id=owner_id,
            new_status=DealStatus(request.status), operation_id=request.operation_id,
        )
        db.commit()
    except IdempotencyConflictError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "IDEMPOTENCY_CONFLICT"})
    except ValueError:
        db.rollback()
        raise _not_found()
    return _envelope(_detail(updated, db, current_user))


@router.post("/{evaluation_id}/lead/seen")
def mark_lead_seen(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Stamp lead.seen_at once (REQ-542). No revision, status, snapshot or activity change."""
    owner_id = _deal_owner_id(db, current_user, create=False)
    _load(db, evaluation_id, owner_id)
    try:
        seen_at = deal_repo.set_lead_seen(db, deal_id=evaluation_id, user_id=owner_id)
    except LeadArchivedError:
        raise _archived_error()
    except RuntimeError:  # lost 3 races in a row; the lead stays unread
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "SEEN_CONFLICT"})
    except ValueError as exc:
        db.rollback()
        if str(exc) == "Not a lead":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"code": "NOT_A_LEAD"})
        raise _not_found()
    return _envelope({"seen_at": seen_at})


def _archived_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"code": "EVALUATION_ARCHIVED"},
    )


def _revision_error(exc: RevisionConflictError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "REVISION_CONFLICT",
            "deal_id": exc.deal_id,
            "expected_revision": exc.expected_revision,
            "current_revision": exc.current_revision,
        },
    )


def _check_flip_loan(profile, request, strategy: str) -> None:
    """D2: the hard-money loan covers the purchase price only. Checked whenever the result is a Flip with a
    loan amount and a known price, so a price saved later is checked too."""
    flip = profile.other_details.get("flip") or {}
    price = profile.acquisition_details.purchase_price
    touched = bool({"flip", "purchase_price"} & request.inputs.model_fields_set) or request.strategy is not None
    if strategy == "flip" and touched and flip.get("loan_mode") == "Loan amount $" and price and (flip.get("loan_amount") or 0) > price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "LOAN_EXCEEDS_PURCHASE_PRICE", "field": "loan_amount", "message": "The loan amount cannot exceed the purchase price."},
        )


@router.put("/{evaluation_id}")
def update_evaluation(
    evaluation_id: str,
    request: EvaluationUpdate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal, _ = _load(db, evaluation_id, owner_id)
    if deal.archived:
        raise _archived_error()
    new_strategy = request.strategy if request.strategy not in (None, deal.strategy) else None
    if new_strategy is not None:
        _require_enabled(new_strategy)
    before = svc.editable_view(deal_from_record(deal.deal_data))
    try:
        profile = svc.apply_inputs(deal_from_record(deal.deal_data), request.inputs)
    except CombinedLtvError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"code": "invalid_request", "field": str(exc), "message": "First-lien loan plus HELOC cannot exceed the purchase price."})
    except svc.ProviderSourceMismatch as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"code": "PROVIDER_SOURCE_MISMATCH", "field": str(exc), "message": "The applied provider value no longer matches the field."})
    _check_flip_loan(profile, request, new_strategy or deal.strategy)
    if request.current_step is not None:
        profile.other_details["evaluation"]["current_step"] = request.current_step
    # ADR-3: only a change to a user-editable input bumps revision; step-only and no-op PUTs do not.
    bump = svc.editable_view(profile) != before or new_strategy is not None
    try:
        updated = deal_repo.update_assessment_with_revision(
            db,
            deal_id=evaluation_id,
            user_id=owner_id,
            expected_revision=request.expected_revision,
            bump_revision=bump,
            updates={
                "address": profile.property_details.address,
                "asset_type": profile.property_details.asset_type,
                "deal_data": _store(profile),
                **({"strategy": new_strategy} if new_strategy is not None else {}),
            },
        )
    except RevisionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "REVISION_CONFLICT",
                "deal_id": exc.deal_id,
                "expected_revision": exc.expected_revision,
                "current_revision": exc.current_revision,
            },
        )
    except ValueError:
        raise _not_found()
    return _envelope(_detail(updated, db, current_user))


@router.post("/{evaluation_id}/duplicate")
def duplicate_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal, meta = _load(db, evaluation_id, owner_id)
    profile = deal_from_record(copy.deepcopy(deal.deal_data))
    profile.other_details["evaluation"] = {**meta, "name": f"{meta['name']} (copy)"}
    profile.other_details.pop("lead", None)  # a copy is not a delivery; keeps contact data on the original only
    comps = profile.other_details.get("comps")
    if isinstance(comps, dict):  # D17: a copy keeps the items (new ids) but must be accepted again
        comps.pop("accepted", None)
        for item in comps.get("items", []):
            item["id"] = str(uuid.uuid4())
    return _envelope(_detail(_create_deal(db, owner_id, profile, deal.strategy), db, current_user))


def _comps_block(profile) -> dict:
    return profile.other_details.get("comps") or {}


def _comps_snapshot(profile) -> dict | None:
    """D14: the comps evidence as it stood at save time; None (key omitted) when the deal has no comps."""
    block = _comps_block(profile)
    items = block.get("items") or []
    if not items and not block.get("accepted"):
        return None
    return {"items": items, "result": comps_service.calculate_comps(items), "accepted": block.get("accepted")}


def _comps_body(profile) -> dict:
    block = _comps_block(profile)
    items = block.get("items") or []
    return {"items": items, "result": comps_service.calculate_comps(items), "accepted": block.get("accepted")}


@router.get("/{evaluation_id}/comps", response_model=ResponseEnvelope[CompsResponse])
def get_comps(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user, create=False))
    return _envelope(_comps_body(deal_from_record(deal.deal_data)))


@router.put("/{evaluation_id}/comps", response_model=ResponseEnvelope[CompsResponse])
def put_comps(
    evaluation_id: str,
    request: CompsPut,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal, _ = _load(db, evaluation_id, owner_id)
    if deal.archived:
        raise _archived_error()
    profile = deal_from_record(copy.deepcopy(deal.deal_data))
    seen: set[str] = set()
    items = []
    for item in request.items:
        data = item.model_dump(mode="json")
        if not data["id"] or data["id"] in seen:
            data["id"] = str(uuid.uuid4())
        seen.add(data["id"])
        items.append(data)
    block = profile.other_details.setdefault("comps", {})
    block["items"] = items
    # Comps are evidence, not an editable input: no revision bump and no change to value_add (D10).
    updated = _save_comps_block(db, deal, owner_id, profile, bump=False)
    return _envelope(_comps_body(deal_from_record(updated.deal_data)))


def _save_comps_block(db: Session, deal: Deal, owner_id: str, profile, *, bump: bool) -> Deal:
    try:
        return deal_repo.update_assessment_with_revision(
            db,
            deal_id=deal.id,
            user_id=owner_id,
            expected_revision=deal.revision,
            bump_revision=bump,
            updates={"deal_data": _store(profile)},
        )
    except RevisionConflictError as exc:
        raise _revision_error(exc)
    except ValueError:
        raise _not_found()


@router.post("/{evaluation_id}/comps/accept", response_model=ResponseEnvelope[EvaluationDetail])
def accept_comps(
    evaluation_id: str,
    request: CompsAcceptRequest,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal, _ = _load(db, evaluation_id, owner_id)
    if deal.archived:
        raise _archived_error()
    profile = deal_from_record(copy.deepcopy(deal.deal_data))
    suggestion = comps_service.suggestion_or_none(comps_service.calculate_comps(_comps_block(profile).get("items") or []))
    if suggestion is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "COMPS_INSUFFICIENT", "message": f"Add at least {comps_service.MIN_COMPS} comps for an ARV suggestion."},
        )
    before = svc.editable_view(profile)
    # D9: the same path a typed ARV takes; the value comes from the server, never the client.
    profile = svc.apply_inputs(profile, EvaluationInputs(value_add=ValueAddInputs(arv=suggestion["arv"])), scoped_zero=True)
    profile.other_details.setdefault("comps", {})["accepted"] = {
        **suggestion, "accepted_at": datetime.now(timezone.utc).isoformat(),
    }
    updated = _save_comps_block(db, deal, owner_id, profile, bump=svc.editable_view(profile) != before)
    return _envelope(_detail(updated, db, current_user))


def _snapshot_builder(
    origin: str, revision: int, decision_type: str | None = None, acknowledged=None, defaults: dict | None = None,
):
    """Builds the server payload from stored deal_data; runs after the revision CAS (ADR-7)."""

    def build(deal_row: Deal) -> dict:
        strategy = strategies.get(deal_row.strategy)  # 409 strategy_not_available when not enabled
        profile = deal_from_record(deal_row.deal_data)
        payload = build_snapshot_payload(
            profile,
            origin=origin,
            revision=revision,
            engine_version=svc.ENGINE_VERSION,
            evaluation_inputs=svc.inputs_view(profile),
            strategy=deal_row.strategy,
            comps=_comps_snapshot(profile),
            **(defaults or {}),
        )
        if decision_type is not None:
            missing = strategy.missing_fields(profile)
            enforce_decision_rules(decision_type, payload, acknowledged, missing=missing, by_step=strategy.missing_by_step)
        return payload

    return build


def _iso(value) -> str | None:
    return value.isoformat() if value is not None else None


def _snapshot_detail(snapshot: AnalysisSnapshot) -> dict:
    return {
        "id": snapshot.id,
        "origin": snapshot.payload.get("origin"),
        "revision": snapshot.assessment_revision,
        "created_at": _iso(snapshot.created_at),
        "payload": _with_strategy(snapshot.payload),
    }


def _decision_detail(decision: DealVerdict, snapshot: AnalysisSnapshot, current_revision: int) -> dict:
    return {
        "id": decision.id,
        "decision_type": decision.decision_type,
        "verdict_status": decision.verdict_status,
        "revision": decision.assessment_revision,
        "created_at": _iso(decision.computed_at),
        "outdated": current_revision != decision.assessment_revision,
        "snapshot_id": snapshot.id,
        "acknowledged_warnings": (decision.snapshot_payload or {}).get("decision", {}).get("acknowledged_warnings", []),
        "notes": (decision.snapshot_payload or {}).get("decision", {}).get("notes"),
    }


@router.post("/{evaluation_id}/analyses")
def save_analysis(
    evaluation_id: str,
    request: SaveAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal, _ = _load(db, evaluation_id, owner_id)
    if deal.archived:
        raise _archived_error()
    try:
        snapshot, _ = deal_repo.save_analysis_server_built(
            db,
            deal_id=evaluation_id,
            user_id=owner_id,
            expected_revision=request.expected_revision,
            operation_id=str(request.operation_id),
            build_payload=_snapshot_builder("save", request.expected_revision, defaults=_defaults(db, current_user)),
        )
        db.commit()
    except RevisionConflictError as exc:
        db.rollback()
        raise _revision_error(exc)
    except IdempotencyConflictError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "IDEMPOTENCY_CONFLICT"})
    except SnapshotLimitError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "SNAPSHOT_LIMIT"})
    except ValueError:
        db.rollback()
        raise _not_found()
    return _envelope(_snapshot_detail(snapshot))


@router.get("/{evaluation_id}/decision-readiness")
def decision_readiness(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user, create=False))
    profile = deal_from_record(deal.deal_data)
    results = svc.compute_results(profile, deal.strategy, **_defaults(db, current_user))
    missing = results["missing_fields"]
    latest = db.exec(
        select(DealVerdict)
        .where(DealVerdict.deal_id == evaluation_id, DealVerdict.decision_type.is_not(None))
        .order_by(DealVerdict.computed_at.desc())
    ).first()
    latest_summary = None
    if latest is not None:
        latest_snapshot = db.get(AnalysisSnapshot, latest.analysis_snapshot_id)
        latest_summary = _decision_detail(latest, latest_snapshot, deal.revision)
    return _envelope({
        "revision": deal.revision,
        "status": results["verdict"]["status"],
        "reasons": results["verdict"]["reasons"],
        "missing_fields": missing,
        "missing_fields_by_step": results["missing_fields_by_step"],
        "warnings": get_warnings(profile) if deal.strategy == "ltr" else results.get("warnings", []),
        "decisions": {
            "pursue": {"allowed": not missing, "blocked_by": missing},
            "pass": {"allowed": not missing, "blocked_by": missing},
            "investigate_further": {"allowed": True, "blocked_by": []},
        },
        "latest_decision": latest_summary,
    })


@router.post("/{evaluation_id}/decisions")
def record_decision(
    evaluation_id: str,
    request: DecisionRequest,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal, _ = _load(db, evaluation_id, owner_id)
    if deal.archived:
        raise _archived_error()
    acknowledged = list(request.acknowledged_warnings)
    try:
        decision, snapshot, _ = deal_repo.record_decision_with_snapshot(
            db,
            deal_id=evaluation_id,
            user_id=owner_id,
            expected_revision=request.expected_revision,
            operation_id=str(request.operation_id),
            decision_type=request.decision_type,
            notes=request.notes,
            acknowledged_warnings=acknowledged,
            build_payload=_snapshot_builder(
                "decision", request.expected_revision, request.decision_type, acknowledged,
                defaults=_defaults(db, current_user),
            ),
        )
        db.commit()
    except IncompleteDecisionError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "INCOMPLETE_DECISION",
                "missing_fields": exc.missing_fields,
                "missing_fields_by_step": exc.missing_fields_by_step,
            },
        )
    except WarningsNotAcknowledgedError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "WARNINGS_NOT_ACKNOWLEDGED", "warnings": exc.warnings},
        )
    except RevisionConflictError as exc:
        db.rollback()
        raise _revision_error(exc)
    except IdempotencyConflictError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "IDEMPOTENCY_CONFLICT"})
    except SnapshotLimitError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "SNAPSHOT_LIMIT"})
    except ValueError:
        db.rollback()
        raise _not_found()
    current = db.get(Deal, evaluation_id)
    return _envelope(_decision_detail(decision, snapshot, current.revision))


def _naive(value):
    return value.replace(tzinfo=None) if value.tzinfo else value


def _utc_z(value) -> str | None:
    """NFR-DEC-09: every timestamp ends in Z. Naive values are stored UTC."""
    if value is None:
        return None
    from datetime import timezone

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


@router.get("/{evaluation_id}/history")
def list_history(
    evaluation_id: str,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Saved analyses (origin save) and all decisions, newest first. Decision snapshots appear inside decisions."""
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user, create=False))
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    snapshots = db.exec(
        select(AnalysisSnapshot).where(AnalysisSnapshot.deal_id == evaluation_id)
    ).all()
    decisions = db.exec(
        select(DealVerdict).where(DealVerdict.deal_id == evaluation_id, DealVerdict.decision_type.is_not(None))
    ).all()
    rows = [
        {
            "kind": "analysis", "id": s.id, "created_at": _utc_z(s.created_at),
            "revision": s.assessment_revision,
            "outdated": deal.revision != s.assessment_revision,
            "status": s.payload["results"]["evaluation"]["status"],
            "_sort": s.created_at,
        }
        for s in snapshots if s.payload.get("origin") == "save"
    ] + [
        {
            "kind": "decision", "id": d.id, "created_at": _utc_z(d.computed_at),
            "revision": d.assessment_revision, "decision_type": d.decision_type,
            "outdated": deal.revision != d.assessment_revision,
            "status": d.verdict_status,
            "_sort": d.computed_at,
        }
        for d in decisions
    ]
    rows.sort(key=lambda r: (r["_sort"].replace(tzinfo=None) if r["_sort"].tzinfo else r["_sort"], r["id"]), reverse=True)
    page = rows[offset:offset + limit]
    for row in page:
        row.pop("_sort", None)
    next_offset = offset + limit if offset + limit < len(rows) else None
    return _envelope({"items": page, "next_offset": next_offset, "current_revision": deal.revision})


@router.get("/{evaluation_id}/analyses/{snapshot_id}")
def get_analysis(
    evaluation_id: str,
    snapshot_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user, create=False))
    snapshot = db.get(AnalysisSnapshot, snapshot_id)
    if snapshot is None or snapshot.deal_id != evaluation_id or snapshot.payload.get("origin") != "save":
        raise _not_found()
    data = _snapshot_detail(snapshot)
    data["created_at"] = _utc_z(snapshot.created_at)
    data["outdated"] = deal.revision != snapshot.assessment_revision
    return _envelope(data)


@router.get("/{evaluation_id}/decisions/{decision_id}")
def get_decision(
    evaluation_id: str,
    decision_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user, create=False))
    decision = db.get(DealVerdict, decision_id)
    if decision is None or decision.deal_id != evaluation_id or decision.decision_type is None:
        raise _not_found()
    snapshot = db.get(AnalysisSnapshot, decision.analysis_snapshot_id)
    data = _decision_detail(decision, snapshot, deal.revision)
    data["created_at"] = _utc_z(decision.computed_at)
    data["payload"] = _with_strategy(snapshot.payload) if snapshot is not None else None
    return _envelope(data)


@router.get("/{evaluation_id}/activity")
def list_activity(
    evaluation_id: str,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user, create=False)
    _load(db, evaluation_id, owner_id)
    limit = max(1, min(limit, 100))
    events = deal_repo.list_activity_events(
        db, user_id=owner_id, deal_id=evaluation_id, limit=limit + 1, offset=max(0, offset),
    )
    items = [
        {
            "id": e.id,
            "event_type": getattr(e.event_type, "value", e.event_type),
            "created_at": _utc_z(e.created_at),
            "source_record_id": e.source_record_id,
            "old_status": e.old_status,
            "new_status": e.new_status,
        }
        for e in events[:limit]
    ]
    return _envelope({
        "items": items,
        "next_offset": offset + limit if len(events) > limit else None,
    })


@router.post("/{evaluation_id}/sensitivity")
def sensitivity(
    evaluation_id: str,
    body: SensitivityRequest,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Read-only one-way or two-way sensitivity grid (Phase 16). Writes nothing; archived is readable (D10)."""
    owner_id = _deal_owner_id(db, current_user, create=False)
    deal, _ = _load(db, evaluation_id, owner_id)
    try:
        data = sensitivity_service.run(
            deal_from_record(deal.deal_data), deal.strategy, [a.model_dump() for a in body.axes], body.metric,
            **_defaults(db, current_user),
        )
    except sensitivity_service.NotSupported:
        raise HTTPException(status_code=409, detail={
            "code": "sensitivity_not_supported",
            "message": "Sensitivity analysis is available for long-term rental evaluations only.",
        })
    except sensitivity_service.IncompleteBase as exc:
        raise HTTPException(status_code=409, detail={
            "code": "evaluation_incomplete",
            "message": "Complete the evaluation inputs before running a sensitivity grid.",
            "missing_fields": exc.missing_fields,
        })
    return _envelope(data)
