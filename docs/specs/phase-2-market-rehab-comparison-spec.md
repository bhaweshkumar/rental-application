# Phase 2: Market, Rehab, and Comparison Specification

## Status

Approved (original scope, REQ-001 to REQ-005, NFR-001, NFR-002).

Amendment A1 (2026-12-24, REQ-006 to REQ-010 and the "Amendment A1" section at the end): **Approved by the owner on 2026-12-24**, including D-A1-5 (optional Value-add step), the total capital needed definition, and archived evaluations selectable in comparison. It retargets delivery to the FastAPI backend and the Vue UI and adds the decisions below. 
## Problem and Goals

Help investors assess a property's market context and physical renovation needs,
then compare saved assessments using the same assumptions and unavailable-result
rules.

## Scope

### In scope

- Market and regulatory intake.
- Acquisition and rehab modeling.
- Manual ARV entry.
- Saved-assessment property comparison.

### Out of scope

- External ARV lookup.
- Hosted market-data providers.
- Forward projections and DCF.
- Portfolio management.

## Users and Scenarios

Users evaluate a residential property and compare saved assessments. The system
must preserve saved snapshot inputs and never silently replace unknown values
with assumed values.

## Assumptions and Decisions

- Architecture (superseded by Amendment A1, see REQ-006): extend DealProfile;
  keep calculations in `rental_platform/services/`; keep rendering in
  `rental_platform/pages/`; compare saved DealProfiles.
- Recovery and Expansion use 5% vacancy.
- Hyper-Supply and Recession use 8% vacancy.
- Vacancy changes only when an investor has not explicitly overridden vacancy.
- Existing state labels are user-visible assumptions, not verified legal facts.
- Unknown ARV and unknown ranking inputs remain unavailable.
- Comparison rows exclude properties that lack the selected ranking metric.

## Functional Requirements

### REQ-001: Market assumptions

- Behavior: Select market phase and state. Recovery/Expansion default to 5%
  vacancy. Hyper-Supply/Recession default to 8% vacancy.
- Acceptance: Switching market phase updates only an implicit vacancy default.
  An explicit investor override survives market-phase changes. Unknown state
  displays a clearly labeled Unknown risk. Vacancy edits in the wizard or
  underwriting are explicit overrides; displayed market vacancy matches the
  shared calculation input.

### REQ-002: Regulatory risk

- Behavior: Texas, Indiana, and Alabama display Low Risk. California and New
  Jersey display High Risk. Other states display Unknown until a reviewed
  source is supplied.
- Acceptance: Risk labels are dated and visible with the property assessment.
  No numeric risk label implies a lender decision or legal guarantee.

### REQ-003: Rehab calculation

- Behavior: `base rehab = square footage * rehab rate`; `contingency = base
  rehab * contingency percent`; `total rehab = base rehab + contingency`.
- Acceptance: Zero, negative, and unknown required inputs produce unavailable
  or invalid results. No negative square footage or rehabilitation rate is
  accepted.

### REQ-004: Value-add outputs

- Behavior: `all-in cost = purchase price + total rehab`; `equity capture =
  ARV - all-in cost`; `refi loan = ARV * refinance LTV`; `cash out = refi loan -
  all-in cost`.
- Acceptance: Unknown ARV produces unavailable ARV-dependent outputs. Explicit
  zero ARV is retained and warnings are shown. Positive and negative equity
  produce exact testable values. Refinance LTV is retained in saved assessments.

### REQ-005: Saved-assessment comparison

- Behavior: Select saved assessments and choose a ranking metric.
- Acceptance: The comparison is read-only; source assessments are not mutated.
  Properties missing the selected metric remain visible as Unknown. Missing
  properties are excluded from ranking and never display zero or Pass. Explicit
  zero income and expenses are known values, not missing fields.

## Non-Functional Requirements

### NFR-001: Transparency

- Behavior: Show formula inputs, units, assumptions, source date, and warnings.
- Acceptance: The UI distinguishes Unknown, Explicit Zero, and unavailable
  calculated metrics.

