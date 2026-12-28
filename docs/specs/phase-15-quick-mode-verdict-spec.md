# Phase 15 Quick Mode 60-Second Verdict Specification

## Status

Draft, revised after review (2026-12-27), awaiting re-review. Not approved; no code starts until the owner or the reviewer approves this spec and its plan.
It implements owner answer C20 (2026-12-25) of `docs/plans/2026-12-25-platform-roadmap.md` and the Quick mode parts of
`docs/specs/platform/goals-and-build-spec.md` (M25.4) and `docs/specs/platform/ux-routes-flows-spec.md` (5.2 and 5.3).
This is a behavior change (a new screen and a new read-only API call). It adds no dependency, no migration and no
stored data.

## Problem and Goals

Today the only way to a verdict is the Full wizard: create an evaluation, then fill Property, Income, Expenses and
Financing before Analysis shows a verdict [Evidence: `EvaluateNewView.vue` routes to `/app/deals/:id/property`;
`evaluation_service.build_new_profile` starts with no price, no rent and no expenses]. An investor who only wants a
first read of a listing has no fast path.

Goals:

- A Quick screen where about five inputs give a verdict in about 60 seconds.
- The values the user did not enter (vacancy, closing costs, rate, term, rent-ready repairs) are filled with
  visible, editable defaults tagged "Suggested" (owner answer C20).
- The verdict is labeled as based on assumptions, so it is never read as a confirmed result.
- Each default has its own requirement ID (C20), and no existing output changes.

## Scope

### In scope

- Long-term rental (`ltr`) only.
- A Quick screen at a new route under `/app/deals/`, a Quick or Full choice on New analysis, and a stateless backend
  call that returns the same verdict block the engine already computes.
- A "Go deeper" action that creates an evaluation from the typed values and opens the Full wizard.
- A backend defaults table with one entry per default and its requirement ID.

### Out of scope

- Quick mode for Flip, Wholesale, short-term rental, BRRRR and multifamily (later specs; the registry in
  `strategies.py` keeps the hook).
- Listing URL paste, address geocoding, provider lookups and market-phase vacancy (provider and platform work;
  not local-first).
- The MCP tool `deals_analyze_property` and a public calculator (platform P-MCP and P6; excluded).
- Saving a Quick result as a snapshot or a decision. Pursue and Pass stay in the Full wizard.
- Changing any default or benchmark the engine uses today.
- A remembered per-user Quick or Full preference (needs stored settings; later).
- New dependencies, migrations and any change to stored rows.

## Users and Scenarios

- **Investor with a listing:** enters price, monthly rent, monthly expenses and cash or financed with a down payment.
  Sees a verdict with the five assumptions listed and tagged Suggested within one screen.
- **Investor who disagrees with a default:** edits a suggested rate. The tag changes to "Edited" and the verdict
  updates.
- **Investor who likes the deal:** clicks "Go deeper". An evaluation is created, typed values carry over, suggested
  values go back to unconfirmed, and the wizard opens at the first incomplete step.
- **Screen reader user:** hears that the verdict is an estimate based on assumptions and which values are suggestions.

## Assumptions and Decisions

