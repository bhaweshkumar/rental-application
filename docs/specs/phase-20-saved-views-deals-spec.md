# Phase 20 Saved Views on Deals Specification

## Status

Approved by agent review under the owner's delegation of 2026-12-27 (the owner can overturn it); not yet implemented.
This is a UI behavior change on `/app/deals`. It adds no route, API field, backend file, migration or dependency.
It builds on the Deals filters (REQ-806, REQ-1302) and the PrimeVue tables spec (`phase-12-primevue-tables-spec.md`).
Source of the idea: the roadmap "Additional features" list; ideas from two public repos were read for ideas only and
nothing was copied [Assumption: both licenses are unknown, so only the general idea is used].

## Problem and Goals

`DealsView.vue` keeps its filters in component state: the search box, the Strategy select, the "New" toggle
(mirrored to `?leads=new`) and the archived toggle. They reset on every visit. A user who always checks "Flip
deals, not archived" or "new leads" re-enters the same filters each time. There is also no way to mark a few deals
to watch. [Evidence: `DealsView.vue` holds `search`, `strategyFilter`, `newOnly` as local refs; `localStorage` is
already used by `useShortcuts.ts`.]

Goals:

- Save the current Deals filters as a named view, apply it in one action, rename it, delete it.
- Star a deal and filter the list to starred deals.
- Optionally show the same pipeline sections as columns (board) using buttons only.
- Everything stays in the browser; the backend and the stored deal data are unchanged.

## Scope

### In scope

- A "Views" control on `DealsView.vue`: save current, apply, rename, delete.
- A star toggle per deal row and a "Starred" filter that combines with the existing filters.
- A List/Board display toggle; the board shows the existing status sections side by side.
- A small browser-storage module (frontend only) with a versioned key, validation and a safe fallback.
- Unit tests for the storage module and the view; no new e2e run in this spec.

### Out of scope

- Any backend table, endpoint, field or migration; sync between browsers or devices.
- Drag-and-drop and any board or drag library (status changes keep using the existing status select).
- Saved sort order beyond what the Deals tables already offer (see D5); saved views on Compare, History or Activity.
- Sharing, exporting or importing views; notifications on starred deals.
- Orgs, staff, payments, e-sign, SMS, tenant data, marketplace and any public API (excluded by the roadmap).

## Users and Scenarios

- **Single owner, repeat visit:** opens Deals, picks "Flip, active" from Views, and sees the list filtered in one step.
- **Owner tracking a few deals:** stars three deals, turns on "Starred", and sees only those across all sections.
- **Owner on a new device or after clearing data:** sees an empty Views list and no stars; nothing errors.
- **Keyboard and screen-reader user:** operates Views, stars and the List/Board toggle without a mouse and hears each
  state change.