### NFR-002: Compatibility

- Behavior: Preserve existing DealProfile pages and legacy verdict behavior.
- Acceptance: Existing frontend and backend suites pass without changing
  historical formula results. Saving and loading restores verdict inputs,
  expenses, outputs, and nested market assumptions.

## Errors, Data, and State

Malformed saved assessments remain outside comparison. Duplicate IDs are not
compared twice. Vacancy, ARV, rehab, and market assumptions remain reversible
draft values until the investor saves or records a decision.

## Financial Constraints

- Units: USD, square feet, percentage.
- Vacancy: percentage of gross rent and other income using existing Phase 1
  calculation behavior.
- Rehab, ARV, all-in cost, and equity capture use USD.
- Outputs are estimates for decision support, not verified market facts or
  investment guarantees.

## Testing and Validation

- 5% and 8% vacancy defaults and explicit override preservation.
- Unknown and explicit zero ARV.
- Light, medium, and heavy rehab examples.
- Positive and negative equity capture.
- Invalid square footage, contingency, and LTV.
- Saved assessment comparison with complete, unknown, malformed, and duplicate
  records.
- Run `pytest tests/`.
- Run `cd backend && pytest tests/` if persistence/API contracts change.

## Amendment A1 (2026-12-24, Approved)

### Why

The original architecture line targets `rental_platform/pages/`, a UI that no
longer exists. `frontend/` (Vue) is the only UI and the FastAPI backend is the
only path to calculations. A1 keeps every approved formula and default and
changes only where the behavior is delivered, plus the decisions the original
text left open. `[Evidence]` The calculation services already exist:
`market_service.py`, `rehab_service.py`, `brrrr_service.py`,
`comparison_service.py`. `[Evidence]` The API already accepts `state`,
`market_phase`, and `vacancy_is_override`; it has no rehab, ARV, refinance LTV,
risk label, or comparison surface, and the Vue app has none of them either.

### Decisions (owner-approved choices are marked)

| ID | Decision | Alternatives considered | Source |
| --- | --- | --- | --- |
| D-A1-1 | Rehab level, rate, contingency, ARV, and refinance LTV are unknown until the user saves them. The UI may suggest Light, its preset rate, and 15% contingency; ARV and refinance LTV have no suggestion. The domain defaults (ARV 350,000, Light, 15%) are never echoed as confirmed values, the same pattern as Phase 1 financing (D-1). | Keep defaults as real values (rejected: contradicts "never silently replace unknown values"). | Owner choice, 2026-12-24 |
| D-A1-2 | A new **Value-add** step sits after Financing and before Analysis. Market phase and state stay on the Property step and gain a visible risk label. | Fold into Property and Financing (rejected by owner). | Owner choice |
| D-A1-3 | Rehab level suggests a dated preset rate (None 0, Light 20, Medium 37.5, Heavy 65 USD per square foot). The user may enter a custom rate; the saved rate is the one calculated. | Presets only (rejected: north-star requires adjustable assumptions). | Owner choice |
| D-A1-4 | Comparison reads the current computed results of 2 to 6 saved evaluations through a read-only API and a Compare view. | Compare latest immutable snapshots (rejected: evaluations with no saved analysis could not be compared). | Owner choice |
| D-A1-5 | The Value-add step is optional. It never makes an evaluation incomplete, never changes the verdict, criteria, or decision gating, and its absence only makes value-add outputs unavailable. | Required step (rejected: it would make every existing buy-and-hold evaluation incomplete and break NFR-002). | Owner-confirmed 2026-12-24 |
| D-A1-6 | State risk labels stay as written in REQ-002 (labels, not numeric scores; dated; Unknown for other states). Hyper-Supply and Recession keep the approved 8% vacancy default and apply only when vacancy is not an explicit override. This satisfies the north-star instruction to review the original fixed scores and automatic adjustments before adopting them: they are adopted as visible, dated, overridable assumptions, not as facts. | Original feature text of 8% to 10% (rejected: REQ-001 already fixes 8%). | Existing approved REQ-001, REQ-002 |

