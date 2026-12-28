"""Pure functions that turn evaluation inputs into a DealProfile and results.

No financial formula lives here; everything delegates to app.services.calc.
"""
import copy
from datetime import timezone
from dataclasses import fields
from typing import Optional

from app.models.domain.domain import DealProfile
from app.services.calc.extras_service import calculate_extras, check_combined_ltv
from app.services.calc.flip_service import calculate_flip, flip_inputs_from_profile
from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
from app.services.calc.multifamily_service import calculate_multifamily, multifamily_inputs_from_profile
from app.services.calc.str_service import calculate_str, str_inputs_from_profile
from app.services.calc.wholesale_service import calculate_wholesale, wholesale_inputs_from_profile
from app.services.calc.market_service import apply_market_assumptions, set_vacancy_override
from app.services.calc.results_blocks import (
    build_depreciation_block, build_market_block, build_profit_first_block, build_projection_block, build_refinance_block,
    build_value_add_block,
)
from app.services.calc.verdict_service import (
    build_assessment,
    evaluate_criteria,
    evaluate_deal_assessment,
    expense_entry,
    expense_totals,
    get_missing_fields_for_step,
    missing_fields_by_step,
    refresh_deal_calculations,
    user_criteria,
)

from app.services import strategies
from app.models.schemas.evaluations import (
    DepreciationInputs, EvaluationInputs, FlipCriteriaInputs, FlipInputs, ProfitFirstTaps, ProjectionInputs, RefinanceInputs, ValueAddInputs,
    MultifamilyCriteriaInputs, MultifamilyInputs, StrCriteriaInputs, StrInputs, WholesaleCriteriaInputs, WholesaleInputs,
)

_VERDICT_EXTRAS = ("pmi_rate_pct", "capex_reserve_pct")
_EXTRAS_INPUTS = ("pmi_rate_pct", "points_pct", "heloc_amount", "heloc_rate_pct", "capex_reserve_pct")


class ProviderSourceMismatch(ValueError):
    """A provenance entry whose value is not the stored field value (REQ-522); args[0] is the key."""


# provenance key -> stored field value
_SOURCE_FIELDS = {
    "sq_ft": lambda p: p.property_details.sq_ft,
    "year_built": lambda p: p.property_details.year_built,
    "asset_type": lambda p: p.property_details.asset_type,
    "monthly_rent": lambda p: p.verdict_inputs.monthly_rent,
    "annual_property_taxes": lambda p: p.expense_line_items.annual_property_taxes,
    "arv": lambda p: (p.other_details.get("value_add") or {}).get("arv"),
}


def live_provider_sources(profile: DealProfile) -> dict:
    """Entries whose value still equals the stored field value (REQ-523)."""
    stored = profile.other_details.get("provider_sources") or {}
    return {k: e for k, e in stored.items() if k in _SOURCE_FIELDS and _SOURCE_FIELDS[k](profile) == e.get("value")}


ENGINE_VERSION = "2026.12.12"
# API step name -> verdict_service step name
_MISSING_STEPS = {"property": "property", "income": "rent", "financing": "financing", "expenses": "expenses"}


def build_new_profile(name: str, address: str) -> DealProfile:
    profile = DealProfile()
    # DealProfile defaults to a 250000 placeholder; a new evaluation must start with no price.
    profile.acquisition_details.purchase_price = None
    profile.property_details.address = address.strip()
    # Never entered is None (missing); an explicit 0 is entered and warns (ADR-8).
    profile.verdict_inputs.monthly_rent = None
    for f in fields(profile.expense_line_items):
        setattr(profile.expense_line_items, f.name, None)
    # REQ-012: sq_ft, year_built and market_phase stay missing until saved explicitly.
    profile.other_details["property_defaults_unconfirmed"] = True
    profile.other_details["evaluation"] = {"name": name, "current_step": "property"}
    return profile


