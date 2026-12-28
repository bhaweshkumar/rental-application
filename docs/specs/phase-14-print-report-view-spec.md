# Phase 14 Print-Optimized Deal Report Specification

## Status

Implemented, pending acceptance (e2e partly run). The Phase 14 spec and shell e2e specs ran green on isolated ports; the manual print-preview checks (REQ-1504 M) are not done.

It implements roadmap decision C16 (PDF export uses a print-optimized report view and the browser's Save as PDF; no
server renderer) and respects C18 (share links are parked), both in `docs/plans/2026-12-25-platform-roadmap.md`.
Platform inputs: `docs/specs/platform/goals-and-build-spec.md` (M25 PDF report) and
`docs/specs/platform/ux-routes-flows-spec.md` (section 5.8 and the `/app/reports` row). No code starts until the owner
approves this spec and its plan. This is a UI behavior change, so it needs this spec. It adds a frontend route and view;
it adds no dependency, migration or stored data.

## Problem and Goals

Today a decision is only visible in the app. The owner cannot hand a lender, partner or accountant a clean, paper-ready
summary of an analysis. The Reports entry in the navigation is a "planned" placeholder (`workspaceNav.ts`, route
`module-reports`, rendered by `ModulePlaceholderView.vue`).

Goals:

- A report page for one deal, styled for print, so the browser's Print dialog and "Save as PDF" produce a readable
  document.
- Every money value, percentage and verdict comes from the backend; the frontend formats and lays out only (ADR-6).
- Output is clearly an estimate for decision support, with the disclaimer and an "as of" date on every page set.
- No server renderer, share token, public URL or new package.

## Scope

### In scope

- Make the Reports nav entry live and replace its placeholder. `/app/reports` lists the owner's deals; each row opens the
  report for that deal.
- A report view at `/app/reports/:dealId` showing: deal and property summary, strategy and decision (verdict), KPI
  table, assumptions used, missing inputs, and the disclaimer. It can show the latest analysis or a saved snapshot.
- A `Print / Save as PDF` button that calls `window.print()`.
- A print stylesheet (`@media print`): hides the shell (top bar, sidebar, tab bar, buttons), black on white, page
  margins, no card shadows, controlled page breaks.
- Reads existing API endpoints, wrapped in `ResponseEnvelope`. One small read-only backend addition is specified:
  `latest_analysis_at` on the deals list items (D5). Nothing else changes in the backend.
- Unit tests, and e2e specs written but not run in this phase (see Testing).

### Out of scope

- A server-side PDF renderer, a PDF library, headless browsers, and any new dependency.
- Share links, `/share/:token`, expiry, password, view counts (roadmap C18).
- Org branding, logos, photos, comps, charts and a section-toggle builder (`/app/deals/:id/report` builder in the UX
  spec). Charts are deferred because no chart library may be added.
- Cross-deal reports, ledger or portfolio reports (roadmap P1 to P6), accountant exports, scheduled reports.
- Editing any analysis from the report page. It is read-only.
- Any change to calculations, formulas, defaults or stored data.

## Users and Scenarios

- **Solo investor:** finishes an analysis, opens Reports, picks the deal, presses Print / Save as PDF, and sends the
  file to a lender or partner.
- **Reviewer of an old decision:** opens the report for a saved snapshot to see the numbers as they were on that date,
  not today's live edits.
- **Keyboard and screen reader user:** reaches the button and reads the report in a sensible heading order.
- **Print user:** gets no app chrome, no cut-off tables and no page break inside a KPI row.

