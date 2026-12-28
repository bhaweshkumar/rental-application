# Phase 17 Manual Comps and ARV Range Specification

## Status

Draft, awaiting review. It builds on the Phase 5 enrichment spec (`phase-5-enrichment-arv-spec.md`, which
treats provider comparables as reference only), the Phase 8 Flip spec and the Phase 9 Wholesale spec (both
read the shared `value_add.arv`). Platform sources: `docs/specs/platform/goals-and-build-spec.md` (M25.1
`comps_service`, M25.4) and `docs/specs/platform/ux-routes-flows-spec.md` section 5.7 (Comps & ARV, route
`/app/deals/:id/comps`). No code starts until the owner approves this spec and its plan. This is a behavior
change: a new calculation, two API endpoints, a screen and stored data inside the evaluation record.

## Problem and Goals

ARV is a single typed number today (`value_add.arv`, step "Rehab and ARV"). Flip, Wholesale and the
maximum-allowable-offer rule all depend on it, yet the investor has nowhere to record the sales that justify
it, and no range or confidence [Evidence: `stepFields.ts` lines 86 to 102 and `evaluation_service.py` line 48
read `value_add.arv` as a plain input; the RentCast preview returns an estimate with no stored comps].

Goals:

- The investor enters sold comparables by hand, with signed dollar adjustments, and sees adjusted price and
  adjusted price per square foot for each.
- The backend computes an ARV suggestion (median of adjusted prices), a 25th to 75th percentile range and a
  confidence label.
- The suggestion is never applied silently. An explicit "Accept as ARV" step writes `value_add.arv`, with a
  provenance note that survives in saved snapshots.
- All money math stays in the backend (ADR-6). Unknown and explicit 0 stay distinct.

## Scope

### In scope

- A pure calculation module `backend/app/services/calc/comps_service.py` (framework-free).
- Comps stored in the evaluation JSON (`other_details["comps"]`); no new table, no migration (D1).
- Two endpoints under `/api/v1/evaluations/{id}/comps`, using `ResponseEnvelope`.
- A comps screen at `/app/deals/:id/comps`, reached from the "Rehab and ARV" step and the Flip and Wholesale
  steps by a link.
- The accept-ARV step, its provenance label and its history entry.

### Out of scope

- Provider comps (RentCast or any market-data adapter), radius search, sold-date filters pulled from a feed,
  and automatic comp selection. These are platform phase P-D3.
- Rent comps (the platform UX lists a rent tab; deferred to a later spec).
- Active and pending listings, a CMA PDF, photos, maps and map distance calculation.
- Percentage adjustments, adjustment templates and learned adjustments (D4).
- Any change to Flip, Wholesale, LTR calculations, the verdict, completeness or the decision gate.
- A new dependency, a migration, orgs, sharing, and the platform report and MCP tools (`market_get_comps`).

## Users and Scenarios

- **Flip investor:** enters four sold comps near a subject, adds a +$8,000 adjustment for a garage on one,
  reads "ARV suggestion $412,000, range $398,000 to $425,000, Medium confidence", clicks "Accept as ARV" and
  returns to the Flip step with ARV filled and labeled "From 4 manual comps".
- **Wholesaler:** enters three comps to defend an end-buyer price; adjusts one comp after reviewing it; the
  suggestion updates; ARV is untouched until accepted.
- **Cautious user with two comps:** sees "Add at least 3 comps for an ARV suggestion" and no number.
- **Screen reader and keyboard user:** adds, edits and removes comps in a table with labeled fields; results
  are announced in a live region.