| ID | Decision | Reason |
| --- | --- | --- |
| D1 | Quick mode is stateless. The screen calls a read-only `POST /api/v1/evaluations/quick-analyze`; nothing is stored until "Go deeper". | Matches the platform spec ("stateless; nothing saved") and avoids filling History with throwaway rows. |
| D2 | Route is `/app/deals/quick` (no `:id`), name `deal-quick`, registered before the `:id` routes. The platform spec's `/app/deals/:id/quick` is not used. | [Assumption] With D1 there is no id yet. Platform routing for `:id/quick` needs the saved-Quick design, which is deferred. |
| D3 | New analysis gets a Quick or Full choice (Quick is a link to the Quick screen; Full is today's form). The default is Full, unchanged. | [Assumption] Platform says Quick is the default for first-time users; there is no stored per-user flag locally, and changing the default changes today's flow. The owner can overturn. |
| D4 | Defaults live in one backend module, `app/services/quick_defaults.py`, as a tuple of records (key, value, unit, REQ id, label). They are not read from evaluation JSON. | [Assumption] The roadmap allows "code or existing evaluation JSON". Code is typed, tested and has one owner; JSON adds a loader and a path to get wrong. |
| D5 | The five defaults and values are: vacancy 5 percent (REQ-1604), closing costs 3 percent (REQ-1605), interest rate 7.5 percent (REQ-1606), term 30 years (REQ-1607), rent-ready repairs $0 (REQ-1608). | They equal the platform spec values and the existing domain defaults (`CapitalMarketsDetails`: 7.5, 30, 3; vacancy 5). [Assumption] They stay market guesses until the owner reviews them; the screen labels them as such. |
| D6 | The user must give price, monthly rent, expenses (monthly total) and cash or financed; if financed, a down payment. Other defaults the engine has (for example the 75 percent LTV) are not applied: financed Quick uses the down payment. | Matches platform M25.4 required-from-user list. Avoids a hidden sixth assumption. |
| D7 | The Quick result reuses the one verdict engine (`build_assessment` and `evaluate_assessment` in `verdict_service.py`) and the same output keys as `compute_ltr_results`, through a new `compute_quick_results` in `app/services/quick_service.py`. `compute_ltr_results` and `evaluate_deal_assessment` are not edited. No second formula path. Money and percents are computed only in the backend (ADR-6). | `compute_ltr_results` gates the verdict on the property step (address, state, sq ft, year built, market phase), so five inputs could never leave `investigate` [Evidence: `get_missing_fields_for_step("property")` and `evaluate_deal_assessment`]. Platform M25.4 makes those fields optional in Quick mode. The inner `evaluate_assessment` has no such gate and is the same engine. |
| D8 | The request states `mode` and `use_suggestions` explicitly and the server never infers either. The web Quick screen sends `QUICK` and `true`. With `false`, unfilled defaults stay unknown and appear in `missing_fields`. | Platform M25.4 rule; keeps unknown distinct from a default. |
| D9 | The verdict labels are the engine's existing statuses; the screen adds a fixed tag "Quick estimate, based on assumptions" and a list of the suggested values used. The status text is never changed. | Keeps the existing verdict contract. Label is UI copy, not a new status. |
| D10 | Debounce 400 ms after the last keystroke before calling the API (platform UX 5.3). | [Assumption] Value from the platform spec; unmeasured locally. |
| D11 | The result block returns `mode: "QUICK"`, `scope: "QUICK"` and `assumptions[]` with `source: "suggestion"` or `"user"`. | Platform M25.4 (`scope: QUICK`). Lets the UI tag without re-deriving. |
| D12 | Deviation from platform M25.4: the request carries `mode` (platform field) but only `QUICK` is accepted; `FULL` returns 422 `mode_not_supported`. Full evaluations keep using create and update. | The local endpoint is stateless and has no saved-Full path. Keeping the field and the explicit-value rule lets a later hosted or MCP caller use the same schema. [Assumption] The owner accepts the one-value enum. |
| D13 | Unknown is represented by a quick-only profile builder, `build_quick_profile(inputs, use_suggestions)` in `quick_service.py` (the mechanism section below). `build_new_profile` and `apply_inputs` are not edited. | The domain dataclasses pre-fill vacancy 5.0, closing costs 3, rate 7.5 and term 30 (`domain.py` lines 83, 111, 144 and the capital markets defaults). Unknown must be explicit, and REQ-1612 forbids changing the shared builders. |
| D14 | The quick-only gate: Quick `missing_fields` and the verdict depend only on the engine's own list plus the financing items below. Property-step fields (address, state, sq ft, year built, market phase) are returned in `deferred_fields`, never in `missing_fields`. | Platform M25.4 makes them optional in Quick mode. |
| D15 | Go deeper atomicity: create, then update, with retry and a compensating archive (REQ-1611). There is no delete route today; archive is the existing compensating action [Evidence: `evaluations.py` routes]. | One new endpoint would be a second write path and a scope increase. |

## Unknown Versus Default Mechanism

Evidence from the code, then the rule the builder follows.

| Value | How the engine reads "unknown" today | Quick builder rule |
| --- | --- | --- |
| Closing costs, rate, term | `build_assessment` passes `closing_costs`, `annual_interest_rate_pct` and `term_years` only when `closing_costs_explicit`, `interest_rate_explicit` or `term_years_explicit` is true, else `None` [Evidence: `verdict_service.py` lines 597 to 599]. The dataclass values (3, 7.5, 30) are then ignored. | A new profile has the three flags false (unknown). A user value sets the value and the flag true, as `apply_inputs` does. A suggestion sets the value and the flag true on the in-memory copy only, and the item is listed in `assumptions[]` with `source: "suggestion"`. With `use_suggestions=false` and no user value the flag stays false and the item is in `missing_fields`. Source is `user` when the request carried the field, else `suggestion`. |
| Vacancy | No explicit flag. `build_assessment` passes `verdict_inputs.vacancy_pct`, and `evaluate_assessment` lists `vacancy_pct` as missing only when it is `None` [Evidence]. `vacancy_is_override` marks a user value. | The builder sets `verdict_inputs.vacancy_pct = None` and `vacancy_is_override = False` before applying inputs. A user value sets the value and the override through the same helper `apply_inputs` uses (`set_vacancy_override`). A suggestion sets the value only, with the override left false. Source is `user` exactly when `vacancy_is_override` is true on the finished profile. [Assumption] `refresh_deal_calculations` and `apply_market_assumptions` do not refill a `None` vacancy; the first backend test pins this, and if it fails the builder re-blanks after refresh and the plan records it. |
| Rent-ready repairs | `rent_ready_repairs` is `None` until saved; `None` is missing in the property step [Evidence]. | `None` when unknown. A suggestion is 0.0 with `source: "suggestion"`; a typed 0 is `source: "user"`. The request distinguishes the two by field presence (`model_fields_set`). |
| Price, rent, expenses | `None` until entered [Evidence: `build_new_profile`]. | Required (D6); never defaulted. |

How REQ-1612 holds: `build_quick_profile` starts from `build_new_profile("", "")` unchanged, then applies the typed request through `apply_inputs` unchanged for the fields it already handles (price, rent, expenses mode and total, financing mode and down payment, and the user-supplied overrides). It then applies only Quick work: the vacancy blank, suggestion fill and the source map. Nothing is added to `evaluation_service.py` except imports in the new module. The Quick suggestion flags exist only on the throwaway copy, which is never stored.

## Functional Requirements

### REQ-1601: Quick or Full choice on New analysis

- Behavior: New analysis shows a Quick option linking to the Quick screen (D2, D3). The existing form, fields, test ids
  and Full flow are unchanged.
- Acceptance criteria:
  - The Quick link is keyboard reachable and named "Quick verdict (about 1 minute)".
  - The existing New analysis unit and e2e behavior is unchanged when the link is not used.

### REQ-1602: Quick screen and minimal inputs

- Behavior: `/app/deals/quick` shows inputs for purchase price, monthly rent, monthly expenses (total), cash or
  financed, and a down payment when financed (D6). Address and name are optional. Results show on the same screen.
- Acceptance criteria:
  - The route is under `/app/*`, has `meta.section = 'deals'` and title "Quick verdict", and is not shadowed by
    `/app/deals/:id/:step`.
  - Fewer than the required inputs shows ghost tiles reading "Unknown" and a list of what to add; no value shows 0
    for an input not entered.
  - Money inputs follow the existing money input behavior (negative values rejected, as in the Full wizard).

### REQ-1603: Stateless quick-analyze endpoint

- Behavior: `POST /api/v1/evaluations/quick-analyze` accepts the inputs of REQ-1602, `strategy` (only `ltr`) and
  `use_suggestions`, and returns the `ResponseEnvelope` with the LTR results block, `scope`, and `assumptions[]` (D11).
  It stores nothing and writes no activity.
- Acceptance criteria:
  - Same auth dependency as the other evaluation routes; a request without it is rejected as for those routes.
  - A strategy other than `ltr` returns 422 `strategy_not_available` with the strategy named, like create.
  - Unknown fields are rejected (strict schema, as `EvaluationInputs`).
  - After the call, the `deals` table row count and snapshot count are unchanged (test).
  - `use_suggestions` is required and boolean; it is never inferred (D8).
  - Test: build a wizard profile through `build_new_profile` and `apply_inputs` with the same typed values plus the
    five defaults as explicit values and the property step completed. `outputs`, `output_states`, `criteria_results`
    and `financing` equal `compute_quick_results` for the Quick request, and `verdict` is equal too.
  - Test: the request with only the five user-required inputs and `use_suggestions=true` returns `complete: true`,
    a verdict status other than `investigate` caused by missing inputs, and `deferred_fields` listing the property
    step fields (platform acceptance line, adapted to the repo's `investigate` status).

#### Request and response contract (REQ-1603)

Request body (strict; unknown fields rejected):

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `mode` | literal `"QUICK"` | yes | Platform field; `FULL` returns 422 `mode_not_supported` (D12). |
| `strategy` | literal `"ltr"` | yes | Other strategies: 422 `strategy_not_available`. |
| `use_suggestions` | bool | yes | Never inferred (D8). |
| `purchase_price` | Money, greater than 0 | yes | `Money` is the existing schema type (negative rejected). |
| `monthly_rent` | Money | yes | Explicit 0 accepted. |
| `monthly_expenses` | Money | yes | Maps to `expenses: {mode: "monthly_total", total_amount}`. |
| `purchase_mode` | `"cash"` or `"financed"` | yes | Maps to `financing.purchase_mode`. |
| `down_payment` | Money | yes when `financed`; rejected (422) when `cash` | Maps to `financing: {mode: "Down Payment $", down_payment}`. |
| `vacancy_pct`, `closing_costs_pct`, `interest_rate_pct`, `term_years`, `rent_ready_repairs` | existing `Pct`, `IntPct`, `Pct`, int 1 to 100, `Money` | no | The five overrides. Presence (not value) marks a user value; an explicit 0 is kept. Rate and term are rejected (422) when `cash`. |
| `name`, `address` | string | no | Echoed only; not stored. |

Response: the `ResponseEnvelope` with `data` containing:

| Field | Type | Notes |
| --- | --- | --- |
| `mode` | `"QUICK"` | Echo. |
| `scope` | `"QUICK"` | D11. |
| `use_suggestions` | bool | Echo. |
| `complete` | bool | True when `missing_fields` is empty. |
| `missing_fields` | string[] | Quick-relevant only (D14). |
| `deferred_fields` | string[] | Property-step fields not needed for Quick. |
| `verdict` | `{status, reasons}` | Engine statuses unchanged. |
| `outputs`, `output_states`, `criteria`, `criteria_results`, `financing` | as `compute_ltr_results` | Same keys and null rules. |
| `assumptions` | array | Items `{key, label, value, unit, source, req}` (see Errors, Data, and State). |
| `engine_version` | string | As today. |

### REQ-1604: Default vacancy 5 percent

- Behavior: with `use_suggestions=true` and vacancy not given, vacancy is 5 percent and is listed in `assumptions[]`.
- Acceptance criteria:
  - The value comes from `quick_defaults` (D4), not a literal in the route.
  - An explicit vacancy of 0 is kept as 0 (a user value, `source: "user"`, not replaced), and an omitted vacancy with
    `use_suggestions=false` is unknown (`vacancy_pct` is `None` in the quick profile) and appears in `missing_fields`.
  - Source is decided by the mechanism above: `vacancy_is_override` for vacancy.

### REQ-1605: Default closing costs 3 percent

- Behavior: closing costs percent defaults to 3 for financed or cash purchases when not given.
- Acceptance criteria: as REQ-1604, with source decided by `closing_costs_explicit` (explicit 0 kept, flag false and the item in `missing_fields` as `closing_costs` when suggestions are off).

### REQ-1606: Default interest rate 7.5 percent

- Behavior: for financed purchases the rate defaults to 7.5 percent when not given. For cash it is not applied or listed.
- Acceptance criteria: as REQ-1604, with source decided by `interest_rate_explicit` (missing as `annual_interest_rate_pct` when suggestions are off); a cash request has no rate entry in `assumptions[]`.

### REQ-1607: Default term 30 years

- Behavior: for financed purchases the term defaults to 30 years when not given. For cash it is not applied or listed.
- Acceptance criteria: as REQ-1606, with source decided by `term_years_explicit` (missing as `term_years` when suggestions are off).

### REQ-1608: Default rent-ready repairs $0

- Behavior: rent-ready repairs default to $0.00 when not given. This is a suggestion; it is listed in `assumptions[]`
  and tagged Suggested, and it is distinct from an explicit 0 the user typed.
- Acceptance criteria: as REQ-1604; the result marks `source: "suggestion"` for the default and `source: "user"` for
  a typed 0.

### REQ-1609: Suggested values are visible and editable

- Behavior: below the inputs, an "Assumptions" list (open by default, collapsible) shows each applied default with its
  value, unit and a "Suggested" tag, each in an editable field. Editing a value sends it as a user value and the tag
  becomes "Edited". "Reset to suggested" restores it.
- Acceptance criteria:
  - Every applied default shows the tag as text, not by color alone (WCAG 1.4.1).
  - Each field has a visible label and the tag is part of its accessible description.
  - The list shows 5 entries for a financed request and 3 for a cash request (vacancy, closing costs, repairs).
  - The suggestion is a real displayed value in the field, not a placeholder.

### REQ-1610: Verdict labeled as assumption-based

- Behavior: whenever at least one applied value has `source: "suggestion"`, the verdict area shows the fixed tag
  "Quick estimate, based on assumptions" next to the verdict and a sentence "Estimate for decision support, not
  advice." The count of suggested values is shown.
- Acceptance criteria:
  - The tag is text in the same region as the verdict and is announced by screen readers via `aria-live="polite"` on
    result updates.
  - When all five values are user-edited, the tag reads "Quick estimate" and the assumption count is 0.
  - The engine status strings are not altered.

### REQ-1611: Go deeper

- Behavior: "Go deeper" creates an evaluation (`POST /api/v1/evaluations`), saves the typed inputs with the existing
  update call (`PUT /api/v1/evaluations/{id}`), and opens the Full wizard at the first incomplete step. Values that
  were suggestions are not saved as user values, so the Full checklist still applies. The first incomplete step is
  read from the update response `results.missing_fields_by_step` [Evidence: `_detail` returns `results`], in the order
  property, income, financing, expenses (the keys of `_MISSING_STEPS`); if none is incomplete the wizard opens at
  Analysis. Order of effects: (1) create, keep the returned id in component state; (2) update with that id; (3) route.
- Acceptance criteria:
  - The created evaluation has the typed price, rent, expenses and financing choice.
  - Suggested values are not stored as user-entered (the profile reads them as unconfirmed, as for a new evaluation;
    test through the API).
  - Edited values are saved as user values.
  - Failed create: an error shows, the Quick inputs stay, and nothing was written.
  - Failed update after a successful create: the error shows with Retry and Cancel. Retry repeats only the update with
    the kept id (no second create). Cancel archives the created evaluation (`POST /{id}/archive`, the existing
    compensating action, since no delete route exists) and keeps the Quick inputs.
  - If the archive also fails, the empty evaluation stays active and visible in Deals under the name
    "Quick analysis" (the default `name`), with an error telling the user it exists. It is never hidden. This residual
    case is accepted, not prevented [Assumption].
  - Unit tests with a mocked client cover create fails, update fails then retry succeeds, and update fails then Cancel
    archives.

### REQ-1612: Existing outputs unchanged (C20)

- Behavior: Quick mode adds no default to the Full wizard, to stored profiles, to snapshots, or to existing calls.
- Acceptance criteria:
  - The existing backend and calc suites pass unchanged, including `backend/tests/test_evaluation_service.py`,
    `backend/tests/test_evaluations_api.py` and `backend/tests/test_evaluation_scoped_zero.py`. The plan adds a new
    test file, `backend/tests/test_quick_regression.py`, that fixes the `compute_ltr_results` output for one named
    complete profile and one named empty profile as literal expected dicts captured from `main` before any change,
    and asserts equality after the build.
  - `evaluation_service.py`, `verdict_service.py` and `domain.py` have no diff (checked with `git diff --stat` against
    `main` in review); Quick lives only in `quick_service.py`, `quick_defaults.py` and the new route.
  - Quick defaults are applied only inside the quick-analyze path.

### REQ-1613: Unknown stays distinct from zero

- Behavior: a KPI that depends on a missing user input stays unknown (null) with its state; the Quick path never
  turns a missing price, rent or expense into 0 to reach a verdict.
- Acceptance criteria:
  - Read from code now [Evidence]: `compute_ltr_results` returns `financing` values as `None` when the price is not
    above 0 (`has_price`), and `evaluate_deal_assessment` returns the status `investigate` (not `incomplete`) with
    `missing_fields` including `purchase_price` and reason "Missing or invalid inputs: ..." for LTR. The platform
    word `incomplete` therefore maps to `complete: false` plus status `investigate` in this repo; the spec uses the
    repo's status strings (D9).
  - Test: with price missing, `financing` values and `outputs` that depend on price are `None`, `complete` is false,
    `missing_fields` contains `purchase_price`, and the status is `investigate`.
  - With suggestions on, `complete` is false only when a user-required input (D6) is missing.
  - An explicit 0 rent is accepted and the existing explicit-zero warning behavior applies.

## Non-Functional Requirements

### NFR-1601: No new dependency, migration or stored data

- Behavior: no package, Alembic migration, table, column or stored row change.
- Acceptance criteria: `package.json`, `package-lock.json` and `backend/alembic/` are unchanged.

### NFR-1602: No client-side money math

- Behavior: the frontend sends typed values and renders returned values (ADR-6). The "% of rent" helper from the
  platform spec is not included.
- Acceptance criteria: a grep test or review shows no arithmetic on money in the Quick view.

### NFR-1603: Responsiveness and accessibility

- Behavior: results update 400 ms after the last keystroke (D10); the old values stay, dimmed, until the answer. The
  screen follows the Phase 10 tokens and Phase 13 target size and 320px rules.
- Acceptance criteria:
  - No page-level horizontal scroll at 320px; targets at least `--target-min`.
  - Build gate (static and unit): a unit test asserts every Quick input has a label, each assumption tag is text in
    the field's `aria-describedby`, the results region has `aria-live="polite"`, and the Quick view CSS uses
    `--target-min` for interactive targets and has no fixed width above 320px.
  - Owner-run acceptance check, outside the build gate: an axe run on the Quick screen with no violation. It needs the
    isolated e2e, which runs only if the owner approves; until then the item stays "pending acceptance".
  - Latency target for the endpoint is [Assumption] 300 ms locally; measured in the plan, not gated.

### NFR-1604: Estimate wording

- Behavior: all Quick copy treats results as estimates (AGENTS.md); no "guaranteed" language.
- Acceptance criteria: the disclaimer sentence of REQ-1610 appears on the screen.

## Errors, Data, and State

- Validation errors: 422 with per-field `detail` as the existing evaluation routes; the screen shows field errors under
  the field.
- Network failure: the previous results stay, dimmed, with an error message and a Retry button; nothing is lost.
- Engine failure for a profile (unexpected): 500 as today; the screen shows a generic error.
- State: Quick inputs live in component state only. A reload clears them (no storage). Navigating to the wizard goes
  through REQ-1611.
- Data: `quick_defaults` records have key, value, unit, requirement ID and label (keys: `vacancy_pct`, `closing_costs_pct`, `interest_rate_pct`, `term_years`, `rent_ready_repairs`). Response `assumptions[]` items have
  `key`, `label`, `value`, `unit`, `source`, `req`.

## Financial Constraints

- Formulas: unchanged. Quick calls the existing engine (cash flow, cash-on-cash, cap rate, DSCR as computed by
  `compute_ltr_results`). No formula is added or changed.
- Units and periods: expenses entered as a monthly total (maps to the existing `monthly_total` expense mode);
  rent is monthly; rate and vacancy are percents; term is years.
- Defaults and benchmarks: the five defaults in D5. Criteria targets (cash-flow target, DSCR target) stay the
  existing benchmarks and are shown as defaults by the existing criteria fields. [Assumption] Quick uses the
  default criteria; editing criteria is a Full wizard task.
- Estimate and disclaimer requirements: REQ-1610 and NFR-1604.

## Testing and Validation

- Backend (`cd backend && pytest tests/`): tests for the defaults table (value and requirement ID per default), each
  REQ-1604 to REQ-1608 with suggestions on, off and explicit 0, cash versus financed, strategy not available,
  `mode: FULL` rejected, no rows written, the vacancy-stays-`None` check, wizard equality (REQ-1603), the price
  missing case (REQ-1613), and `test_quick_regression.py` for REQ-1612.
- Frontend (from `frontend/`): `type-check`, `lint`, `test:unit`, `build`. Unit tests for the Quick view (ghost
  state, tags, edit and reset, label, Go deeper payload), the route and the New analysis link.
- No Playwright or `npm run test:e2e` run is part of this spec; the owner decides when to run the isolated e2e.
- Root `pytest tests/` passes unchanged.
- SDD gate: the pull request declares the behavior change with `docs/specs/phase-15-quick-mode-verdict-spec.md` and
  the plan path `docs/plans/2026-12-27-phase-15-quick-mode-verdict.md` (the plan creates it from the plan template);
  `scripts/sdd_gate.py` validates that both paths exist.

## Housekeeping (done with the plan, not by this edit)

- `docs/specs/README.md`: add an index entry "Phase 15 Quick mode 60-second verdict" with status and
  "(REQ-1601 to REQ-1613)" next to the Phase 13 entry. The plan lists this file in its file map.
- `docs/plans/2026-12-25-platform-roadmap.md`: add a Phase 15 row to the status notes and record requirement range 16xx
  (REQ-1601 to REQ-1613, NFR-1601 to NFR-1604) for owner answer C20; the roadmap has no Phase 15 row today
  [Evidence: grep for "Phase 15" finds nothing]. Phase 14 is not defined in this repo; the spec keeps the number the
  owner assigned [Assumption].
- `docs/plans/README.md`: add the plan entry.

## Risks and Open Questions

- Verdicts from five guessed values can mislead. Mitigation: REQ-1609 and REQ-1610 make the guesses visible and
  labeled; "Go deeper" returns them to unconfirmed.
- The default vacancy of 5 percent ignores market phase (provider-dependent). [Assumption] Acceptable for a local-first
  first version.
- D3: should Quick become the default for new users? Needs a stored preference; open for the owner.
- D2: the platform route shape `/app/deals/:id/quick` differs; a later saved-Quick spec may add it.
- D4: if the owner prefers defaults in evaluation JSON, REQ-1604 to REQ-1608 stay the same and only the source moves.
- Open: are Quick-mode criteria (cash-flow and DSCR targets) editable on the Quick screen? This spec says no.
- `compute_quick_results` repeats the output assembly of `compute_ltr_results`; drift is possible. Mitigation: the wizard-equality test in REQ-1603.
