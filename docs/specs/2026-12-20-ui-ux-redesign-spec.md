# UI/UX Redesign Specification

## Status

Superseded by [Vue redesign slice 1](2026-12-21-vue-redesign-slice-1-spec.md) (approved 2026-12-21) for UI scope. Originally approved 2026-12-20.

Superseded for UI scope: on 2026-12-21 the user approved the [Vue redesign slice 1 specification](2026-12-21-vue-redesign-slice-1-spec.md),
which removes Streamlit and makes Vue the only UI. This document's Streamlit scope and
its "replacing Streamlit is out of scope" rule no longer apply. Calculation behavior described here remains in force.

## Problem and Goals

The current dashboard is a placeholder, and the navigation presents many
analysis tools without explaining when to use them. Investors need a clear
starting point, a summary of meaningful activity, and a way to revisit saved
analyses and decisions.

Redesign the existing Streamlit experience around the investor's next action.
Support beginners with guidance while preserving direct access to advanced
tools for experienced investors.

## Scope

### In scope

- Redesign the application shell, navigation, dashboard, and all existing
  user-facing pages using a consistent design system.
- Provide a guided analysis entry point and contextual explanations of
  available tools.
- Show saved analyses, decisions, and deal-status changes in a local activity
  summary and history.
- Add explicit, immutable analysis snapshots and link recorded decisions to the
  relevant snapshot.
- Provide explicit, duplicate-safe import of legacy JSON deals into the local
  backend while retaining the original file.
- Preserve existing financial calculations, settings, and workflows.

### Out of scope

- Replacing Streamlit with another frontend.
- New financial formulas, investment benchmarks, or automated investment
  recommendations.
- Hosted accounts, external analytics, webhook automation, or third-party data
  integrations.
- Tracking every keystroke or page visit.
- Inferring historical activity or dates that were not recorded.

## Users and Scenarios

- **New investor:** Opens an empty dashboard, starts a guided analysis, and
  understands what information to enter and why.
- **Returning investor:** Sees recent work and meaningful milestones, resumes a
  deal, and reviews a previous analysis or decision.
- **Experienced investor:** Opens a specific advanced tool directly and returns
  to the current deal without losing entered information.
- **Existing user:** Imports a local JSON deal explicitly, reviews the result,
  and continues using its preserved data.
- **Offline user:** Sees that local persistence is unavailable and retains
  the current unsaved draft instead of receiving a false success message.

## Assumptions and Decisions

- The application stays local-first and uses Streamlit and the existing Python
  calculation services.
- The visual direction is a calm light theme: neutral surfaces, deep teal, and
  restrained accents. The chosen design prioritizes readable financial data,
  clear hierarchy, and accessible contrast over decoration.
- Home uses the **guided home** direction: next action first, followed by
  saved-work summary, recent activity, and guidance to advanced tools.
- Users can bypass guidance and open advanced tools directly.
- A saved analysis is created only by an explicit user action. A recorded
  decision is a separate milestone associated with a saved analysis.
- Analysis snapshots and decisions are historical records, not automatically
  updated when a user edits the current deal.
- Existing local JSON deals and backend assessments are distinct sources.
  Import is explicit; records are not silently merged.
- Status changes for non-imported JSON deals remain available and record local
  activity atomically. Their recorded activity is preserved on later import.
- The local UI UX Pro Max design guide informed the dashboard and accessibility
  direction. Its suggested dark theme is not adopted because the user selected
  a light theme.
- The project-local Impeccable skill supplements implementation and review
  with task-oriented interface guidance. The approved visual direction,
  financial constraints, privacy, and acceptance criteria remain authoritative.

### Dashboard layout

The desktop layout places navigation beside the main content. On narrow
screens, navigation collapses without hiding any action.

```text
Home  Deals  Analyze  Advanced tools  Reports  Settings

Your next step
[Start an analysis]  [Continue current deal]

Saved deals and pipeline status counts

Recent activity                        Tool guide
Saved analysis · Oak Street            Which tool should I use?
Decision · Maple Avenue                Compare · Finance · Rehab · More
[View all history]
```

The example is illustrative. The Continue action appears only when there is
resumable work. Empty and unavailable sections have distinct messages.