def apply_inputs(profile: DealProfile, inputs: EvaluationInputs, *, scoped_zero: bool = True) -> DealProfile:
    """Apply a partial update to a copy and refresh calculated fields.

    scoped_zero=False skips the REQ-011 zero-fill (CSV import keeps unknown unknown).
    """
    p = copy.deepcopy(profile)
    prop, cap, vi = p.property_details, p.capital_markets_details, p.verdict_inputs
    sent = inputs.model_fields_set

    if "purchase_price" in sent:
        p.acquisition_details.purchase_price = inputs.purchase_price
    if "rent_ready_repairs" in sent:
        vi.rent_ready_repairs = inputs.rent_ready_repairs

    def _set(target, group):
        if group is None:
            return
        for field in group.model_fields_set:
            value = getattr(group, field)
            if value is not None:
                setattr(target, field, value)

    pg = inputs.property
    if pg is not None:
        _set(prop, pg.model_copy(update={"unit_count": None}))
        if "sq_ft" in pg.model_fields_set:  # confirmation marker used only by value-add
            if pg.sq_ft is None:
                p.other_details.pop("sq_ft_explicit", None)
            else:
                p.other_details["sq_ft_explicit"] = True
        for name in ("year_built", "market_phase"):
            if getattr(pg, name) is not None:
                p.other_details[f"{name}_explicit"] = True
        if pg.address is not None:
            prop.address = pg.address.strip()
        if pg.market_phase is not None or pg.state is not None:
            apply_market_assumptions(p)

    fg = inputs.financing
    if fg is not None:
        if fg.mode is not None:
            p.other_details["wizard_financing_mode"] = fg.mode
        if fg.purchase_mode is not None:
            p.other_details["wizard_purchase_mode"] = fg.purchase_mode
        _set(cap, fg.model_copy(update={"mode": None, "purchase_mode": None, **{f: None for f in _EXTRAS_INPUTS}}))
        for name in _EXTRAS_INPUTS:  # explicit null clears; 0 is kept
            if name in fg.model_fields_set:
                setattr(vi if name in _VERDICT_EXTRAS else cap, name, getattr(fg, name))
        if fg.closing_costs_pct is not None:
            cap.closing_costs_explicit = True
        if fg.interest_rate_pct is not None:
            cap.interest_rate_explicit = True
        if fg.term_years is not None:
            cap.term_years_explicit = True

    ig = inputs.income
    if ig is not None:
        if ig.monthly_rent is not None:
            vi.monthly_rent = ig.monthly_rent
        if ig.monthly_other_income is not None:
            vi.monthly_other_income = ig.monthly_other_income
        if ig.vacancy_is_override is False:
            prop.vacancy_override = prop.vacancy_override_pct = None
            prop.vacancy_is_override = False
            apply_market_assumptions(p)
        elif ig.vacancy_pct is not None:
            vi.vacancy_pct = ig.vacancy_pct
            set_vacancy_override(p, ig.vacancy_pct)

    if inputs.criteria is not None:
        chosen = user_criteria(p)
        for name in inputs.criteria.model_fields_set:
            value = getattr(inputs.criteria, name)
            if value is None:
                chosen.pop(name, None)  # null reverts to the default suggestion
            else:
                chosen[name] = value
        if chosen:
            p.other_details["criteria"] = chosen
        else:
            p.other_details.pop("criteria", None)

    for group in ("value_add", "flip", "flip_criteria", "wholesale", "wholesale_criteria", "str", "str_criteria", "multifamily", "multifamily_criteria", "projection", "refinance", "depreciation", "profit_first"):
        group_in = getattr(inputs, group)
        if group_in is None:
            continue
        stored = dict(p.other_details.get(group) or {})
        for name in group_in.model_fields_set:
            value = getattr(group_in, name)
            if value is None:
                stored.pop(name, None)
            else:
                # `units` rows are models; store plain dicts, replacing the list whole
                stored[name] = [r.model_dump() for r in value] if name == "units" else value
        if stored:
            p.other_details[group] = stored
        else:
            p.other_details.pop(group, None)

    eg = inputs.expenses
    if eg is not None:
        entry = dict(p.other_details.get("expense_entry") or {})
        if eg.mode is not None and (entry or eg.mode != expense_entry(p)[0]):
            entry["mode"] = eg.mode
        # Totals are stored per method; switching mode never moves or reinterprets a figure.
        totals = expense_totals(p)
        entry.pop("total_amount", None)
        if eg.total_amount is not None and entry.get("mode") in ("monthly_total", "annual_total"):
            totals[entry["mode"]] = eg.total_amount
        if totals:
            entry["totals"] = totals
        if entry:
            p.other_details["expense_entry"] = entry
        # Itemized values are always kept; only the active mode feeds the engine.
        _set(p.expense_line_items, eg.model_copy(update={"mode": None, "total_amount": None}))
        if scoped_zero and expense_entry(p)[0] == "itemized":  # REQ-011: unset itemized fields become an explicit 0
            for f in fields(p.expense_line_items):
                if getattr(p.expense_line_items, f.name) is None:
                    setattr(p.expense_line_items, f.name, 0.0)
    if scoped_zero and pg is not None and vi.rent_ready_repairs is None and "rent_ready_repairs" not in sent:
        vi.rent_ready_repairs = 0.0  # REQ-011; an explicit null in the same request stays cleared
    if pg is not None and pg.unit_count is not None:
        p.other_details["unit_count"] = pg.unit_count
    # The mismatch check runs last, after every other field is applied. Raising here is safe only because
    # `p` is a deep copy that the caller discards on error, so nothing partial is ever stored.
    sources = dict(p.other_details.get("provider_sources") or {})
    if inputs.provider_sources is not None:
        for name in inputs.provider_sources.model_fields_set:
            entry = getattr(inputs.provider_sources, name)
            if entry is None:
                sources.pop(name, None)
                continue
            if _SOURCE_FIELDS[name](p) != entry.value:
                raise ProviderSourceMismatch(name)
            sources[name] = entry.model_dump(mode="json") | {"retrieved_at": entry.retrieved_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")}
    p.other_details["provider_sources"] = sources
    live = live_provider_sources(p)  # stale entries are dropped on save (REQ-523)
    if live:
        p.other_details["provider_sources"] = live
    else:
        p.other_details.pop("provider_sources")
    refresh_deal_calculations(p)
    if p.capital_markets_details.heloc_amount:  # combined LTV above 100 is rejected, naming heloc_amount
        check_combined_ltv(_extras_for(p))
    return p


def _extras_for(p: DealProfile) -> dict:
    cap, vi = p.capital_markets_details, p.verdict_inputs
    return calculate_extras(
        purchase_price=p.acquisition_details.purchase_price, loan_amount=cap.loan_amount,
        cash_purchase=p.other_details.get("wizard_purchase_mode") == "cash", pmi_rate_pct=vi.pmi_rate_pct,
        points_pct=cap.points_pct, heloc_amount=cap.heloc_amount, heloc_rate_pct=cap.heloc_rate_pct,
        capex_reserve_pct=vi.capex_reserve_pct, annual_egi=None, annual_debt_service=None,
    )


def _missing(profile: DealProfile) -> dict[str, list[str]]:
    return {api: get_missing_fields_for_step(step, profile) for api, step in _MISSING_STEPS.items()}


def is_complete(profile: DealProfile, strategy: str = "ltr") -> bool:
    """Complete means no missing field under the strategy's engine (ADR-2, REQ-DEC-02)."""
    return not strategies.get(strategy).missing_fields(profile)


def _num(value: Optional[float], available: bool = True):
    return value if available else None


# API output name -> single-engine metric field (ADR-2)
_OUTPUT_METRICS = {
    "effective_gross_income": "effective_gross_income",
    "noi": "noi",
    "monthly_cash_flow": "monthly_cash_flow",
    "dscr": "dscr",
    "cap_rate": "cap_rate",
    "cash_on_cash_return": "cash_on_cash",
    "total_cash_required": "total_cash_required",
}


def _with_sources(results: dict, strategy: str, sources: tuple[str, str]) -> dict:
    """Additive `*_source` (REQ-2606): "deal", "default" (owner row) or "built_in". Added after calc, so snapshots never carry it."""
    crit = results.get("criteria")
    if strategy == "ltr" and crit is not None:
        for name, src in zip(("monthly_cash_flow_target", "dscr_target"), sources):
            crit[f"{name}_source"] = src if crit[f"{name}_is_default"] else "deal"
    elif strategy in ("str", "multifamily") and crit is not None:
        for name, src in zip(("monthly_cash_flow_target", "dscr_target"), sources):
            crit[name]["source"] = src if crit[name]["is_default"] else "deal"
    return results


def compute_results(
    profile: DealProfile,
    strategy: str = "ltr",
    *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET,
    default_sources: tuple[str, str] = ("built_in", "built_in"),
) -> dict:
    results = strategies.get(strategy).compute_results(profile, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
    return _with_sources(results, strategy, default_sources)


def compute_ltr_results(profile: DealProfile, always_extras: bool = False, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    """always_extras=True (scenario compare) emits the Phase 28 keys for every profile; otherwise only when an
    extra is set or a field is missing, so profiles without extras keep their pre-Phase-28 shape."""
    p = copy.deepcopy(profile)
    refresh_deal_calculations(p)
    vo, cap = p.verdict_outputs, p.capital_markets_details
    has_price = (p.acquisition_details.purchase_price or 0) > 0
    evaluation = evaluate_deal_assessment(p, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
    missing = evaluation.missing_fields
    assessment = build_assessment(p, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
    chosen = user_criteria(p)
    extras = evaluation.extras or {}
    show_extras = always_extras or extras.get("active") or bool(extras.get("missing_fields"))
    return {
        "engine_version": ENGINE_VERSION,
        "complete": not missing,
        "missing_fields": missing,
        "missing_fields_by_step": missing_fields_by_step(missing),
        "criteria": {
            "monthly_cash_flow_target": assessment.monthly_cash_flow_target,
            "dscr_target": assessment.dscr_target,
            "monthly_cash_flow_target_is_default": "monthly_cash_flow_target" not in chosen,
            "dscr_target_is_default": "dscr_target" not in chosen,
        },
        "criteria_results": evaluate_criteria(assessment, evaluation),
        "verdict": {"status": evaluation.status, "reasons": list(evaluation.reasons)},
        # Null unless the state is available (REQ-DEC-02); no 0.0 for unknowns.
        "outputs": {
            "annual_operating_expenses": vo.annual_operating_expenses,
            **{
                output: (getattr(evaluation, metric).value
                         if getattr(evaluation, metric).state == "available" else None)
                for output, metric in _OUTPUT_METRICS.items()
            },
            **(extras.get("values", {}) if show_extras else {}),
        },
        **({"extras_state": extras["states"], "extras_missing_fields": extras["missing_fields"]} if show_extras else {}),
        "output_states": {
            output: getattr(evaluation, metric).state for output, metric in _OUTPUT_METRICS.items()
        },
        # Financing values are unavailable (null) without a purchase price.
        "market": build_market_block(p),
        "value_add": build_value_add_block(p),
        "projection": build_projection_block(p),
        "refinance": build_refinance_block(p),
        "depreciation": build_depreciation_block(p),
        "profit_first": build_profit_first_block(p),
        "financing": {
            "loan_amount": _num(cap.loan_amount, has_price),
            "down_payment": _num(cap.down_payment, has_price),
            "closing_costs": _num(cap.closing_costs, has_price),
            "monthly_payment": _num(cap.monthly_payment, has_price),
            "annual_debt_service": _num(cap.annual_debt_service, has_price),
        },
    }


def compute_flip_results(profile: DealProfile, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:  # targets unused: no shared defaults
    return calculate_flip(flip_inputs_from_profile(profile), ENGINE_VERSION)


def compute_wholesale_results(profile: DealProfile, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:  # targets unused: no shared defaults
    return calculate_wholesale(wholesale_inputs_from_profile(profile), ENGINE_VERSION)


def compute_str_results(profile: DealProfile, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    return calculate_str(str_inputs_from_profile(profile), ENGINE_VERSION, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)


def compute_multifamily_results(profile: DealProfile, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    return calculate_multifamily(multifamily_inputs_from_profile(profile), ENGINE_VERSION, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)


def expense_view(profile: DealProfile) -> dict:
    mode, total = expense_entry(profile)
    return {"mode": mode, "total_amount": total, "totals": expense_totals(profile)}


def editable_view(profile: DealProfile) -> dict:
    """User-editable input groups only (ADR-3). Excludes outputs, derived financing, and current_step."""
    prop, cap, vi, acq = (
        profile.property_details, profile.capital_markets_details,
        profile.verdict_inputs, profile.acquisition_details,
    )
    return {
        "property": {f: getattr(prop, f) for f in (
            "address", "asset_type", "state", "sq_ft", "year_built", "market_phase",
            "vacancy_is_override", "vacancy_override_pct",
        )} | {"unit_count": profile.other_details.get("unit_count")},
        "purchase_price": acq.purchase_price,
        "income": {f: getattr(vi, f) for f in (
            "monthly_rent", "monthly_other_income", "vacancy_pct", "rent_ready_repairs",
        )},
        "expenses": {f: getattr(profile.expense_line_items, f) for f in (
            "annual_property_taxes", "annual_insurance", "monthly_hoa",
            "monthly_property_management", "monthly_maintenance_reserve",
            "monthly_owner_paid_utilities", "monthly_other_expenses",
        )} | expense_view(profile),
        "financing": {f: getattr(cap, f) for f in (
            "ltv_pct", "down_payment", "closing_costs_pct", "interest_rate_pct",
            "term_years", "closing_costs_explicit", "interest_rate_explicit",
            "term_years_explicit",
        )} | _extras_inputs(profile),
        # Provenance is a note about a value, not an input: it never bumps the revision (ADR-3).
        "other": {k: v for k, v in profile.other_details.items() if k not in ("evaluation", "provider_sources", "lead")},
    }


def _extras_inputs(profile: DealProfile) -> dict:
    return {n: getattr(profile.verdict_inputs if n in _VERDICT_EXTRAS else profile.capital_markets_details, n)
            for n in _EXTRAS_INPUTS}


def inputs_view(profile: DealProfile) -> dict:
    prop, cap, vi, acq = (
        profile.property_details, profile.capital_markets_details,
        profile.verdict_inputs, profile.acquisition_details,
    )
    e = profile.expense_line_items
    return {
        "property": {
            "address": prop.address, "asset_type": prop.asset_type, "state": prop.state,
            "sq_ft": prop.sq_ft, "year_built": prop.year_built, "market_phase": prop.market_phase,
            "unit_count": profile.other_details.get("unit_count"),
        },
        "purchase_price": acq.purchase_price,
        "financing": {
            "purchase_mode": profile.other_details.get("wizard_purchase_mode"),
            "mode": profile.other_details.get("wizard_financing_mode", "LTV %"),
            "ltv_pct": cap.ltv_pct, "down_payment": cap.down_payment,
            "interest_rate_pct": cap.interest_rate_pct, "term_years": cap.term_years,
            "closing_costs_pct": cap.closing_costs_pct,
        } | {k: v for k, v in _extras_inputs(profile).items() if v is not None},  # set extras only: old shapes stay
        "income": {
            "monthly_rent": vi.monthly_rent, "monthly_other_income": vi.monthly_other_income,
            "vacancy_pct": vi.vacancy_pct, "vacancy_is_override": prop.vacancy_is_override,
        },
        "expenses": {
            f: getattr(e, f) for f in (
                "annual_property_taxes", "annual_insurance", "monthly_hoa",
                "monthly_property_management", "monthly_maintenance_reserve",
                "monthly_owner_paid_utilities", "monthly_other_expenses",
            )
        } | expense_view(profile),
        "rent_ready_repairs": vi.rent_ready_repairs,
    } | _saved_value_add(profile) | _saved_projection(profile) | _saved_group(profile, "refinance", RefinanceInputs) | _saved_group(profile, "depreciation", DepreciationInputs) | _saved_group(profile, "profit_first", ProfitFirstTaps) | _saved_group(profile, "flip", FlipInputs) | _saved_group(profile, "flip_criteria", FlipCriteriaInputs) | _saved_group(profile, "wholesale", WholesaleInputs) | _saved_group(profile, "wholesale_criteria", WholesaleCriteriaInputs) | _saved_group(profile, "str", StrInputs) | _saved_group(profile, "str_criteria", StrCriteriaInputs) | _saved_group(profile, "multifamily", MultifamilyInputs) | _saved_group(profile, "multifamily_criteria", MultifamilyCriteriaInputs) | _saved_sources(profile)


def _saved_sources(profile: DealProfile) -> dict:
    live = live_provider_sources(profile)
    return {"provider_sources": live} if live else {}


def _saved_value_add(profile: DealProfile) -> dict:
    """Saved value-add keys only, so snapshots without value-add keep their shape."""
    saved = profile.other_details.get("value_add") or {}
    keys = {f: saved[f] for f in ValueAddInputs.model_fields if f in saved}
    return {"value_add": keys} if keys else {}


def _saved_projection(profile: DealProfile) -> dict:
    """Saved projection keys only, so snapshots without them keep their shape."""
    saved = profile.other_details.get("projection") or {}
    keys = {f: saved[f] for f in ProjectionInputs.model_fields if f in saved}
    return {"projection": keys} if keys else {}


def _saved_group(profile: DealProfile, group: str, model) -> dict:
    """Saved keys of one inputs group only, so snapshots without them keep their shape."""
    saved = profile.other_details.get(group) or {}
    keys = {f: saved[f] for f in model.model_fields if f in saved}
    return {group: keys} if keys else {}


def detail_inputs_view(profile: DealProfile) -> dict:
    """API echo: inputs_view with unconfirmed financing defaults as None (Q-1). Snapshots keep inputs_view."""
    view = inputs_view(profile)
    saved = profile.other_details.get("value_add") or {}
    view["value_add"] = {f: saved.get(f) for f in ValueAddInputs.model_fields}
    saved_p = profile.other_details.get("projection") or {}
    view["projection"] = {f: saved_p.get(f) for f in ProjectionInputs.model_fields}
    for group, model in (("refinance", RefinanceInputs), ("depreciation", DepreciationInputs), ("profit_first", ProfitFirstTaps), ("flip", FlipInputs), ("flip_criteria", FlipCriteriaInputs), ("wholesale", WholesaleInputs), ("wholesale_criteria", WholesaleCriteriaInputs), ("str", StrInputs), ("str_criteria", StrCriteriaInputs), ("multifamily", MultifamilyInputs), ("multifamily_criteria", MultifamilyCriteriaInputs)):
        saved_g = profile.other_details.get(group) or {}
        view[group] = {f: saved_g.get(f) for f in model.model_fields}
    view["financing"].update(_extras_inputs(profile))  # null means not set; 0 is a real value
    view["provider_sources"] = live_provider_sources(profile)
    view["comps_accepted"] = (profile.other_details.get("comps") or {}).get("accepted") or None
    cap = profile.capital_markets_details
    for field, flag in (
        ("interest_rate_pct", cap.interest_rate_explicit),
        ("term_years", cap.term_years_explicit),
        ("closing_costs_pct", cap.closing_costs_explicit),
    ):
        if not flag:
            view["financing"][field] = None
    return view