## Assumptions and Decisions

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Route `/app/reports` is a deal picker, and `/app/reports/:dealId` is the report. A query `?analysis=<snapshotId>` selects one saved analysis; without it the report shows the latest saved analysis (D10). [Assumption] | The roadmap and UX spec fix `/app/reports` but not the per-deal path; the UX spec's `/app/deals/:id/report` is a builder, which is out of scope. The existing route `/app/deals/:id/history/:kind/:recordId` (name `deal-snapshot`, `SnapshotView.vue`) stays unchanged and is the snapshot viewer, not the report. |
| D2 | The Reports nav entry changes status from `planned` to `live` with `section: 'reports'` for active-state highlighting. The placeholder route for `reports` is removed from the generated planned routes; the two real routes are added in `router/index.ts`. [Assumption] | Planned entries get placeholder routes automatically (REQ-809); a live entry must not also get one. |
| D3 | Printing uses `window.print()` and CSS only. There is no PDF generation code. | Owner decision C16; no dependency. |
| D4 | The report is read-only and uses the existing deal and snapshot payloads. It computes no money, percentage or verdict in the frontend; it only formats backend values. Unknown (null) renders as "Not provided"; an explicit 0 renders as 0. | ADR-6; AGENTS.md rule that unknown and explicit 0 stay distinct. |
| D5 | Backend change, the only one: `GET /api/v1/evaluations` (`list_evaluations` in `backend/app/routers/v1/evaluations.py`) gains a read-only item field `latest_analysis_at`: the `created_at` (UTC, `Z` suffix, same helper as `list_history`) of the newest `AnalysisSnapshot` for that deal whose `payload.origin == "save"`, or `null` when none exists. It is computed with one query over the owner's deal ids (not one query per deal). No migration, no stored data, no change to other fields. A focused backend test covers: no analysis gives `null`; a decision-only snapshot (origin `decision`) gives `null`; two saves give the newer date; another owner's analyses never appear. The picker reads presence and date from this field, so it makes no per-deal calls. Rejected: N+1 calls to `/evaluations/{id}/history`, which break NFR-1503 and scale with deal count. | The list item today has no analysis presence or date (it returns `id`, `name`, `address`, `current_step`, `complete`, `strategy`, `updated_at`, `revision`, `archived`, `status`, `lead_received_at`, `lead_unread`). `updated_at` changes on edits, so it is not an analysis date. [Evidence: code read of `list_evaluations`.] |
| D6 | KPI rows come from a small frontend registry keyed by strategy (`ltr`, `flip`, `wholesale`, `str`). Each entry is `{ label, path, format }`. `path` is read from the saved payload `results` object (see D10 and the table below). Formats: `money` (USD, backend value is dollars, not cents), `percent` (backend value is already in percent units; the formatter appends "%" and never rescales), `ratio` (number to 2 decimals, "x" suffix), `count` (number), `bool` (Yes/No), `text`. Keys not in the registry are not shown. A test asserts every registered path exists in a sample payload for its strategy. | Strategies are enabled by name in the backend registry (`services/strategies.py`); the report must not break when one adds a key. Values stay backend-owned. [Evidence: traced in `analysis_history.py`, `flip_service.py`, `wholesale_service.py`, `str_service.py`; money from `_c()` is `round_to_cents(x) / 100`, dollars.] |
| D7 | Print layout targets US Letter and A4 through `@page { margin }` with no fixed paper size. Colors are neutral; status is never color-only. Existing tokens in `tokens.css` are used; the token-use test must pass with no baseline growth, so print-only values go in a named token or use existing tokens. [Assumption] | Browsers pick the paper size. Phase 10 and 12 specs forbid new hard-coded values. |
| D8 | The disclaimer text is a single constant shown on screen and in print, worded as an estimate for decision support, not a guaranteed return, and not legal, tax or investment advice. | AGENTS.md change guidance. |
| D9 | The report needs a saved analysis. A deal with none shows an empty state with a link to the analysis step, and the Print button is disabled. | A report with no numbers would mislead. |
| D10 | Report data source and field map. The report makes exactly two reads: `getEvaluation(id)` (`GET /evaluations/{id}`) for the deal and its current `revision`, and the analysis payload. Latest analysis: `listHistory(id)` (`GET /evaluations/{id}/history`, newest first), take the first item with `kind === 'analysis'` (page with `next_offset` until found or exhausted), then `getAnalysis(id, item.id)` (`GET /evaluations/{id}/analyses/{snapshotId}`, returns `{ id, origin, revision, created_at, outdated, payload }`). With `?analysis=<id>` only `getAnalysis` is called. Field map per report section is in "Report field map" below. | Traces the real payloads so a builder does not guess. [Evidence: `list_history`, `get_analysis`, `_snapshot_detail`, `build_snapshot_payload`.] |
| D11 | Entry points. (a) Reports picker rows link to `/app/reports/:dealId` (latest). (b) `SnapshotView.vue`, when `kind === 'analysis'`, shows an "Open report" link to `/app/reports/:id?analysis=<recordId>`; for `kind === 'decision'` it links with the decision's `snapshot_id` (from `GET /evaluations/{id}/decisions/{decisionId}`, field `data.snapshot_id` [Assumption: plan verifies that key; if absent, the decision case shows no link]). (c) The Deals row and Decision step "Download report" link (UX spec 5.9) is out of scope; default stays Reports and Snapshot only. | Gives snapshot reports a defined entry and avoids a route clash with `deal-snapshot`. |
| D12 | Hard prerequisite: Phase 14 implementation starts only after Phase 13 is implemented and merged (it adds `--target-min: 24px` to `tokens.css` and the wide-table wrapper). Today `--target-min` is not in `tokens.css` [Evidence: grep]. The plan's first task checks that the token and wrapper exist and stops if not. If the owner wants Phase 14 first, this spec must be revised to define its own token and wrapper. | Phase 13 is approved but not built; the dependency must not be assumed. |

