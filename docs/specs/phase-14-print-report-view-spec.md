# Phase 14 Print-Optimized Deal Report Specification

## Status

Draft, awaiting review.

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
- Reads existing API endpoints, wrapped in `ResponseEnvelope`. A small read-only backend addition is allowed only if
  the existing detail and snapshot payloads lack a value the report needs (see D5).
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
| D1 | Route `/app/reports` is a deal picker, and `/app/reports/:dealId` is the report. A query `?snapshot=<id>` selects a saved snapshot; without it the report shows the latest saved analysis. [Assumption] | The roadmap and UX spec fix `/app/reports` but not the per-deal path; the UX spec's `/app/deals/:id/report` is a builder, which is out of scope. |
| D2 | The Reports nav entry changes status from `planned` to `live` with `section: 'reports'` for active-state highlighting. The placeholder route for `reports` is removed from the generated planned routes; the two real routes are added in `router/index.ts`. [Assumption] | Planned entries get placeholder routes automatically (REQ-809); a live entry must not also get one. |
| D3 | Printing uses `window.print()` and CSS only. There is no PDF generation code. | Owner decision C16; no dependency. |
| D4 | The report is read-only and uses the existing deal and snapshot payloads. It computes no money, percentage or verdict in the frontend; it only formats backend values. Unknown (null) renders as "Not provided"; an explicit 0 renders as 0. | ADR-6; AGENTS.md rule that unknown and explicit 0 stay distinct. |
| D5 | If a needed value (for example the strategy label, the "as of" timestamp or a KPI label) is not in the existing payloads, the plan adds it to an existing response as a read-only field, with no migration. Otherwise no backend file changes. [Assumption] I did not trace every field of the deal-detail and snapshot payloads. | Keeps the backend untouched when possible; the plan verifies first. |
| D6 | KPI rows are rendered from the strategy's result payload by a small frontend registry keyed by strategy name (`ltr`, `flip`, `wholesale`, `str`), listing label, result key and format (money, percent, count, text). Unregistered result keys are not shown. [Assumption] | Strategies are already enabled by name in the backend registry (`services/strategies.py`); the report must not break when one adds a key. Formatting is a display concern; the values stay backend-owned. |
| D7 | Print layout targets US Letter and A4 through `@page { margin }` with no fixed paper size. Colors are neutral; status is never color-only. Existing tokens in `tokens.css` are used; the token-use test must pass with no baseline growth, so print-only values go in a named token or use existing tokens. [Assumption] | Browsers pick the paper size. Phase 10 and 12 specs forbid new hard-coded values. |
| D8 | The disclaimer text is a single constant shown on screen and in print, worded as an estimate for decision support, not a guaranteed return, and not legal, tax or investment advice. | AGENTS.md change guidance. |
| D9 | The report needs a saved analysis. A deal with none shows an empty state with a link to the analysis step, and the Print button is disabled. | A report with no numbers would mislead. |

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
  "Open report" link per row, using the existing deals list endpoint.
- Acceptance criteria:
  - A deal without a saved analysis is listed with "No analysis yet" and no report link.
  - Empty list shows an empty state with a link to New analysis.
  - Links meet the `--target-min` size from Phase 13 [Assumption: Phase 13 is merged first].

### REQ-1503: Report content

- Behavior: the report shows, in order: title and "as of" date; deal and property summary; strategy and decision
  (verdict and reason from the backend); KPI table (D6); assumptions and inputs used; missing inputs; disclaimer (D8).
- Acceptance criteria:
  - Every number shown equals the backend value for the same deal; a unit test with a fixed payload asserts the text.
  - Null shows "Not provided"; explicit 0 shows 0 (a test covers both).
  - Currency, percent and period labels are explicit ("per month", "per year", "%").
  - A snapshot report shows the snapshot date and is labeled "Saved snapshot"; the live report is labeled "Latest
    analysis".
  - The frontend contains no money formula for the report (review check; no arithmetic on result fields).

### REQ-1504: Print and Save as PDF

- Behavior: the "Print / Save as PDF" button calls `window.print()`. The `@media print` stylesheet implements D7.
- Acceptance criteria:
  - In print emulation the shell, nav, buttons and links chrome are hidden and the report fills the page width.
  - Table rows and the KPI block do not split across pages (`break-inside: avoid`); headings stay with their content.
  - Link targets are not printed as raw URLs.
  - The button is hidden in print and disabled per D9.
  - A unit test asserts `window.print` is called once on click.

### REQ-1505: Accessibility

- Behavior: the report has one `h1`, ordered headings, a `<table>` with `<th scope>` for KPIs, and no color-only meaning.
- Acceptance criteria: axe reports no violation on the picker and the report at 1280px and 320px; the report does not
  cause page-level horizontal scroll at 320px (wide tables scroll inside their wrapper, Phase 13 pattern).

## Non-Functional Requirements

### NFR-1501: No new dependency, migration or server renderer

- Behavior: no new package, migration, stored data, share token or public route.
- Acceptance criteria: `package.json`, `package-lock.json` and `backend/alembic/` are unchanged; any backend change is
  limited to read-only fields under D5, with tests.

### NFR-1502: Backend owns the numbers

- Behavior: the report formats values; it does not calculate them (ADR-6).
- Acceptance criteria: no calc import or arithmetic on result values in the new frontend files; REQ-1503 test passes.

### NFR-1503: Privacy and local-first

- Behavior: the report is behind the existing auth and shows only the signed-in owner's deal. Nothing is uploaded; the
  PDF is made by the owner's browser.
- Acceptance criteria: requesting another owner's deal id returns the same not-found result as a missing id; no new
  network call besides the existing deal and snapshot reads.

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
  does not rescale [Assumption: the backend returns percent as a number in percent units; the plan verifies per key].
- Defaults and benchmarks: none are added or changed. Assumptions shown are those saved with the analysis.
- Estimate and disclaimer requirements: D8 on screen and in print; the "as of" date is always visible.

## Testing and Validation

- Frontend (from `frontend/`): `type-check`, `lint`, `test:unit`, `build`.
- Unit: nav registry (Reports live, planned routes reduced), picker states, report content with a fixed payload (null
  versus 0, snapshot label, empty state), print button, KPI registry skips unknown keys, token-use test.
- Print layout: verify with a browser print preview by hand; e2e specs may be added but not run by this workflow
  (the owner runs the isolated e2e). axe checks are written for REQ-1505.
- Backend: only if D5 adds a field; then a focused test in `backend/tests/` and `cd backend && pytest tests/`.
- Root `pytest tests/` (SDD gate) passes; the PR is classified as a behavior change citing this spec and its plan.

## Risks and Open Questions

- D5 and the percent scale are unverified [Assumption]; the plan checks the real payloads first.
- Print CSS differs across browsers (page breaks, backgrounds). Mitigation: avoid relying on background colors; test
  Chrome and Safari by hand.
- A hand-kept KPI registry (D6) can drift from backend result keys. Mitigation: a test that every registered key exists
  in a sample result for each strategy.
- Open question for the owner: is the per-deal path `/app/reports/:dealId` acceptable, or should the report also open
  from the Deals row and the Decision step (a "Download report" link, UX spec section 5.9)? Default: Reports only.
- Open question: should the report include the decision history, or only the latest verdict? Default: latest only.