## Assumptions and Decisions

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Comps live in `other_details["comps"]` of the evaluation JSON, not a new table. Shape: `{"items": [...], "accepted": {...} or absent}`. [Assumption] | Matches how `value_add`, `criteria` and `provider_sources` are stored, needs no migration, and one evaluation has at most 12 comps. Unverified: whether the owner wants comps queryable across deals later, which would need a table. Reversible by a later migration that reads the JSON. |
| D2 | A comp has: `address` (required text), `sale_price` (money, greater than 0), `sq_ft` (integer, greater than 0), `sold_date` (ISO date, not in the future), `distance_miles` (optional, 0 or more), `condition` (optional: `poor`, `fair`, `average`, `good`, `renovated`), `adjustments` (list of up to 8 `{label, amount}`, amount signed money, nonzero), `notes` (optional, 500 characters). | Fields listed in UX section 5.7. Adjustments as labeled signed dollars keeps the math auditable. |
| D3 | Maximum 12 comps per evaluation. [Assumption] | Keeps the JSON and the table small; appraisers use 3 to 6. The cap is a constant and can change. |
| D4 | Adjustments are signed dollar amounts only. [Assumption] | Percent adjustments add rounding and base-ambiguity rules; dollars are what an appraisal grid shows. Add percent later if asked. |
| D5 | `adjusted_price = sale_price + sum(adjustment amounts)`; `adjusted_ppsf = adjusted_price / sq_ft`. If `adjusted_price` is 0 or less the comp is excluded from the ARV math and flagged `excluded: "non_positive_adjusted_price"`. | A negative or zero value is a data-entry error, not a sale. |
| D6 | ARV suggestion = median of adjusted prices of included comps. Low and high = 25th and 75th percentile by linear interpolation between closest ranks (the common "type 7" method). Needs at least 3 included comps, otherwise suggestion, low, high and confidence are all null ("Unknown", never 0). | Platform rule M25.4 and UX 5.7 name median and 25th to 75th. Fewer than 3 points make a percentile meaningless. |
| D7 | Confidence: `high` when at least 5 included comps and spread (high minus low) / suggestion is 0.10 or less; `medium` when at least 3 and spread is 0.20 or less; else `low`. [Assumption] | Simple, explainable thresholds. They are my estimate, not market-validated; they are constants shown in the UI help text so the owner can tune them. |
| D8 | The ARV is on adjusted sale price, not on price per square foot times the subject's size. Price per square foot is shown for information and sanity checking. | Avoids needing the subject's confirmed sq ft (it may be Unknown) and a second rounding path. |
| D9 | Accepting writes `value_add.arv` via the same input path as a typed ARV (`apply_inputs`), and records `comps.accepted = {arv, low, high, confidence, comp_count, accepted_at}`. Editing ARV by hand afterwards removes the label (as Phase 5 D-3). Accept is a distinct request from saving comps. | P3: never auto-applied. Reusing the existing path keeps Flip and Wholesale results unchanged in logic. |
| D10 | Saving comps replaces the whole list (`PUT`). Comps do not affect completeness, verdict or `missing_fields`. [Assumption] | ARV stays the required field; comps are evidence for it. Making comps required would change the decision gate, which is out of scope. |
| D11 | A saved analysis snapshot includes the comps block that was current, so history shows the evidence behind an accepted ARV. | Snapshots already copy inputs; this keeps the decision record whole. |
| D12 | Money uses `Decimal` rounded half up to cents in the backend; percentile and median are computed on `Decimal`. The frontend only formats values returned by the API. | ADR-6 and the AGENTS.md rule on explicit units. |
| D13 | The comps route is registered before `/app/deals/:id/:step` so `comps` is not read as a step name. | `router/index.ts` line 29 is a catch-all step route. |

## Functional Requirements

### REQ-1801: Comp calculation

- Behavior: `comps_service.calculate_comps(items)` is pure and returns, per comp, `adjusted_price`,
  `adjusted_ppsf` and `excluded` (D5), and for the set `arv_suggestion`, `range_low`, `range_high`,
  `confidence`, `included_count`, `spread_pct` (D6, D7).
- Acceptance criteria:
  - Adjustments sum with sign: price 400,000 with +8,000 and -3,000 gives adjusted 405,000.
  - Adjusted price per square foot is adjusted price over `sq_ft`, rounded half up to cents.
  - Median of an odd count is the middle value; of an even count the mean of the two middle values.
  - Percentiles match the type 7 method on a fixed table of test vectors (3, 4, 5 and 6 comps).
  - Fewer than 3 included comps returns null suggestion, range and confidence, with a reason string.
  - A comp whose adjusted price is 0 or less is excluded and does not count toward 3.
  - Confidence thresholds are tested at the boundaries 0.10 and 0.20 and at counts 2, 3, 4 and 5.
  - Order of comps does not change any result.