## Functional Requirements

### REQ-1501: Reports navigation and routes

- Behavior: the Reports nav entry is live and opens `/app/reports`. `/app/reports/:dealId` opens the report (D1, D2).
  Other planned entries keep their placeholders.
- Acceptance criteria:
  - Reports shows no "Planned" badge and is highlighted on both routes.
  - Unknown deal id shows the existing not-found style error state, not a blank page.
  - The nav unit tests and the planned-route test pass, with the planned count reduced by one.

### REQ-1502: Report picker

- Behavior: `/app/reports` lists the owner's non-archived deals (name, address, strategy, last analysis date) with one
  "Open report" link per row, using the existing deals list endpoint plus the read-only `latest_analysis_at` field (D5).
  "Last analysis date" is `latest_analysis_at` formatted for display; "No analysis yet" is `latest_analysis_at === null`.
- Acceptance criteria:
  - A deal without a saved analysis is listed with "No analysis yet" and no report link.
  - Empty list shows an empty state with a link to New analysis.
  - Links meet the `--target-min` size from Phase 13 (hard prerequisite, D12).
  - The picker makes one list request and no per-deal request (unit test counts calls).
  - Backend test for `latest_analysis_at` as listed in D5 passes.

### REQ-1503: Report content

- Behavior: the report shows, in order: title and "as of" date; deal and property summary; strategy and decision
  (verdict and reason from the backend); KPI table (D6); assumptions and inputs used; missing inputs; disclaimer (D8).
- Acceptance criteria:
  - Each section reads the payload fields in "Report field map"; a unit test with a fixed payload per strategy asserts each section's text.
  - Every number shown equals the backend value for the same deal; a unit test with a fixed payload asserts the text.
  - Null shows "Not provided"; explicit 0 shows 0 (a test covers both).
  - Currency, percent and period labels are explicit ("per month", "per year", "%").
  - A snapshot report shows the snapshot date and is labeled "Saved snapshot"; the live report is labeled "Latest
    analysis".
  - The frontend contains no money formula for the report (review check; no arithmetic on result fields).

### REQ-1504: Print and Save as PDF

- Behavior: the "Print / Save as PDF" button calls `window.print()`. The `@media print` stylesheet implements D7.
- Acceptance criteria (U = unit-testable, M = manual check in browser print preview, recorded in the PR):
  - U: a stylesheet-content test reads the report component's CSS and asserts an `@media print` block that hides the shell, nav and buttons, sets `@page { margin }`, and sets `break-inside: avoid` on table rows and the KPI block and `break-after: avoid` on headings.
  - U: a stylesheet-content test asserts no `a[href]::after { content: attr(href) }` rule in the print block, and a DOM test asserts report links are not rendered with their URL as text.
  - M: In print emulation the shell, nav, buttons and links chrome are hidden and the report fills the page width.
  - M: Table rows and the KPI block do not split across pages; headings stay with their content.
  - M: Link targets are not printed as raw URLs.
  - The button is hidden in print and disabled per D9.
  - A unit test asserts `window.print` is called once on click.

