# Phase 3 Proforma and DCF Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Add DCF and IRR to the existing proforma while preserving known projection behavior.

**Architecture:** Keep proforma and loan balance calculations in pure services. Add DCF result dataclasses to the canonical domain model. Keep Streamlit rendering in `proforma_generator.py`. Reuse existing annual debt service and total initial cash fields.

**Tech Stack:** Python, Streamlit, pandas, numpy-financial, pytest.

**Source Specification:** [Phase 3 Proforma and DCF specification](../specs/phase-3-proforma-dcf-spec.md)

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `rental_platform/models/domain.py` | Canonical domain models | Add DCF assumptions and result models |
| `rental_platform/models/__init__.py` | Domain exports | Export DCF types |
| `rental_platform/services/proforma_service.py` | Annual projections and validation | Modify |
| `rental_platform/services/dcf_service.py` | Loan payoff, DCF, NPV, IRR | Create |
| `rental_platform/services/__init__.py` | Service exports | Modify |
| `rental_platform/pages/proforma_generator.py` | Projections, DCF, and IRR UI | Modify |
| `tests/test_proforma.py` | Projection and validation tests | Modify |
| `tests/test_dcf.py` | DCF, loan payoff, NPV, IRR tests | Create |
| `tests/test_phase3_workflow.py` | Page/workflow integration tests | Create |

## Ordered Tasks

### Task 1: Proforma validation and result state

- Requirements: REQ-001, REQ-005
- Dependencies: None
- Files:
  - Modify `rental_platform/services/proforma_service.py`
  - Modify `tests/test_proforma.py`
- Steps:
  - [ ] Add failing tests for holding periods 1 and 10.
  - [ ] Add failing tests for unknown/negative rent, negative OpEx, vacancy outside 0–100, negative debt service, invalid holding period, and rent/expense growth below -100%.
  - [ ] Return unavailable behavior for unknown inputs and reject invalid inputs with `ValueError` containing the field name.
  - [ ] Preserve the existing 3-year 3% rent / 2% expense example byte-for-byte in its calculated values.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_proforma.py -q
```

Expected: existing projection values pass; invalid states are explicit.

### Task 2: DCF domain and loan payoff

- Requirements: REQ-002, REQ-005
- Dependencies: Task 1
- Files:
  - Modify `rental_platform/models/domain.py`
  - Modify `rental_platform/models/__init__.py`
  - Create `rental_platform/services/dcf_service.py`
  - Create `tests/test_dcf.py`
- Steps:
  - [ ] Add `DcfAssumptions`, `DcfYear`, and `DcfOutputs` dataclasses with optional values.
  - [ ] Add failing tests for 0% and 7.5% loan-rate outstanding balance.
  - [ ] Add failing tests for cash purchase, holding period beyond loan term, and unknown/invalid loan fields.
  - [ ] Implement outstanding principal using monthly amortization:
    `balance = P*(1+r)^n - M*((1+r)^n-1)/r`
    for an amortizing loan; use `P - M*n` for 0%; set zero when payments cover the term.
  - [ ] Reject negative/over-100 exit cap and unknown/negative discount/initial cash.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_dcf.py -q
```

Expected: amortized balance and cash-purchase terminal payoff pass exact edge tests.

### Task 3: Terminal value, NPV, and IRR

- Requirements: REQ-002, REQ-003, REQ-004
- Dependencies: Tasks 1 and 2
- Files:
  - Modify `rental_platform/services/dcf_service.py`
  - Modify `rental_platform/services/__init__.py`
  - Modify `tests/test_dcf.py`
- Steps:
  - [ ] Add failing tests for terminal sale `final NOI / exit cap`, terminal proceeds after loan payoff, 5% discount NPV, and financed/cash terminal cases.
  - [ ] Add failing tests for known positive IRR, no sign change, multiple sign changes, and zero initial investment.
  - [ ] Implement annual present values and NPV with `numpy_financial.npv`.
  - [ ] Implement IRR with `numpy_financial.irr`.
  - [ ] Return IRR unavailable when cash flows have no sign change or more than one sign change.
  - [ ] Return unavailable terminal or DCF values for missing/invalid assumptions.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_dcf.py -q
```

Expected: valid NPV/IRR pass; no-sign-change and ambiguous sign-change cases are unavailable.

### Task 4: Proforma page DCF controls

- Requirements: REQ-001 through REQ-005
- Dependencies: Tasks 1–3
- Files:
  - Modify `rental_platform/pages/proforma_generator.py`
  - Modify `rental_platform/models/domain.py` if DCF assumptions persist through `DealProfile`
  - Create `tests/test_phase3_workflow.py`
- Steps:
  - [ ] Add failing Streamlit or pure-page tests for discount 5%, exit cap 5%, 1–10 year boundaries, unavailable initial cash, and unavailable IRR.
  - [ ] Add editable discount-rate and exit-cap controls.
  - [ ] Render annual proforma rows without hiding valid zero/negative NOI or cash flow.
  - [ ] Render terminal sale, outstanding loan, terminal proceeds, annual present values, NPV, and IRR with units and unavailable labels.
  - [ ] Preserve existing proforma assumptions and avoid saving derived DCF outputs as user inputs.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_phase3_workflow.py tests/test_proforma.py tests/test_dcf.py -q
```

Expected: UI renders valid and unavailable DCF states; existing proforma examples remain stable.

### Task 5: Release verification

- Requirements: REQ-001 through REQ-005
- Dependencies: Tasks 1–4
- Files:
  - Modify `docs/specs/README.md` only if status changes
  - Modify `docs/plans/README.md` only if status changes
- Steps:
  - [ ] Run the focused Phase 3 tests.
  - [ ] Run full frontend suite.
  - [ ] Run backend suite if no backend changes; report it for compatibility.
  - [ ] Inspect diff and verify no backend migration or credentials changed.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_phase3_workflow.py tests/test_proforma.py tests/test_dcf.py -q
.venv313/bin/python -m pytest tests/
cd backend && ../.venv313/bin/python -m pytest tests/
```

Expected: Phase 3 focused tests pass; frontend suite has no regressions; backend suite stays green.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-001 projections | 1, 4 | 1–10 year and existing 3-year tests |
| REQ-002 terminal sale | 2, 3, 4 | Exit-cap, payoff, unavailable tests |
| REQ-003 DCF and NPV | 3, 4 | NPV and present-value tests |
| REQ-004 IRR | 3, 4 | Valid and ambiguous IRR tests |
| REQ-005 unavailable state | 1–4 | Unknown/invalid input and UI tests |
| NFR-001 compatibility | 1, 5 | Existing proforma tests and full suite |
| NFR-002 transparency | 2–5 | Units, assumptions, and unavailable reasons |

## Release Verification

- Exact commands:
  - `.venv313/bin/python -m pytest tests/test_phase3_workflow.py tests/test_proforma.py tests/test_dcf.py -q`
  - `.venv313/bin/python -m pytest tests/`
  - `cd backend && ../.venv313/bin/python -m pytest tests/`
- Expected results: no unrelated formula changes; unknown/invalid results do not display as 0 or valid.
- Data checks: no database/API migration, no credentials, no external data calls.