### REQ-1802: Comps API

- Behavior: `GET /api/v1/evaluations/{id}/comps` returns the stored items plus the REQ-1801 result and the
  `accepted` block. `PUT /api/v1/evaluations/{id}/comps` replaces the items, validates them, saves them in the
  evaluation JSON and returns the same body. Both use `ResponseEnvelope` and the existing owner and not-found
  rules of the other evaluation routes.
- Acceptance criteria:
  - GET on an evaluation with no comps returns an empty list and a null suggestion (not an error).
  - PUT with 13 comps, a non-positive price or sq ft, a future sold date, a blank address, a 9th adjustment,
    a zero adjustment or an unknown condition returns 422 with field-level messages and saves nothing.
  - PUT then GET returns the same items; an archived evaluation rejects PUT the same way other writes do.
  - PUT does not change `value_add.arv`, `missing_fields`, verdict or completeness.
  - Unknown evaluation id returns 404 in the standard envelope.

### REQ-1803: Accept as ARV

- Behavior: `POST /api/v1/evaluations/{id}/comps/accept` takes no money from the client. The server recomputes
  the suggestion from stored comps, writes it to `value_add.arv`, and stores `comps.accepted` (D9).
- Acceptance criteria:
  - With 3 or more included comps the call sets `value_add.arv` to the suggestion and returns the updated
    evaluation view; Flip and Wholesale results then use it.
  - With fewer than 3 included comps it returns 422 and changes nothing.
  - The client cannot send an ARV value; a body with one is ignored or rejected (test asserts it is not used).
  - After accepting, editing a comp does not change ARV; the screen shows "Suggestion changed since you
    accepted" with both numbers, and ARV changes only on a new accept.
  - Typing a different ARV in the step removes the `accepted` label and keeps the comps.

### REQ-1804: Comps screen

- Behavior: `/app/deals/:id/comps` shows a table of comps (PrimeVue DataTable per Phase 12 patterns, inside
  the scroll wrapper), an add and edit form with an adjustments sub-list, a results panel (suggestion, range,
  confidence, included count, per-comp adjusted price and price per square foot) and the "Accept as ARV"
  button. Uses the design tokens (`--space-*`, `--target-min`) and adds no hard-coded pixels.
- Acceptance criteria:
  - Add, edit and remove a comp with keyboard only; every field has a visible label and an error message
    tied to it (`aria-describedby`).
  - The results panel is a live region and says "Unknown" with the reason when there are fewer than 3 comps.
  - "Accept as ARV" is disabled, with the reason as text, when no suggestion exists.
  - The screen shows the estimate disclaimer: comps are the investor's own entries, results are estimates
    for decision support, not an appraisal.
  - No page-level horizontal scroll at 320px; axe reports no violations at 320px and 1280px.
  - The frontend computes no price, median, percentile or per-square-foot value.

### REQ-1805: ARV step link and provenance

- Behavior: the "Rehab and ARV", "Flip plan" and "Wholesale plan" steps show a link "Estimate ARV from comps"
  next to the ARV field, and a label "From N manual comps (range X to Y)" when `comps.accepted` exists and
  the current ARV equals the accepted value.
- Acceptance criteria:
  - The link goes to the comps route of the same evaluation.
  - The label appears only while ARV equals `accepted.arv`; it disappears after a manual edit.
  - Saved analysis snapshots and the snapshot view show the comps block and label (D11); an old snapshot
    without comps opens with unchanged verdict and completeness.

## Non-Functional Requirements

### NFR-1801: Calc purity and money rules

- Behavior: `comps_service.py` imports no FastAPI, SQLModel or UI code and uses `Decimal`.
- Acceptance criteria: an import test passes; a test shows the calc output is identical across repeated
  calls and shuffled order; no float arithmetic on money (checked by test on values such as 0.1 plus 0.2).

