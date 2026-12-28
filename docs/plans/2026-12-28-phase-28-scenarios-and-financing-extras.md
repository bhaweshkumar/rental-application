# Phase 28 Scenarios and Financing Extras Implementation Plan

## Goal

Add five optional financing extras (PMI, points, HELOC, CapEx reserve, 30-year horizon) to the LTR engine, and a per-deal named
scenario store with a side-by-side compare and a Scenarios tab. Profiles with no extras and no scenarios must give identical results.

## Source Specification

- `docs/specs/phase-28-scenarios-and-financing-extras-spec.md`

## Plan Decisions (clarifications of the spec, no new requirements)

- [Evidence] `ltv_pct` lives at `profile.capital_markets_details.ltv_pct` (not `acquisition_details`, as the D2a table says). The scenario resolver uses the real location.
- First-lien LTV for the PMI gate is `loan_amount / purchase_price * 100` (equals `ltv_pct` in LTV mode and is exact in Down Payment mode). An `ltv_pct` override also switches the copy to `LTV %` mode so the refresh does not overwrite it.
- Extras live in `verdict_inputs` (`pmi_rate_pct`, `capex_reserve_pct`) and `capital_markets_details` (`points_pct`, `heloc_amount`, `heloc_rate_pct`); old stored rows read as `None` through dataclass defaults.
- A `None` PMI rate with first-lien LTV above 80 reports `pmi_monthly` null, state `unknown` and the missing field, but does not null the existing outputs (an unset extra leaves today's results unchanged, spec D11 and the golden criterion). A HELOC with `heloc_amount` above 0 and no rate nulls cash flow, DSCR, cash-on-cash and `annual_debt_service_incl_extras`.
- When any extra is set, money outputs (NOI, cash flow, total cash required, the new outputs) are rounded to cents once at the end; ratios (DSCR, cap rate, cash-on-cash) stay unrounded so criteria checks are unaffected. With all extras unset nothing is rounded (identical to today).
- The new numeric outputs sit in `results.outputs`; `extras_state` and `extras_missing_fields` are siblings of `outputs` in `results`.
- Over-100 combined LTV: 422 naming `heloc_amount` on save (`apply_inputs`), `invalid_override` in scenarios.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/services/calc/extras_service.py` | Pure extras formulas, states, missing fields | Create |
| `backend/app/models/domain/domain.py` | Five optional fields | Modify |
| `backend/app/services/calc/verdict_service.py` | Assessment carries extras; evaluation applies them | Modify |
| `backend/app/services/evaluation_service.py` | Expose outputs, inputs, `ENGINE_VERSION` | Modify |
| `backend/app/services/calc/proforma_service.py`, `dcf_service.py`, `models/schemas/evaluations.py` | Horizon 30 | Modify |
| `backend/app/services/calc/scenario_service.py` | Override resolver, compare | Create |
| `backend/app/models/db/deal_scenario.py`, `repositories/scenario_repo.py`, `alembic/versions/0003_deal_scenarios.py` | Storage | Create |
| `backend/app/routers/v1/scenarios.py`, `models/schemas/scenarios.py` | Routes | Create |
| `frontend/src/...` Scenarios tab, Financing extras fields, Sensitivity save action | UI | Create and modify |
| `backend/tests/...`, `frontend` unit and e2e specs | Tests | Create |

## Ordered Tasks

### Task 1: Extras engine (REQ-2901)

- Requirements: REQ-2901, NFR-2902
- Dependencies: none
- Files: `extras_service.py`, `domain.py`, `verdict_service.py`, `evaluation_service.py`, `test_extras_service.py`
- Steps: write failing tests for worked examples 1 to 5 and golden no-extras equality; implement; bump `ENGINE_VERSION`.
- Tests and expected results: examples match to the cent; existing suites unchanged.

### Task 2: Inputs and horizon (REQ-2902, REQ-2906 backend)

- Requirements: REQ-2902, REQ-2906
- Dependencies: Task 1
- Files: `schemas/evaluations.py`, `evaluation_service.py`, proforma and DCF services
- Steps: add input fields (blank saves `null`, 0 saves 0), echo them, cap 10 to 30, 30-over-limit rejected.
- Tests and expected results: round trip null versus 0; horizon 1, 10, 30 accepted; 0, 31, bool, float rejected.

### Task 3: Scenario storage and migration (REQ-2903, NFR-2901)

- Requirements: REQ-2903, NFR-2901
- Dependencies: none
- Files: `deal_scenario.py`, `scenario_repo.py`, migration, `test_migration_scenarios.py`
- Steps: model, repository, migration with downgrade; test on a throwaway SQLite file.
- Tests and expected results: upgrade, downgrade, re-upgrade; `deals` intact; single head.

### Task 4: Scenario routes and compare (REQ-2903, REQ-2904)

- Requirements: REQ-2903, REQ-2904, NFR-2902
- Dependencies: Tasks 1 to 3
- Files: `scenario_service.py`, `scenarios.py` router and schemas, `test_scenarios_api.py`
- Steps: resolver and bounds, CRUD with error codes, compare with deltas and truncation.
- Tests and expected results: each status and code in the spec; read-only compare; soft-delete 404.

### Task 5: Scenarios tab (REQ-2905)

- Requirements: REQ-2905
- Dependencies: Task 4
- Files: tab view, API client, `evaluationTabs.ts`, Sensitivity "Save as scenario"
- Steps: component tests first, then view; LTR-only registration.
- Tests and expected results: Unknown versus 0, text markers, no decision action.

### Task 6: Extras fields in Financing (REQ-2906)

- Requirements: REQ-2906
- Dependencies: Tasks 1, 2
- Files: Financing step, results view, tests
- Steps: blank versus 0 fields; results show extras only when set.
- Tests and expected results: round trip; no money computed in the frontend.

### Task 7: Verification and e2e

- Requirements: all
- Dependencies: Tasks 1 to 6
- Steps: full suites; isolated e2e for the Scenarios journey and axe check on ports 5328 and 8328.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2901 | 1 | `test_extras_service.py` |
| REQ-2902 | 2 | horizon tests |
| REQ-2903 | 3, 4 | `test_scenarios_api.py`, migration test |
| REQ-2904 | 4 | compare tests |
| REQ-2905 | 5, 7 | component and e2e tests |
| REQ-2906 | 2, 6 | round trip tests |
| NFR-2901 | 3 | dependency files unchanged, one head |
| NFR-2902 | 1, 4 | existing suites, compare timing test |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/ -q`; root `pytest tests -q`; from `frontend/` `type-check`, `lint`, `test:unit`, `build`; isolated e2e for the new specs only.
- Expected results: all pass; `package*.json` and requirements unchanged.
- Data or migration checks: `DATABASE_URL=sqlite:////tmp/p28-mig.db` upgrade head, downgrade -1, upgrade head.
