"""Verdict evaluation service — deal scoring and calculation refresh."""
from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
from dataclasses import replace
from math import isfinite
from typing import Dict, List, Optional, Tuple

from app.models.domain import (
    DealProfile,
    EvaluationValue,
    ExpenseLineItems,
    UnderwritingInputs,
    UnderwritingOutputs,
    VerdictOutputs,
    VersionedAssessment,
    VersionedEvaluation,
)
from app.services.calc.extras_service import calculate_extras
from app.services.calc.financing_service import (
    calculate_loan_details,
    calculate_monthly_payment,
)
from app.services.calc.underwriting_service import (
    calculate_cap_rate,
    calculate_cash_on_cash,
    calculate_dscr,
    calculate_noi,
    calculate_total_cash_invested,
)


_EXPENSE_FIELDS = (
    "annual_property_taxes",
    "annual_insurance",
    "monthly_hoa",
    "monthly_property_management",
    "monthly_maintenance_reserve",
    "monthly_owner_paid_utilities",
    "monthly_other_expenses",
)


# Canonical missing-field names -> wizard step (REQ-DEC-02). Order is the flat missing-list order.
CANONICAL_FIELD_STEPS: Dict[str, str] = {
    "address": "property",
    "state": "property",
    "sq_ft": "property",
    "year_built": "property",
    "market_phase": "property",
    "purchase_price": "property",
    "rent_ready_repairs": "property",
    "monthly_rent": "income",
    "vacancy_pct": "income",
    "annual_property_taxes": "expenses",
    "annual_insurance": "expenses",
    "monthly_hoa": "expenses",
    "monthly_property_management": "expenses",
    "monthly_maintenance_reserve": "expenses",
    "monthly_owner_paid_utilities": "expenses",
    "monthly_other_expenses": "expenses",
    "expense_items": "expenses",
    "monthly_expenses": "expenses",
    "annual_expenses": "expenses",
    "loan_amount": "financing",
    "monthly_payment": "financing",
    "annual_debt_service": "financing",
    "purchase_mode": "financing",
    "closing_costs": "financing",
    "annual_interest_rate_pct": "financing",
    "term_years": "financing",
}
_STEP_TO_CANONICAL_KEY = {"rent": "income", "property": "property", "expenses": "expenses", "financing": "financing"}
_CONDO_LIKE = {"Condo", "Townhome"}