### Delivery workstreams

The approved specification should be implemented in independently verifiable
increments, with a requirement-traced plan before code changes:

1. **Foundation:** navigation, shared visual patterns, and preservation of
   existing page access and session state.
2. **History and migration:** local snapshots, decisions, activity, and
   explicit JSON import.
3. **Dashboard and guidance:** guided home, tool explanations, and links to
   persisted history.
4. **Page redesign:** apply consistent patterns to the wizard, advanced tools,
   deals, reports, and settings without changing financial behavior.
5. **Release validation:** accessibility, responsive layouts, migration,
   persistence, and end-to-end user journeys.

Workstreams 3 and 4 depend on the navigation foundation; history-backed
dashboard elements depend on workstream 2.

## Functional Requirements

### REQ-UI-01: Application shell and navigation

- **Behavior:** Replace the current tool-heavy navigation with task-oriented
  navigation: Home, Deals, Analyze, Advanced tools, Reports, and Settings.
- **Acceptance criteria:**
  - Home is the initial page and identifies the current section visually and
    in text.
  - Analyze provides the guided analysis entry point. Advanced tools remain
    directly accessible without completing the wizard.
  - Deals provides access to saved deals, pipeline management, and property
    comparison. Reports and Settings retain their existing capabilities.
  - Every existing page remains reachable and its purpose is identifiable.
  - Navigating between pages preserves the current deal and unsaved draft
    according to the existing session-state synchronization rules.
  - Starting a different deal or restoring a historical snapshot cannot
    silently discard an unsaved draft.

### REQ-UI-02: Guided home dashboard

- **Behavior:** Present a concise, actionable overview rather than a blank
  welcome screen.
- **Acceptance criteria:**
  - The primary actions are **Start an analysis** and **Continue** when
    resumable work exists. Starting an analysis is available in an empty state.
  - Display the count of saved deals, the count by existing pipeline status,
    and recent saved analyses and decisions. Counts name their data source.
  - Show a recent-activity preview containing saved analyses, recorded
    decisions, and status changes; link each item to its deal or history.
  - Show a short tool guide with direct links to the guided analysis and
    advanced tools.
  - When no data exists, explain the empty state and provide a start action.
    When the backend is unavailable, distinguish unavailable data from an
    empty history.
  - Do not claim a precise count, timestamp, or financial result when the
    corresponding source data is unavailable.

### REQ-UI-03: Guided analysis and tool selection

- **Behavior:** Explain the purpose and expected outcome of each analysis
  workflow without forcing users through unrelated tools.
- **Acceptance criteria:**
  - The guided wizard explains its steps, progress, required inputs, missing
    inputs, assumptions, and available next actions.
  - Each advanced tool has a plain-language description covering when to use
    it, key inputs, and the output it produces.
  - The tool guide covers:
    - Market and regulatory context: property and market assumptions.
    - Acquisition and rehab: purchase costs, rehab budget, and equity.
    - Capital markets: financing assumptions and debt service.
    - Underwriting: income, operating expenses, and deal metrics.
    - Proforma and DCF: projections and discounted cash-flow scenarios.
    - Tax and refinance: depreciation and refinance estimates.
    - Profit allocation: modeled allocation of rental income.
    - Property comparison: comparison of saved properties.
  - The deal summary report, lead pipeline, and settings identify their purpose
    and provide a clear return path to the relevant deal or workflow.
  - Tool descriptions distinguish required data from optional assumptions and
    identify when outputs are estimates or unavailable.

### REQ-UI-04: Consistent page experience

- **Behavior:** Apply the design system across the dashboard, wizard, advanced
  tools, comparison, reports, pipeline, and settings.
- **Acceptance criteria:**
  - Every page has a clear title, concise purpose, current deal context where
    applicable, and a visually identifiable primary action.
  - Related inputs, assumptions, results, warnings, and next actions are
    grouped consistently. Advanced detail may be progressively disclosed.
  - Labels retain financial units, periods, and percentage meanings.
  - Existing input values, validation, outputs, and session synchronization
    remain intact unless another approved specification changes them.
  - The redesigned pages do not imply that optional tools are required steps.