### REQ-1505: Accessibility

- Behavior: the report has one `h1`, ordered headings, a `<table>` with `<th scope>` for KPIs, and no color-only meaning.
- Acceptance criteria: axe reports no violation on the picker and the report at 1280px and 320px; the report does not
  cause page-level horizontal scroll at 320px (wide tables scroll inside their wrapper, the Phase 13 pattern; prerequisite D12).

## Non-Functional Requirements

### NFR-1501: No new dependency, migration or server renderer

- Behavior: no new package, migration, stored data, share token or public route.
- Acceptance criteria: `package.json`, `package-lock.json` and `backend/alembic/` are unchanged; any backend change is
  limited to the read-only `latest_analysis_at` field (D5), with its test.

### NFR-1502: Backend owns the numbers

- Behavior: the report formats values; it does not calculate them (ADR-6).
- Acceptance criteria: no calc import or arithmetic on result values in the new frontend files; REQ-1503 test passes.

### NFR-1503: Privacy and local-first

- Behavior: the report is behind the existing auth and shows only the signed-in owner's deal. Nothing is uploaded; the
  PDF is made by the owner's browser.
- Acceptance criteria: requesting another owner's deal id returns the same not-found result as a missing id; the
  picker makes one list call; the report makes only the D10 reads (`GET /evaluations/{id}`, `/history`, `/analyses/{id}`).

### NFR-1504: Non-regression

- Behavior: no change to existing screens, calculations or results.
- Acceptance criteria: the unit suite passes with only the new tests added; root and backend `pytest` pass unchanged.

## Errors, Data, and State

- No new stored data. State is the route params and query.
- API errors use the existing `ResponseEnvelope` (`success`, `data`, `error`) client handling: loading, error with
  retry, and empty states are shown inline.
- A snapshot id that does not belong to the deal shows the not-found state.
- Missing strategy registry entry for a result key: the key is skipped (D6); a strategy with no registered KPIs shows
  "No KPIs available for this strategy."

## Financial Constraints

- Formulas: none in the frontend. Backend formulas and results are unchanged.
- Units and periods: every value shows its unit and period. Percent values keep the backend's scale; the formatter
  does not rescale. Rule: a key ending `_pct`, and LTR metrics whose `unit` is a percent unit, are percent numbers
  (for example 12.5 means 12.5%). Test: payload value `12.5` renders `12.5%`, never `1250%` or `0.125%`.
- Defaults and benchmarks: none are added or changed. Assumptions shown are those saved with the analysis.
- Estimate and disclaimer requirements: D8 on screen and in print; the "as of" date is always visible.

## Report field map

Source: the `payload` of the analysis from D10 (schema v2; `build_snapshot_payload`). Strategy is `payload.strategy`
(a missing value reads as `ltr`). Money is dollars; `null` is "Not provided".