def _is_valid_expense_amount(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        amount = float(value)
    except OverflowError:
        return False
    return isfinite(amount) and amount >= 0


def expense_entry(deal: DealProfile) -> Tuple[str, Optional[float]]:
    """Active expense entry method and its total; itemized when none is stored (legacy)."""
    entry = deal.other_details.get("expense_entry") or {}
    mode = entry.get("mode", "itemized")
    return mode, expense_totals(deal).get(mode)


def expense_totals(deal: DealProfile) -> dict:
    """Per-method totals {monthly_total, annual_total}; a legacy single total belongs to its stored mode."""
    entry = deal.other_details.get("expense_entry") or {}
    if "totals" in entry:
        return dict(entry["totals"])
    mode, legacy = entry.get("mode"), entry.get("total_amount")
    return {mode: legacy} if mode in ("monthly_total", "annual_total") and legacy is not None else {}


def deal_annual_operating_expenses(deal: DealProfile) -> float:
    """Annual expenses from the active entry method only (FR-02: no double count)."""
    mode, total = expense_entry(deal)
    if mode == "itemized":
        return calculate_annual_operating_expenses(deal.expense_line_items)
    if not _is_valid_expense_amount(total):
        raise ValueError("total_amount must be a finite non-negative number.")
    annual = float(total) * (12 if mode == "monthly_total" else 1)
    if not _is_valid_expense_amount(annual):
        raise ValueError("Annual operating expenses must be a finite non-negative number.")
    return annual


def calculate_annual_operating_expenses(expenses: ExpenseLineItems) -> float:
    """Converts line-item operating costs into a single annual expense figure."""
    for field in _EXPENSE_FIELDS:
        value = getattr(expenses, field)
        if not _is_valid_expense_amount(value):
            raise ValueError(f"{field} must be a finite non-negative number.")

    try:
        monthly_total = (
            expenses.monthly_hoa
            + expenses.monthly_property_management
            + expenses.monthly_maintenance_reserve
            + expenses.monthly_owner_paid_utilities
            + expenses.monthly_other_expenses
        )
        total = expenses.annual_property_taxes + expenses.annual_insurance + (monthly_total * 12)
    except OverflowError:
        raise ValueError("Annual operating expenses must be a finite non-negative number.") from None
    if not _is_valid_expense_amount(total):
        raise ValueError("Annual operating expenses must be a finite non-negative number.")
    return total


def classify_verdict(
    monthly_cash_flow: Optional[float],
    dscr: Optional[float],
    *,
    has_missing_inputs: bool = False,
    monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET,
    dscr_target: float = BUILT_IN_DSCR_TARGET,
) -> Tuple[str, List[str]]:
    """Classifies a deal according to the cash-flow-first passive rental rules."""
    reasons: List[str] = []

    if has_missing_inputs or monthly_cash_flow is None or dscr is None:
        return "Fail", ["Required inputs are missing for a complete verdict."]

    if monthly_cash_flow < 0:
        reasons.append("Monthly cash flow is negative after debt service.")
    if dscr < 1.0:
        reasons.append("DSCR is below 1.00, which indicates the property does not cover debt safely.")
    if reasons:
        return "Fail", reasons

    if monthly_cash_flow >= monthly_cash_flow_target and dscr >= dscr_target:
        return "Pass", [
            f"Monthly cash flow meets or exceeds the ${monthly_cash_flow_target:,.0f} passive-income target.",
            f"DSCR meets or exceeds the {dscr_target:.2f} lender safety threshold.",
        ]

    if monthly_cash_flow < monthly_cash_flow_target:
        reasons.append(f"Monthly cash flow is positive but below the ${monthly_cash_flow_target:,.0f} target.")
    if 1.0 <= dscr < dscr_target:
        reasons.append(f"DSCR is positive but below the {dscr_target:.2f} comfort threshold.")

    return "Caution", reasons or ["The deal is workable, but it does not clear the preferred passive-income buffer."]


def evaluate_assessment(assessment: VersionedAssessment) -> VersionedEvaluation:
    """Evaluate an assessment with explicit missing and unavailable states."""
    missing: List[str] = []

    purchase_price = assessment.purchase_price
    monthly_rent = assessment.monthly_rent
    vacancy_pct = assessment.vacancy_pct

    if purchase_price is None or purchase_price <= 0:
        missing.append("purchase_price")
    if monthly_rent is None:
        missing.append("monthly_rent")
    if vacancy_pct is None or vacancy_pct < 0 or vacancy_pct > 100:
        missing.append("vacancy_pct")

    annual_expenses: Optional[float] = None
    if assessment.expense_mode == "monthly_total":
        if not _is_valid_expense_amount(assessment.monthly_expenses):
            missing.append("monthly_expenses")
        else:
            annualized = float(assessment.monthly_expenses) * 12
            if _is_valid_expense_amount(annualized):
                annual_expenses = annualized
            else:
                missing.append("monthly_expenses")
    elif assessment.expense_mode == "annual_total":
        if not _is_valid_expense_amount(assessment.annual_expenses):
            missing.append("annual_expenses")
        else:
            annual_expenses = float(assessment.annual_expenses)
    elif assessment.expense_mode == "itemized":
        if assessment.expense_items is None:
            missing.append("expense_items")
        else:
            try:
                annual_expenses = calculate_annual_operating_expenses(assessment.expense_items)
            except ValueError:
                invalid_fields = [
                    field for field in _EXPENSE_FIELDS
                    if not _is_valid_expense_amount(getattr(assessment.expense_items, field))
                ]
                missing.extend(invalid_fields or ["expense_items"])
    else:
        missing.append("expense_mode")

    if assessment.purchase_mode not in {"cash", "financed"}:
        missing.append("purchase_mode")
    if assessment.closing_costs is None:
        missing.append("closing_costs")
    if assessment.rent_ready_repairs is None:
        missing.append("rent_ready_repairs")

    annual_debt_service: Optional[float] = None
    down_payment: Optional[float] = None
    loan_amount: Optional[float] = None

    if assessment.purchase_mode == "cash":
        annual_debt_service = 0.0
        down_payment = purchase_price
        loan_amount = 0.0
    elif assessment.purchase_mode == "financed":
        loan_amount = assessment.loan_amount
        if loan_amount is None:
            if assessment.down_payment is not None and purchase_price is not None:
                loan_amount = purchase_price - assessment.down_payment
                down_payment = assessment.down_payment
        else:
            down_payment = assessment.down_payment
            if down_payment is None and purchase_price is not None:
                down_payment = purchase_price - loan_amount

        if loan_amount is None or loan_amount <= 0:
            missing.append("loan_amount")
        elif purchase_price is not None and loan_amount > purchase_price:
            missing.append("loan_amount")
        if assessment.annual_interest_rate_pct is None or assessment.annual_interest_rate_pct < 0:
            missing.append("annual_interest_rate_pct")
        if assessment.term_years is None or assessment.term_years <= 0:
            missing.append("term_years")

        if (
            loan_amount is not None
            and loan_amount > 0
            and assessment.annual_interest_rate_pct is not None
            and assessment.annual_interest_rate_pct >= 0
            and assessment.term_years is not None
            and assessment.term_years > 0
        ):
            monthly_payment = calculate_monthly_payment(
                loan_amount,
                annual_rate_pct=assessment.annual_interest_rate_pct,
                term_years=assessment.term_years,
            )
            annual_debt_service = monthly_payment * 12

    egi_value: Optional[float] = None
    noi_value: Optional[float] = None
    monthly_cash_flow_value: Optional[float] = None
    dscr_value: Optional[float] = None
    cap_rate_value: Optional[float] = None
    cash_on_cash_value: Optional[float] = None
    total_cash_value: Optional[float] = None

    if monthly_rent is not None and vacancy_pct is not None:
        annual_gross_rent = (monthly_rent + assessment.monthly_other_income) * 12
        egi_value = annual_gross_rent * (1 - vacancy_pct / 100.0)

    extras = calculate_extras(
        purchase_price=purchase_price,
        loan_amount=loan_amount,
        cash_purchase=assessment.purchase_mode == "cash",
        pmi_rate_pct=assessment.pmi_rate_pct,
        points_pct=assessment.points_pct,
        heloc_amount=assessment.heloc_amount,
        heloc_rate_pct=assessment.heloc_rate_pct,
        capex_reserve_pct=assessment.capex_reserve_pct,
        annual_egi=egi_value,
        annual_debt_service=annual_debt_service,
    )
    ev = extras["values"]
    heloc_unknown = extras["states"]["heloc_monthly_interest"] == "unknown"
    # An unset PMI rate leaves today's results unchanged; a HELOC without a rate is unknown, never 0.
    pmi_monthly = ev["pmi_monthly"] or 0.0
    capex_annual = (ev["capex_reserve_monthly"] or 0.0) * 12
    if heloc_unknown:
        annual_debt_service = None
    elif annual_debt_service is not None:
        annual_debt_service += 12 * pmi_monthly + 12 * ev["heloc_monthly_interest"]

    if egi_value is not None and annual_expenses is not None:
        noi_value = egi_value - annual_expenses - capex_annual

    if noi_value is not None and annual_debt_service is not None:
        monthly_cash_flow_value = (noi_value - annual_debt_service) / 12

    if noi_value is not None and annual_debt_service is not None:
        if annual_debt_service > 0:
            dscr_value = noi_value / annual_debt_service

    if noi_value is not None and purchase_price is not None and purchase_price > 0:
        cap_rate_value = noi_value / purchase_price * 100.0

    if (
        assessment.closing_costs is not None
        and assessment.rent_ready_repairs is not None
        and down_payment is not None
    ):
        total_cash_value = (
            down_payment + assessment.closing_costs + assessment.rent_ready_repairs
            + ev["points_cost"] - (assessment.heloc_amount or 0.0)
        )

    if (
        noi_value is not None
        and annual_debt_service is not None
        and total_cash_value is not None
        and total_cash_value > 0
    ):
        cash_on_cash_value = (
            (noi_value - annual_debt_service) / total_cash_value * 100.0
        )

    if extras["active"]:  # money to cents once, at the end (ratios stay unrounded)
        rnd = lambda v: None if v is None else round(v, 2)
        noi_value, monthly_cash_flow_value, total_cash_value = rnd(noi_value), rnd(monthly_cash_flow_value), rnd(total_cash_value)
        extras["values"] = {k: rnd(v) for k, v in extras["values"].items()}

    unavailable = lambda reason: EvaluationValue(
        state="unavailable",
        unit="",
        reasons=[reason],
    )

    egi = (
        EvaluationValue("available", egi_value, "USD/year")
        if egi_value is not None
        else unavailable("Effective gross income cannot be calculated until rent and vacancy are known.")
    )
    noi = (
        EvaluationValue("available", noi_value, "USD/year")
        if noi_value is not None
        else unavailable("NOI cannot be calculated until income and operating expenses are known.")
    )
    monthly_cash_flow = (
        EvaluationValue("available", monthly_cash_flow_value, "USD/month")
        if monthly_cash_flow_value is not None
        else unavailable("Monthly cash flow cannot be calculated until NOI and debt service are known.")
    )
    dscr = (
        EvaluationValue("not_applicable", None, "ratio", ["DSCR is not applicable to cash purchases."])
        if assessment.purchase_mode == "cash"
        else (
            EvaluationValue("available", dscr_value, "ratio")
            if dscr_value is not None
            else unavailable("DSCR cannot be calculated until NOI and financed debt service are known.")
        )
    )
    cap_rate = (
        EvaluationValue("available", cap_rate_value, "percent")
        if cap_rate_value is not None
        else unavailable("Cap rate cannot be calculated until NOI and purchase price are known.")
    )
    total_cash_required = (
        EvaluationValue("available", total_cash_value, "USD")
        if total_cash_value is not None
        else unavailable("Total initial cash is unavailable until acquisition costs are known.")
    )
    cash_on_cash = (
        EvaluationValue("available", cash_on_cash_value, "percent")
        if cash_on_cash_value is not None
        else unavailable("Cash-on-cash return cannot be calculated until total initial cash is known.")
    )

    reasons: List[str] = []
    status = "investigate"
    if missing:
        reasons.append("Missing or invalid inputs: " + ", ".join(missing))
    else:
        cash_flow_met = (
            monthly_cash_flow_value is not None
            and monthly_cash_flow_value >= assessment.monthly_cash_flow_target
        )
        dscr_met = dscr_value is None or dscr_value >= assessment.dscr_target
        if monthly_cash_flow_value is not None and monthly_cash_flow_value < 0:
            status = "fail"
            reasons.append("Monthly cash flow is negative after debt service.")
        elif assessment.purchase_mode == "cash":
            status = "pass" if cash_flow_met else "investigate"
        elif dscr_value is not None and cash_flow_met and dscr_met:
            status = "pass"
        if status == "pass":
            reasons = [f"Monthly cash flow meets the ${assessment.monthly_cash_flow_target:,.0f} target."]
            if assessment.purchase_mode == "financed":
                reasons.append(f"DSCR meets the {assessment.dscr_target:.2f} target.")
        elif status == "investigate":
            if not cash_flow_met:
                reasons.append(f"Monthly cash flow is below the ${assessment.monthly_cash_flow_target:,.0f} target.")
            if not dscr_met:
                reasons.append(f"DSCR is below the {assessment.dscr_target:.2f} target.")

    return VersionedEvaluation(
        noi=noi,
        effective_gross_income=egi,
        monthly_cash_flow=monthly_cash_flow,
        dscr=dscr,
        cap_rate=cap_rate,
        cash_on_cash=cash_on_cash,
        total_cash_required=total_cash_required,
        missing_fields=missing,
        status=status,
        reasons=reasons,
        extras=extras,
    )


def get_missing_fields_for_step(step: str, deal: DealProfile) -> List[str]:
    """Returns the required fields still missing for a wizard step."""
    missing: List[str] = []

    if step == "property":
        if not deal.property_details.address.strip():
            missing.append("address")
        if not deal.property_details.state:
            missing.append("state")
        if deal.property_details.sq_ft is None or deal.property_details.sq_ft <= 0:
            missing.append("sq_ft")
        if deal.property_details.year_built <= 0:
            missing.append("year_built")
        if deal.other_details.get("property_defaults_unconfirmed"):  # REQ-012, new evaluations only
            for name in ("sq_ft", "year_built", "market_phase"):
                if not deal.other_details.get(f"{name}_explicit") and name not in missing:
                    missing.append(name)
        if deal.acquisition_details.purchase_price is None or deal.acquisition_details.purchase_price <= 0:
            missing.append("purchase_price")
        if deal.verdict_inputs.rent_ready_repairs is None:
            missing.append("rent_ready_repairs")
        return missing

    if step == "rent":
        # ADR-8: an explicit 0 is entered (warns, see get_warnings); only None is missing.
        if deal.verdict_inputs.monthly_rent is None:
            missing.append("monthly_rent")
        return missing

    if step == "financing":
        mode = deal.other_details.get("wizard_purchase_mode")
        if mode not in {"cash", "financed"}:
            missing.append("purchase_mode")
        if not deal.capital_markets_details.closing_costs_explicit:
            missing.append("closing_costs")
        if mode != "financed":
            return missing
        if not deal.capital_markets_details.interest_rate_explicit:
            missing.append("annual_interest_rate_pct")
        if not deal.capital_markets_details.term_years_explicit:
            missing.append("term_years")
        if deal.capital_markets_details.loan_amount <= 0:
            missing.append("loan_amount")
        if deal.capital_markets_details.monthly_payment <= 0:
            missing.append("monthly_payment")
        if deal.capital_markets_details.annual_debt_service <= 0:
            missing.append("annual_debt_service")
        return missing

    if step == "expenses":
        mode, total = expense_entry(deal)
        if mode != "itemized":
            if not _is_valid_expense_amount(total):
                missing.append("monthly_expenses" if mode == "monthly_total" else "annual_expenses")
            return missing
        for field in _EXPENSE_FIELDS:
            if not _is_valid_expense_amount(getattr(deal.expense_line_items, field)):
                missing.append(field)
        if all(
            _is_valid_expense_amount(getattr(deal.expense_line_items, field))
            for field in _EXPENSE_FIELDS
        ):
            try:
                calculate_annual_operating_expenses(deal.expense_line_items)
            except ValueError:
                missing.append("expense_items")
        return missing

    return missing


def evaluate_deal_verdict(deal: DealProfile) -> VerdictOutputs:
    """Computes the verdict metrics for the guided rental workflow."""
    verdict_inputs = deal.verdict_inputs
    expenses = deal.expense_line_items
    capital = deal.capital_markets_details
    purchase_price = deal.acquisition_details.purchase_price

    rent_known = verdict_inputs.monthly_rent is not None
    annual_gross_rent = (verdict_inputs.monthly_rent + verdict_inputs.monthly_other_income) * 12 if rent_known else None
    try:
        annual_operating_expenses = deal_annual_operating_expenses(deal)
    except ValueError:
        annual_operating_expenses = None
    effective_gross_income = (
        annual_gross_rent * (1 - (verdict_inputs.vacancy_pct / 100.0)) if rent_known else None
    )
    noi = (
        calculate_noi(annual_gross_rent, verdict_inputs.vacancy_pct, annual_operating_expenses)
        if annual_operating_expenses is not None and rent_known else None
    )
    if purchase_price is None or purchase_price <= 0:
        dscr = monthly_cash_flow = None
        cap_rate = cash_on_cash_return = total_cash_required = None
    else:
        # D-6: an unknown repairs or closing-costs value makes total cash unknown, not zero.
        if (
            verdict_inputs.rent_ready_repairs is None
            or capital.closing_costs is None
            or not capital.closing_costs_explicit
        ):
            total_cash_required = None
        else:
            total_cash_required = calculate_total_cash_invested(
                capital.down_payment, capital.closing_costs, verdict_inputs.rent_ready_repairs,
            )
        if noi is None:
            dscr = monthly_cash_flow = cap_rate = cash_on_cash_return = None
        else:
            dscr = calculate_dscr(noi, capital.annual_debt_service)
            # no debt service means cash flow is NOI/12, not zero (D-3)
            monthly_cash_flow = (noi - capital.annual_debt_service) / 12
            cap_rate = calculate_cap_rate(noi, purchase_price)
            cash_on_cash_return = (
                calculate_cash_on_cash(noi, capital.annual_debt_service, total_cash_required)
                if total_cash_required is not None else None
            )

    has_missing_inputs = bool(
        get_missing_fields_for_step("property", deal)
        or get_missing_fields_for_step("rent", deal)
        or get_missing_fields_for_step("financing", deal)
        or get_missing_fields_for_step("expenses", deal)
    )
    verdict_status, verdict_reasons = classify_verdict(
        monthly_cash_flow=monthly_cash_flow,
        dscr=dscr,
        has_missing_inputs=has_missing_inputs,
    )

    return VerdictOutputs(
        annual_operating_expenses=annual_operating_expenses,
        effective_gross_income=effective_gross_income,
        noi=noi,
        monthly_cash_flow=monthly_cash_flow,
        dscr=dscr,
        cap_rate=cap_rate,
        cash_on_cash_return=cash_on_cash_return,
        total_cash_required=total_cash_required,
        verdict_status=verdict_status,
        verdict_reasons=verdict_reasons,
    )


def get_warnings(deal: DealProfile) -> List[dict]:
    """Explicit-zero warnings (ADR-8, REQ-DEC-03). Non-blocking; Pursue/Pass need acknowledgment."""
    vi, expenses = deal.verdict_inputs, deal.expense_line_items
    condo_like = deal.property_details.asset_type in _CONDO_LIKE
    warnings: List[dict] = []
    if vi.monthly_rent == 0:
        warnings.append({"code": "RENT_ZERO", "message": "Monthly rent is 0.", "fields": ["monthly_rent"]})
    if vi.vacancy_pct == 0:
        warnings.append({"code": "VACANCY_ZERO", "message": "Vacancy is 0%.", "fields": ["vacancy_pct"]})
    if vi.rent_ready_repairs == 0:
        warnings.append({"code": "REPAIRS_ZERO", "message": "Rent-ready repairs are 0.", "fields": ["rent_ready_repairs"]})
    if expense_entry(deal)[0] != "itemized":
        if expense_entry(deal)[1] == 0:
            warnings.append({"code": "REQUIRED_EXPENSE_ZERO", "message": "Total operating expenses are 0.", "fields": ["total_amount"]})
        return warnings
    required = ["annual_property_taxes", "annual_insurance", "monthly_property_management", "monthly_maintenance_reserve"]
    if condo_like:
        required.append("monthly_hoa")
    zero_required = [f for f in required if getattr(expenses, f) == 0]
    if zero_required:
        warnings.append({"code": "REQUIRED_EXPENSE_ZERO", "message": "A required expense line is 0.", "fields": zero_required})
    optional = ["monthly_hoa", "monthly_owner_paid_utilities", "monthly_other_expenses"]
    if not condo_like and all(getattr(expenses, f) == 0 for f in optional):
        warnings.append({"code": "OPTIONAL_EXPENSES_ZERO", "message": "HOA, owner-paid utilities, and other expenses are all 0.", "fields": optional})
    return warnings


def missing_fields_by_step(names: List[str]) -> Dict[str, List[str]]:
    """Derives the by-step view (step keys property, income, expenses, financing) from a flat list."""
    grouped: Dict[str, List[str]] = {"property": [], "income": [], "expenses": [], "financing": []}
    for name in names:
        step = CANONICAL_FIELD_STEPS.get(name)
        if step is not None:
            grouped[step].append(name)
    return grouped


def build_assessment(
    deal: DealProfile,
    *,
    default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET,
    default_dscr_target: float = BUILT_IN_DSCR_TARGET,
) -> VersionedAssessment:
    """Maps a refreshed DealProfile to the assessment the single engine evaluates (ADR-2)."""
    capital = deal.capital_markets_details
    inputs = deal.verdict_inputs
    chosen = user_criteria(deal)
    mode, total = expense_entry(deal)
    return VersionedAssessment(
        monthly_cash_flow_target=chosen.get("monthly_cash_flow_target", default_monthly_cash_flow_target),
        dscr_target=chosen.get("dscr_target", default_dscr_target),
        purchase_mode=deal.other_details.get("wizard_purchase_mode"),
        purchase_price=deal.acquisition_details.purchase_price,
        monthly_rent=inputs.monthly_rent,
        monthly_other_income=inputs.monthly_other_income,
        vacancy_pct=inputs.vacancy_pct,
        expense_mode=mode,
        monthly_expenses=total if mode == "monthly_total" else None,
        annual_expenses=total if mode == "annual_total" else None,
        expense_items=deal.expense_line_items,
        down_payment=capital.down_payment,
        loan_amount=capital.loan_amount,
        # FR-03: defaults are UI suggestions only; unsaved values are unknown, not implied.
        annual_interest_rate_pct=capital.interest_rate_pct if capital.interest_rate_explicit else None,
        term_years=capital.term_years if capital.term_years_explicit else None,
        closing_costs=capital.closing_costs if capital.closing_costs_explicit else None,
        rent_ready_repairs=inputs.rent_ready_repairs,
        pmi_rate_pct=inputs.pmi_rate_pct,
        points_pct=capital.points_pct,
        heloc_amount=capital.heloc_amount,
        heloc_rate_pct=capital.heloc_rate_pct,
        capex_reserve_pct=inputs.capex_reserve_pct,
    )


def evaluate_deal_assessment(
    deal: DealProfile,
    *,
    default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET,
    default_dscr_target: float = BUILT_IN_DSCR_TARGET,
) -> VersionedEvaluation:
    """Single verdict engine (ADR-2): evaluate_assessment plus step-level missing fields.

    Expects a deal whose derived financing is already refreshed. Pure; no writes.
    """
    assessment = build_assessment(
        deal,
        default_monthly_cash_flow_target=default_monthly_cash_flow_target,
        default_dscr_target=default_dscr_target,
    )
    evaluation = evaluate_assessment(assessment)

    names = [
        *evaluation.missing_fields,
        *(name for step in ("property", "rent", "expenses", "financing")
          for name in get_missing_fields_for_step(step, deal)),
    ]
    order = {name: index for index, name in enumerate(CANONICAL_FIELD_STEPS)}
    missing = sorted(dict.fromkeys(names), key=lambda name: order.get(name, len(order)))

    if missing:
        return replace(
            evaluation,
            missing_fields=missing,
            status="investigate",
            reasons=["Missing or invalid inputs: " + ", ".join(missing)],
        )
    return replace(evaluation, missing_fields=[])


def user_criteria(deal: DealProfile) -> dict:
    """Targets the investor explicitly chose; absent keys mean the defaults apply."""
    return dict(deal.other_details.get("criteria") or {})


def evaluate_criteria(assessment: VersionedAssessment, evaluation: VersionedEvaluation) -> List[dict]:
    """Per-criterion result against the evaluated targets (FR-04)."""
    cash_flow = evaluation.monthly_cash_flow
    target = assessment.monthly_cash_flow_target
    if cash_flow.state != "available" or cash_flow.value is None:
        cf = ("cannot_evaluate", "Monthly cash flow is unavailable, so the target cannot be checked.")
    elif cash_flow.value >= target:
        cf = ("met", f"Monthly cash flow meets the ${target:,.0f} target.")
    else:
        cf = ("not_met", f"Monthly cash flow is below the ${target:,.0f} target.")

    dscr = evaluation.dscr
    dscr_target = assessment.dscr_target
    if dscr.state == "not_applicable":
        ds = ("not_applicable", "DSCR does not apply to cash purchases.")
    elif dscr.state != "available" or dscr.value is None:
        ds = ("cannot_evaluate", "DSCR is unavailable (missing inputs or no debt service), so the target cannot be checked.")
    elif dscr.value >= dscr_target:
        ds = ("met", f"DSCR meets the {dscr_target:.2f} target.")
    else:
        ds = ("not_met", f"DSCR is below the {dscr_target:.2f} target.")
    return [
        {"criterion": "monthly_cash_flow", "target": target, "status": cf[0], "reason": cf[1]},
        {"criterion": "dscr", "target": dscr_target, "status": ds[0], "reason": ds[1]},
    ]


def refresh_deal_calculations(deal: DealProfile) -> None:
    """Keeps shared financing, verdict, and underwriting outputs in sync."""
    capital = deal.capital_markets_details
    purchase_price = float(deal.acquisition_details.purchase_price or 0)
    financing_mode = deal.other_details.get("wizard_financing_mode", "LTV %")

    cash = deal.other_details.get("wizard_purchase_mode") == "cash"
    kept_inputs = (capital.ltv_pct, capital.down_payment)  # restored in cash mode

    if purchase_price <= 0:
        capital.loan_amount = 0.0
        if financing_mode != "Down Payment $":
            capital.down_payment = 0.0
        capital.closing_costs = 0.0
        capital.monthly_payment = 0.0
        capital.annual_debt_service = 0.0
    else:
        if financing_mode == "Down Payment $":
            down_payment = max(min(float(capital.down_payment), purchase_price), 0.0)
            loan_amount = max(purchase_price - down_payment, 0.0)
            capital.ltv_pct = int(round((loan_amount / purchase_price) * 100)) if purchase_price else capital.ltv_pct
            closing_costs = purchase_price * (capital.closing_costs_pct / 100.0)
        else:
            loan_amount, down_payment, closing_costs = calculate_loan_details(
                purchase_price,
                capital.ltv_pct,
                capital.closing_costs_pct,
            )

        if cash:  # loan inputs are retained but ignored
            loan_amount, down_payment, monthly_payment = 0.0, purchase_price, 0.0
        else:
            monthly_payment = calculate_monthly_payment(
                loan_amount,
                capital.interest_rate_pct,
                capital.term_years,
            )

        capital.loan_amount = loan_amount
        capital.down_payment = down_payment
        capital.closing_costs = closing_costs
        capital.monthly_payment = monthly_payment
        capital.annual_debt_service = monthly_payment * 12

    deal.verdict_outputs = evaluate_deal_verdict(deal)
    if cash:  # cash-derived values must not overwrite the loan inputs
        capital.ltv_pct, capital.down_payment = kept_inputs
    apply_verdict_to_underwriting_fields(deal)


def apply_verdict_to_underwriting_fields(deal: DealProfile) -> None:
    """Backfills the legacy underwriting models from the verdict workflow data."""
    verdict_inputs = deal.verdict_inputs
    verdict_outputs = deal.verdict_outputs
    rent_known = verdict_inputs.monthly_rent is not None
    annual_gross_rent = (verdict_inputs.monthly_rent or 0.0) + verdict_inputs.monthly_other_income
    egi = annual_gross_rent * 12 * (1 - (verdict_inputs.vacancy_pct / 100.0))
    opex_pct = None
    if verdict_outputs.annual_operating_expenses is not None and rent_known:
        opex_pct = (verdict_outputs.annual_operating_expenses / egi) * 100.0 if egi > 0 else 0.0

    deal.underwriting_inputs = UnderwritingInputs(
        monthly_gross_rent=(verdict_inputs.monthly_rent or 0.0) + verdict_inputs.monthly_other_income if rent_known else None,
        vacancy_pct=verdict_inputs.vacancy_pct,
        opex_pct=opex_pct,
    )
    deal.underwriting_outputs = UnderwritingOutputs(
        noi=verdict_outputs.noi,
        cap_rate_purchase=verdict_outputs.cap_rate,
        dscr=verdict_outputs.dscr,
        cash_on_cash_return=verdict_outputs.cash_on_cash_return,
        total_cash_invested=verdict_outputs.total_cash_required,
    )