### REQ-UI-05: Saved analyses and decision history

- **Behavior:** Let the investor save and revisit analyses independently of
  recorded investment decisions.
- **Acceptance criteria:**
  - An explicit **Save analysis** action records an immutable snapshot with
    deal identity, UTC timestamp, source revision, inputs, assumptions,
    calculation results, result availability, warnings, and missing fields.
  - A decision records its type, timestamp, and link to the specific analysis
    snapshot used for that decision. The existing decision completeness rules
    remain in force.
  - Multiple saved analyses and decisions for one deal remain individually
    viewable in chronological history after application restart.
  - The history labels each entry as an analysis or decision and identifies
    the relevant deal and recorded time.
  - Historical snapshots are read-only. Creating an editable draft from a
    snapshot requires an explicit action and does not change the snapshot.
  - Edits to the current deal do not change previously recorded inputs or
    results. If the current deal differs from a decision's source revision,
    the interface labels that decision as outdated.
  - Existing historical records are displayed only with data actually stored;
    missing timestamps, fields, links, or results are labeled unavailable.

### REQ-UI-06: Meaningful activity

- **Behavior:** Summarize locally recorded milestones, not every user
  interaction.
- **Acceptance criteria:**
  - New saved analyses, recorded decisions, and deal-status changes create
    timestamped activity entries tied to the relevant deal.
  - Activity is shown newest first, with event type, deal, timestamp, and an
    action to open the corresponding record where available.
  - A successful status update and its activity entry are persisted together;
    the UI does not report success when either operation fails.
  - For a non-imported JSON deal, status changes and their activity are
    persisted locally in one atomic operation. Existing JSON workflows continue
    to read the deal.
  - Historical status changes are not fabricated from a current status.
  - Activity, history, and financial data remain on the device; no external
    analytics or tracking service is introduced.

### REQ-UI-07: Legacy JSON import

- **Behavior:** Allow the investor to explicitly import existing JSON deals
  into the backend used by history and activity.
- **Acceptance criteria:**
  - Import requires a user action and leaves the source file byte-for-byte
    unchanged.
  - Import preserves each valid deal's stable legacy ID, recognized values,
    explicit zeros, and unrecognized fields for review.
  - A duplicate ID never overwrites an existing backend record; retries do not
    create duplicates. ID collisions are reported rather than silently merged.
  - A mixed batch reports imported, duplicate, and failed counts with
    actionable record-level errors. A malformed file produces an explicit
    error, not an empty success.
  - Import does not invent prior analysis snapshots, decisions, status changes,
    or their timestamps.
  - Import preserves status-change activity that was actually recorded for a
    JSON deal. Repeated imports do not duplicate that activity.
  - Existing JSON deals remain readable when the backend is unavailable; the
    interface explains their limited history and offers import when available.

## Non-Functional Requirements

### NFR-UI-01: Accessibility and responsive layout

- Target WCAG 2.2 AA for redesigned experiences, including keyboard
  operation, visible focus, semantic labels, and text alternatives where
  applicable.
- Normal text has a contrast ratio of at least 4.5:1; status, risk, and errors
  are not communicated by color alone.
- Core navigation, inputs, history, and actions remain usable at viewport
  widths of 375, 768, 1024, and 1440 CSS pixels without horizontal page
  scrolling. Data tables may have an explicitly labeled scrollable region.
- Motion is nonessential and respects reduced-motion preferences.
- Validate Streamlit component accessibility in the actual rendered
  application; document any platform limitation rather than claiming
  conformance without evidence.

### NFR-UI-02: Reliability and privacy

- A failed save, import, status update, or backend request displays an
  actionable error and never displays success.
- A revision conflict preserves the current draft and offers a way to reload
  the latest saved data without silently overwriting either version.
- Persist analysis snapshots, decisions, and corresponding activity through
  the existing backend repository and migration patterns; do not write to the
  database directly from Streamlit.
- Existing local credentials and ownership boundaries remain enforced.
- Error messages and logs do not expose credentials or full financial
  payloads.
- Local-first operation does not require remote fonts, analytics, or other
  third-party services.

## Errors, Data, and State