### REQ-006: Delivery architecture

- Behavior: Calculations stay in `rental_platform/services/` with no
  framework imports. The backend exposes them through the evaluation API. The
  Vue app renders them. `rental_platform/pages/` is not used.
- Acceptance: No new UI outside `frontend/`. No calculation is duplicated in
  TypeScript. The OpenAPI schema and `frontend/src/api/schema.d.ts` match.

### REQ-007: Market and risk display

- Behavior: Evaluation results include the resolved market assumptions: market
  phase, state, risk label, label date, label source, vacancy percent, and
  whether vacancy is an explicit override. The Property step shows the risk
  label with its date and a note that it is an assumption, not a legal fact or
  lender decision. The Income step keeps the vacancy field; a user edit is an
  explicit override.
- Acceptance: Texas, Indiana, Alabama show Low Risk; California, New Jersey
  show High Risk; any other state, or no state, shows Unknown. Changing market
  phase changes vacancy only while it is not an explicit override, in both the
  saved result and the displayed value. Clearing an override restores the
  phase default.

### REQ-008: Value-add inputs and outputs

- Behavior: The API accepts `value_add` inputs: `rehab_level` (None, Light,
  Medium, Heavy), `rehab_rate_per_sqft`, `contingency_pct` (0 to 100), `arv`,
  `refinance_ltv_pct` (0 to 100). Results include `value_add` with status
  available, partial, or unavailable and: base rehab, contingency, total rehab,
  all-in cost, equity capture, refinance loan, cash out, total capital needed,
  warnings, and a list of missing inputs. REQ-003 and REQ-004 formulas apply
  unchanged. Total capital needed is down payment plus closing costs plus total
  rehab for a financed purchase, and purchase price plus closing costs plus
  total rehab for a cash purchase.
- Acceptance: Light example, 1,500 sq ft, $200,000 price, $20 per sq ft, 10%
  contingency: total rehab $33,000, all-in cost $233,000; with ARV $250,000,
  equity capture $17,000. Heavy example, 2,000 sq ft, $150,000 price, $70 per
  sq ft, 15% contingency: total rehab $161,000, all-in cost $311,000; with ARV
  $300,000, equity capture -$11,000. Each output reads unavailable, never
  zero, when any of its own inputs is unknown. Level None with a saved rate of
  zero is an explicit zero rehab, not unknown. Missing square footage makes
  rehab unavailable and names the field. ARV and refinance LTV are unknown
  until saved; an explicit zero ARV is kept and produces a warning. A warning
  appears when both rent-ready repairs (Property step) and rehab are above
  zero, because the two inputs may overlap. Saving value-add inputs bumps the
  evaluation revision only when a stored value changes.

### REQ-009: Value-add step in the Vue app

- Behavior: The step shows the level selector with its suggested rate, a
  custom-rate field, contingency, ARV, refinance LTV, the formula outputs with
  units, and a bar chart of all-in cost versus ARV (trapped versus captured
  equity). Unavailable outputs show the unavailable state and the missing field
  names. The step is read-only for archived evaluations like the other steps.
- Acceptance: The chart is not drawn when ARV or all-in cost is unavailable.
  Chart values equal the API values. The step meets the same keyboard and axe
  checks as the existing steps. Existing evaluations open unchanged and
  complete evaluations stay complete (D-A1-5).

### REQ-010: Comparison

- Behavior: `GET /api/v1/evaluations/compare?ids=...&metric=...` accepts 2 to 6
  unique evaluation ids owned by the caller and a metric from All-In Cost,
  Equity Capture, Monthly Cash Flow, Cap Rate, DSCR. It returns one row per
  evaluation with every metric, the selected metric's rank, and an
  `excluded` list. It never writes and never bumps a revision. The Compare view
  lets the user pick evaluations and the metric.