## Assumptions and Decisions

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Saved views and stars live in `localStorage`, not the backend. [Assumption] | The roadmap item says single user, no table; avoids a migration and an API change. Cost: data is per browser and lost if the owner clears site data. |
| D2 | A view stores only: name, `search`, `strategy`, `newOnly`, `starredOnly`, `archived`, `layout`. Never deal data, money or ids. | Keeps stored data small, non-sensitive and valid after deals change. |
| D3 | Stars are a set of evaluation ids under their own key. The set is never pruned against the displayed list, because `store.load(archived)` holds only the active or only the archived list, never both [Evidence: `stores/evaluations.ts` `load` replaces `items`]. The set is capped at 500 ids; starring at the cap is refused with a message. A star for a deal that no longer exists is simply never matched. [Assumption: 500 is an estimate] | A backend field would need a migration (excluded). Pruning against one list would delete the stars of the other list after an Archived toggle. A cap bounds growth without that risk. |
| D4 | Three keys: `rental.deals.views`, `rental.deals.stars`, `rental.deals.layout`. Each stored value carries `version: 1` inside the JSON, not in the key name. Reads validate shape; bad or unparsable data reads as empty and is never thrown. | The existing key is `rental.shortcuts` [Evidence: `useShortcuts.ts` `SHORTCUTS_KEY`], which has no version suffix, so the `rental.<area>` style is followed and the version lives in the value. Protects against corrupt storage. |
| D5 | Saved sort is out of scope for v1. Each status section renders its own PrimeVue `DataTable` with `sortable` columns (Evaluation, Strategy), so sort state is per table and not held in one place. [Evidence: `DealsView.vue` `<DataTable v-for sec in sections>`] | Saving sort would need a shared sort state; that is a larger change than the filters. A later phase can add it. |
| D6 | Board is the same `sections` computed rendered through the same per-section row template, with only the container CSS changed from stacked to side-by-side columns (each `section-<status>` element stays one section, so counts and row actions are the same code). Switched by a List/Board button group (`aria-pressed`). No drag-and-drop; moving a deal keeps the existing status select. [Assumption: the existing DataTable per section is reused inside each column; the plan confirms it fits at column width] | The owner asked for buttons, no library. Reuses `sections` so filters and counts match the list. |
| D7 | Applying a view replaces all filters at once and syncs `?leads=new` as today. The active view name shows until any filter, Starred or layout value differs from the applied view's saved values, then shows "Custom"; editing it back to equal the saved values shows the view name again (derived by comparison, not a flag). Opening Deals with no view applied shows "Custom" only if some filter is non-default, otherwise no view name. | One predictable action; the existing deep link from the bell keeps working. |
| D8 | Maximum 20 views and name length 1 to 40 characters, trimmed; names are unique, case-insensitive. [Assumption] | Keeps the control usable and storage small; numbers are my estimate. |
| D9 | The Starred filter and star toggle apply to deals in the current list (active or archived per the archived toggle). Stars on the other list are kept (D3). The "Starred" count is the number of starred deals in the current list after the other filters are ignored, shown on the Starred toggle label (for example "Starred (3)"); section headings keep their own per-status counts, which follow all active filters. | Same data the table already shows; no extra request. One pinned count scope makes it testable. |
| D11 | `archived` is the one saved-view field that needs a request. Apply order: (1) set search, Strategy, New, Starred, layout synchronously; (2) if the view's `archived` differs from `store.archived`, call `store.load(view.archived)` and await it; (3) announce "View X applied" only after the load succeeds. While loading, the existing "Loading..." / `store.loading` state shows and the view control is disabled. If the load fails, `store.error` shows the existing load-error message with Retry, the filters from step 1 stay set, the status line announces "View X applied, but the list could not be loaded", and Retry reloads with `view.archived` [Evidence: `store.load` sets `archived` first and does not throw; on failure it sets `error` and keeps old `items`]. | `archived` lives in the store, not in `DealsView`, and changes by network request. The order and failure state must be explicit. |
| D10 | Starring is not a deal change: it does not touch `revision`, `updated_at` or the activity log, and has no undo toast. | It is a local viewing preference. |

## Functional Requirements

### REQ-2101: Save the current filters as a named view

- Behavior: a "Save view" action asks for a name and stores the current filter state (D2) under that name.
- Acceptance criteria:
  - Saving with a valid name adds it to the Views list and selects it as active.
  - An empty, whitespace-only, over-length or duplicate name (D8) is rejected with an inline message and nothing is saved.
  - Saving at the 20-view limit shows a message and saves nothing.
  - Unknown stays distinct from explicit values: an empty search is stored as empty, not as a match-all flag.

### REQ-2102: Apply, rename and delete a view

- Behavior: choosing a view sets all filters at once (D7); rename and delete are offered per view.
- Acceptance criteria:
  - Applying a view sets search, Strategy, New, Starred, archived and layout, and the list matches those filters.
  - When the view's `archived` differs from the current one, apply follows D11: a loading state shows, then the matching list; on load failure the load-error message and Retry show and the status line says the list could not be loaded.
  - When `archived` is equal, apply makes no request.
  - After the user edits any filter, Starred or layout, the name shows "Custom"; setting it back to the saved values shows the view name again (D7).
  - `?leads=new` matches the New filter after apply; opening `/app/deals?leads=new` still works with no view.
  - Rename follows the REQ-2101 name rules; delete asks for confirmation and removes only that view.
  - If a saved Strategy value no longer exists in the strategy registry, apply sets Strategy to "all" and shows a message.
  - After any change the status line announces the result (for example "View Flip, active applied").

### REQ-2103: Star deals and filter to starred

- Behavior: each row has a star toggle; a "Starred" filter shows only starred deals and combines with search,
  Strategy and New (logical AND).
- Acceptance criteria:
  - The toggle is a button with `aria-pressed` and an accessible name that includes the deal name; it is at least
    `--target-min` tall and wide.
  - Toggling updates storage and the Starred count (D9: starred deals in the current list) at once, with no network request.
  - Stars survive an Active/Archived toggle: star a deal in Active, toggle Archived, star a deal there, toggle back; both stars are still set and storage holds both ids.
  - At the 500-id cap, starring shows a message and adds nothing; unstarring always works.
  - The starred state is shown by an icon change and text or a label, not color alone.
  - With Starred on and no starred deals, the list shows an empty message that names the filter.

### REQ-2104: List and Board layouts