- **Data sources:** The current CRM reads and writes local JSON deal profiles;
  the backend separately stores versioned deals and decision snapshots. The
  redesign must identify each source and provide explicit import before
  treating a JSON record as a backend assessment.
- **Current draft:** Streamlit session state holds the editable current deal
  and wizard drafts. Navigation and error handling must preserve this work.
- **History records:** New snapshots and milestones require persistent backend
  data and an explicit schema migration. Existing decision records remain
  readable even if they lack a link to a new analysis snapshot.
- **Record identity:** An analysis snapshot has its own immutable ID and
  references a backend deal and revision. A decision and activity entry
  reference their source record by ID rather than relying on an address or
  display name. Legacy IDs remain available for duplicate detection.
- **Import visibility:** Imported deals appear in the backend-backed deal list
  after a successful import. JSON records that have not been imported remain
  identifiable as JSON records, not additional backend deals.
- **Local status activity:** The JSON persistence mechanism must atomically
  persist a non-imported deal's status and its event while retaining
  compatibility with existing JSON readers. Activity events have stable IDs
  so that import can preserve them without duplicates.
- **Concurrent local import (REQ-UI-06, REQ-UI-07):** Local-mode imports and
  local JSON mutations share one cross-process lock for the canonical source
  file configured by `LOCAL_DEALS_PATH`. Import validates selected content
  against that file while holding the lock through database commit. A stale
  selection is reported as conflicting, never imported as the current record.
  Local writes check backend provenance under the same lock before writing.
  Missing or mismatched configuration fails explicitly without changing data.
  Hosted record-import contracts remain unchanged.
- **Atomicity:** Creating an analysis snapshot or decision and its activity
  event is one transaction. Failure leaves no success-shaped partial event.
- **Backend unavailable:** The interface shows a distinct unavailable state,
  retains the draft, and enables retry. It does not report an empty history.
- **Unknown versus zero:** Preserve unknown values and explicitly entered
  zeros as distinct states. Do not populate missing historical fields from
  defaults.
- **Import and migration:** Preserve source files and existing database rows.
  Follow the existing SQLite/Alembic migration safety and backup guidance,
  including unversioned databases.

## Financial Constraints

- **Formulas:** Reuse existing financial services and preserve their formulas.
- **Units and periods:** Identify currency, percentages, and monthly versus
  annual amounts wherever presented.
- **Defaults and benchmarks:** Do not silently change existing assumptions,
  default values, thresholds, or criteria.
- **Estimate and disclaimer requirements:** Label projections, returns, and
  scores as estimates. Do not present results as guaranteed returns or legal,
  tax, or investment advice.

## Testing and Validation

- Add focused tests for dashboard empty, populated, and unavailable states;
  primary navigation; tool guidance; and preservation of unsaved drafts.
- Test saved-analysis and decision history across restart, including multiple
  snapshots, missing inputs, explicit zeros, outdated decisions, failed writes,
  revision conflicts, and immutable historical values.
- Test activity ordering and atomicity for saves, decisions, and status
  changes; verify no historical events are fabricated.
- Test JSON import with valid, duplicate, malformed, mixed, and repeated
  batches; verify source bytes remain unchanged and older records survive
  migration.
- Run the repository's frontend and backend suites because this work crosses
  both boundaries: `pytest tests/` and `cd backend && pytest tests/`.
- Validate the rendered UI at the listed viewport sizes, with keyboard
  navigation and a screen reader. Record any untested or unsupported cases.
- Run a task-based usability review with at least one beginner and one
  experienced investor: each should locate the guided start, identify the
  purpose of an advanced tool, and reopen a saved analysis and decision.
  Record failures and design changes instead of treating participation as
  proof of usability.

## Risks and Open Questions

- Streamlit's native navigation and component behavior may limit visual and
  accessibility options; prototype these constraints before committing to
  implementation details.
- Existing JSON records may lack the timestamps or source information needed
  for historical activity. Imported records must not imply that history exists.
- The current backend and CRM use different storage and identity paths; the
  detailed implementation plan must specify collision handling and safe
  migration without modifying the original JSON file.
- A reviewed, requirement-traced implementation plan is required after this
  specification is approved. No implementation is authorized by draft status.