| Report section | Field |
| --- | --- |
| Title, deal name, strategy | `getEvaluation().name`, `.strategy` |
| "As of" date, "Latest analysis" or "Saved snapshot" label | analysis `created_at` (ISO UTC) |
| Property summary (address and other inputs) | `payload.inputs.evaluation` [Assumption: address key verified by the plan's trace test] |
| Verdict | `payload.results.evaluation.status` |
| Reason | `payload.results.evaluation.reasons` (list of strings) |
| Criteria results | `payload.results.evaluation.criteria_results` |
| Assumptions used | `payload.assumptions` (`criteria`, `purchase_mode`; LTR also `expense_mode`, `financing_mode`, `vacancy_is_override`) |
| Missing inputs | `payload.missing_fields` (list of field names) |
| Warnings | `payload.warnings` (`code`, `message`) |
| Stale note | analysis `outdated === true` shows "Inputs changed after this analysis." |

### KPI registry content

Paths are under `payload.results`. All values are numbers or `null` unless stated.

| Strategy | Label | Path | Format |
| --- | --- | --- | --- |
| ltr | Net operating income (per year) | `evaluation.metrics.noi.value` | money |
| ltr | Effective gross income (per year) | `evaluation.metrics.effective_gross_income.value` | money |
| ltr | Monthly cash flow (per month) | `evaluation.metrics.monthly_cash_flow.value` | money |
| ltr | DSCR | `evaluation.metrics.dscr.value` | ratio |
| ltr | Cap rate | `evaluation.metrics.cap_rate.value` | percent |
| ltr | Cash on cash | `evaluation.metrics.cash_on_cash.value` | percent |
| ltr | Total cash required | `evaluation.metrics.total_cash_required.value` | money |
| flip | Net profit | `flip.net_profit` | money |
| flip | ROI | `flip.roi_pct` | percent |
| flip | Annualized ROI (per year) | `flip.annualized_roi_pct` | percent |
| flip | Max allowable offer | `flip.max_allowable_offer` | money |
| flip | Total cash needed | `flip.total_cash_needed` | money |
| flip | All-in cost | `flip.costs.all_in` | money |
| flip | Hold period (months) | `flip.hold_months` | count |
| wholesale | Net wholesale profit | `wholesale.net_wholesale_profit` | money |
| wholesale | End buyer max price | `wholesale.end_buyer_max_price` | money |
| wholesale | Max contract price | `wholesale.max_contract_price` | money |
| wholesale | End buyer price | `wholesale.end_buyer_price` | money |
| wholesale | Spread | `wholesale.spread` | money |
| wholesale | End buyer profit estimate | `wholesale.end_buyer_profit_estimate` | money |
| wholesale | Fee achievable | `wholesale.fee_achievable` | bool |
| str | Revenue (per year) | `str.revenue` | money |
| str | NOI (per year) | `str.noi` | money |
| str | Annual cash flow (per year) | `str.annual_cash_flow` | money |
| str | Monthly cash flow (per month) | `str.monthly_cash_flow` | money |
| str | Total cash needed | `str.total_cash_needed` | money |
| str | Cash on cash | `str.cash_on_cash_pct` | percent |
| str | Cap rate | `str.cap_rate_pct` | percent |
| str | DSCR | `str.dscr` | ratio |
| str | Break-even occupancy | `str.break_even_occupancy_pct` | percent |
| str | Nights booked (per year) | `str.nights_booked` | count |

Testable rule: for each row, the rendered text equals the formatter applied to the fixed payload value at that path;
a row whose value is `null` renders "Not provided"; a value of `0` renders `0` in its format. [Assumption: LTR
`cap_rate` and `cash_on_cash` metric `unit` fields are percent units; the plan's trace test asserts it and, if not,
the registry format changes, not the formatter.]

## Testing and Validation

- Frontend (from `frontend/`): `type-check`, `lint`, `test:unit`, `build`.
- Unit: nav registry (Reports live, planned routes reduced), picker states, report content with a fixed payload (null
  versus 0, snapshot label, empty state), print button, KPI registry skips unknown keys, token-use test.
- Print layout: verify with a browser print preview by hand; e2e specs may be added but not run by this workflow
  (the owner runs the isolated e2e). axe checks are written for REQ-1505.
- Backend: the D5 test in `backend/tests/` and `cd backend && pytest tests/`.
- Root `pytest tests/` (SDD gate) passes; the PR is classified as a behavior change citing this spec and its plan.

## Risks and Open Questions

- Remaining unverified items [Assumption]: the address key inside `payload.inputs.evaluation`, and `snapshot_id` on the decision detail (D11). The plan's first task adds a payload-trace test for both.
- Print CSS differs across browsers (page breaks, backgrounds). Mitigation: avoid relying on background colors; test
  Chrome and Safari by hand.
- A hand-kept KPI registry (D6) can drift from backend result keys. Mitigation: a test that every registered key exists
  in a sample result for each strategy.
- Open question for the owner: should the report also open from the Deals row and the Decision step (a "Download
  report" link, UX spec section 5.9)? Default: Reports picker and Snapshot view only (D11).
- Open question: should the report include the decision history, or only the latest verdict? Default: latest only.