- Acceptance: Direction follows the existing comparison rules (All-In Cost
  ascending; the others descending). A row missing the selected metric is shown
  as Unknown, has no rank, and sorts after ranked rows; it never shows zero or
  Pass. Explicit zero income and expenses are known values. Duplicate ids are
  compared once. An id the caller does not own or that does not exist is
  excluded with reason `not_found` and reveals nothing else. Fewer than 2 or
  more than 6 unique ids return a validation error.

### Amendment A1 constraints

- No schema migration: value-add inputs persist in the existing evaluation
  JSON, like Phase 1 criteria. Alembic head stays `0001_initial_schema`.
  `[Assumption]` to be verified by the plan's first task.
- Existing snapshots stay immutable and reopen unchanged. New snapshots may
  carry additive `value_add` and `market` keys; readers must tolerate their
  absence.
- No verdict, criteria, benchmark, or default formula changes. New outputs
  raise `ENGINE_VERSION` to `2026.12.4`.
- Estimates only: outputs are decision support, not guarantees or advice.

### Amendment A1 testing

- Both light and heavy examples above, custom rate, level None, missing square
  footage, explicit zero ARV, negative equity.
- Vacancy default, override, clear-override, and phase switching through the API.
- Compare: ranking directions, unknown metrics, duplicates, foreign ids, bounds.
- Legacy evaluations reopen; completeness and revisions do not change.
- Vue unit tests for the step and chart states; e2e specs are written but run
  by the owner when local servers can be stopped (as in Phase 1).

**Confidence:** High. The formulas and examples are approved and tested in
the calculation layer. D-A1-5 (optional step) and the total-capital-needed
definition were owner-confirmed on 2026-12-24.

**Open questions:** none. The owner confirmed D-A1-5, the cash total capital
needed definition, and archived evaluations in comparison on 2026-12-24.

## Amendment A2 (2026-12-24): scoped zero defaults and polish

Owner request 2026-12-24: blank optional inputs should default to 0. The owner
chose the scoped option: only optional dollar and percent fields default to 0;
price, square footage and ARV stay unknown until entered. This narrows
decision D-A1-1 ("unconfirmed until saved") for the fields listed in REQ-011
only. Every other field keeps D-A1-1.

### Requirements

- REQ-011 (scoped zero): when a save touches a group, each optional dollar field
  in that group that is still unset is stored as an explicit 0.
  - Expenses group, itemized mode: all seven itemized fields (taxes, insurance,
    HOA, management, maintenance reserve, owner-paid utilities, other).
  - Property group: `rent_ready_repairs`.
  - Income group: `monthly_other_income` (already 0 by default; stays 0).
  - Never zero-filled: purchase price, square footage, ARV, rent, financing
    figures (interest rate, term, closing costs, loan values), and every
    value-add field.
  - A zero-filled value is a real saved value: it counts as known, shows as 0 in
    the form, and can be edited later. A user who never opens the group is not
    affected.
- REQ-012 (property defaults unconfirmed, new evaluations only): for an
  evaluation created after this amendment, `sq_ft`, `year_built` and
  `market_phase` count as missing until a save sets them explicitly. Existing
  evaluations keep current completeness and revisions (no legacy change).
- REQ-013 (compare hardening): a saved evaluation that cannot be read returns an
  Unknown row (no metrics, no rank), never a 500. Compare no longer imports a
  private constant.
- REQ-014 (read safety): read-only calls never create the local user row.
- REQ-015 (docs and tests): fix stale plan index lines; make the
  `test_failed_start_reports_log_and_removes_pid` root test independent of port
  5173.

### Amendment A2 constraints

- No schema migration. No formula, benchmark or verdict change. `ENGINE_VERSION`
  stays `2026.12.4` because no calculation output changes for existing inputs.
- Snapshots and legacy evaluations reopen unchanged.

### Amendment A2 testing

Zero-fill per group and per excluded field; explicit values never overwritten;
legacy evaluation completeness unchanged; new evaluation property-default
missing rules; malformed saved evaluation in Compare; read call does not create
a user; root test passes with :5173 occupied.

**Confidence:** Medium-high. The risk is REQ-012's marker for new evaluations.
**Open questions:** none; owner chose scoped zero on 2026-12-24.