### NFR-1802: No new dependency, migration or table

- Behavior: no new package, Alembic revision or SQL table.
- Acceptance criteria: `package.json`, `package-lock.json`, `backend/requirements*` and `backend/alembic/`
  are unchanged.

### NFR-1803: Non-regression

- Behavior: evaluations without comps behave exactly as before, including old snapshots and CSV and webhook
  imports.
- Acceptance criteria: the existing backend and frontend unit suites pass with only new tests added; the
  token-use test passes with no new baseline entry.

### NFR-1804: Accessibility and responsiveness

- Behavior: meets WCAG 2.2 AA on the new screen; targets at least `--target-min`.
- Acceptance criteria: see REQ-1804; the form works at 320px.

## Errors, Data, and State

- Stored shape (D1): `other_details["comps"] = {"items": [{id, address, sale_price, sq_ft, sold_date,
  distance_miles, condition, adjustments: [{label, amount}], notes}], "accepted": {arv, low, high,
  confidence, comp_count, accepted_at}}`. `id` is a server-generated UUID per item.
- Money serializes as the existing `Money` type; dates as ISO strings. Computed fields are never stored
  except in `accepted` and snapshots.
- Errors: 422 field-level for validation; 404 unknown evaluation; 409 not used. Failed requests change nothing
  (validate whole payload before saving).
- Duplicate evaluation copies comps and drops `accepted` [Assumption: a duplicate is a new analysis and
  should be accepted again].
- Privacy: comps hold public sale facts the investor typed; no tenant or personal data (hard rule).

## Financial Constraints

- Formulas: `adjusted_price = sale_price + sum(adjustments)`; `adjusted_ppsf = adjusted_price / sq_ft`;
  `ARV = median(adjusted_price)`; `low = P25`, `high = P75` (type 7); `spread_pct = (high - low) / ARV`.
- Units and periods: US dollars, whole square feet, miles, ISO dates; confidence is unitless.
- Defaults and benchmarks: no default comps; minimum 3, maximum 12; confidence thresholds in D7.
  No benchmark or default of an existing strategy changes.
- Estimate and disclaimer requirements: label results as estimates from the investor's own comps, not an
  appraisal or valuation advice; show the disclaimer on the screen and in the snapshot view.

## Testing and Validation

- Backend `backend/tests/calc/test_comps_service.py`: REQ-1801 vectors and boundaries. Backend
  `backend/tests/test_comps_api.py`: REQ-1802 and REQ-1803, including archived, not found, snapshot and
  duplicate cases, and that `missing_fields` is unchanged.
- Frontend unit: form validation messages, live-region text, disabled accept, step link and label rules.
- Commands: from `backend/` `pytest tests/`; from `frontend/` `type-check`, `lint`, `test:unit`, `build`.
  An e2e test (add three comps, accept, see ARV in the Flip step) is written but run only on the isolated
  e2e setup the owner approves; this spec's work does not run Playwright.
- Provenance check: a spec-traceability test cites REQ-1801 to REQ-1805 in test names.

## Risks and Open Questions

| Risk or question | Mitigation or owner decision |
| --- | --- |
| Confidence thresholds (D7) look precise but are unvalidated and could mislead. | Show the rule in help text, keep constants in one place, call it "spread-based confidence". Owner can tune. |
| Garbage in: three poor comps give a tight but wrong range. | Disclaimer, distance and sold-date shown per comp; no claim of accuracy. Staleness warning for sold dates over 12 months is a candidate follow-up [Assumption: not in this phase]. |
| JSON storage blocks cross-deal comp queries. | D1 is reversible; a later table migration can read the JSON. |
| Reusing `apply_inputs` for accept could clear or overwrite related fields. | Plan task tests that only `value_add.arv` changes. |
| Open: should percentage adjustments or a rent-comps tab come next? | Owner decides after using the dollar version. |
| Open: should an accepted ARV with a changed suggestion block the decision gate? | Not in this spec; shown as a notice only. |

**Confidence:** High on rules and fit with existing code; Medium on thresholds (D7) and storing in JSON (D1),
both marked [Assumption].