- Behavior: a List/Board button group switches layout (D6). Board shows one column per pipeline status with the same
  rows and the same actions.
- Acceptance criteria:
  - Both layouts render the same `sections` computed, so for the same filters they show the same deals and the same per-status headings and counts; a unit test asserts the same ids and counts in both layouts.
  - Row actions (status select, Resume, Archive, star) come from the same row template in both layouts; a test finds each by its existing test id in Board.
  - The Board scrolls inside its own container and never widens the page at 320px (Phase 13 REQ-1405 pattern).
  - Existing test ids (`section-<status>`, `status-<id>`, `deals-search`, `deals-strategy-filter`) stay in List.
  - No drag handlers or new package; status moves use the status select.
  - Layout is part of a saved view (D2) and is also remembered on its own between visits under `rental.deals.layout` (D4); applying a view also updates that remembered value.

### REQ-2105: Safe storage

- Behavior: one frontend module reads and writes all three keys (D4) and is the only code that touches them.
- Acceptance criteria:
  - Unparsable, wrong-shape or wrong-version data reads as "no views", "no stars" and layout "list"; the view still renders.
  - If `localStorage` throws (private mode, quota), the UI works for the session and shows one non-blocking message
    that saving is unavailable.
  - Writes happen only on user action; reads never write.

## Non-Functional Requirements

### NFR-2101: No new dependency, route, API change or migration

- Behavior: no new package, route, API field, backend file, migration or stored deal data.
- Acceptance criteria: `package.json`, `package-lock.json`, `backend/` and the router are unchanged.

### NFR-2102: Accessibility

- Behavior: new controls follow the token design system and WCAG 2.2 AA.
- Acceptance criteria:
  - Keyboard-only use covers every new control; focus returns to the trigger after a dialog or confirm closes.
  - axe reports no violation on Deals at 320px and 1280px with Views open and the Board on.
  - New spacing, color and size values use existing tokens; the token-use test adds no baseline entry.

### NFR-2103: Non-regression

- Behavior: with no saved views and no stars, Deals looks and behaves as it does today.
- Acceptance criteria: existing Deals unit tests pass unchanged; no calculation or money value is computed or shown by
  the new code (ADR-6).

## Errors, Data, and State

- State: `search`, `strategyFilter`, `newOnly` stay in `DealsView.vue`; the storage module owns views, stars and the
  layout preference; `archived` stays in the evaluations store and changes only through `store.load` (D11). A store under `frontend/src/stores/` may wrap it [Assumption: the plan picks module or store].
- Stored shape: `rental.deals.views` = `{ version: 1, views: [{ name, search, strategy, newOnly, starredOnly, archived, layout }] }`;
  `rental.deals.stars` = `{ version: 1, ids: string[] }`; `rental.deals.layout` = `{ version: 1, layout: "list" | "board" }`.
- Errors: invalid names and the limit show inline messages; storage failure shows one message (REQ-2105). No API call
  is added, so no `ResponseEnvelope` handling changes.
- Privacy: nothing leaves the browser; names are user text and are rendered as text, never as HTML.

## Financial Constraints

- Formulas: none. The feature adds no calculation and displays no money value.
- Units and periods: not applicable.
- Defaults and benchmarks: unchanged.
- Estimate and disclaimer requirements: unchanged; Deals already presents analysis as decision support.

## Testing and Validation

- Unit (Vitest): the storage module (valid, corrupt, wrong version, throwing storage, limits, duplicate
  names, star cap, stars kept across Active/Archived toggle, layout key); `DealsView` (save, apply, rename, delete, star toggle, Starred filter combined with others, layout toggle,
  stale strategy on apply, apply with differing `archived` including a failed load, Custom versus view name, Starred count scope, Board and List show the same ids and counts).
- Frontend (from `frontend/`): `type-check`, `lint`, `test:unit`, `build`.
- E2E and browser look are not run by this spec's author; the owner or a later task runs the isolated e2e run
  (never the owner's ports or database).
- Root and backend `pytest` pass unchanged.

## Risks and Open Questions

- Data is per browser (D1); clearing site data loses views and stars. Accepted for a local-first single-user app.
- Stars are keyed by id; a duplicated deal is a new id and starts unstarred. Confirm that is wanted.
- The Board at 320px may be cramped; REQ-2104 keeps it inside its own scroll container.
- Open: should the active view persist across visits (auto-apply the last one)? Default here is no.
- Open: is a backend-persisted favorite wanted later (needs a migration and its own spec)?
- [Assumption] A "Starred" filter plus 20 views is enough for one owner; the limits are unvalidated.
