# Phase 7 Workspace Shell and Route Re-home Specification

## Status

Approved by the owner on 2026-12-27. It is spec 1 of the Phase 7 work and must merge
before the Flip spec. Implemented, pending acceptance (e2e not run: the owner runs the e2e suite and the manual deep-link check).

It implements the owner's direction of 2026-12-27: the workspace of
`docs/specs/platform/ux-routes-flows-spec.md` section 3.2 is required, and the
current screens and routes must fit inside its route tree, as sub-routes of the main
routes such as Deals. It supersedes the first C9 row of the roadmap ("current routes
stay, no redirects") and answers the open sub-question left by C15 (old URLs
redirect). It must merge before the Flip, Wholesale and STR specs, because each of
them adds routes and navigation.

## Problem and Goals

The platform UX spec defines one workspace under `/app/*` with a top bar, a
domain-grouped left navigation, breadcrumbs, a page header and a context-aware
"+ New" menu. The app today has a flat route set (`/evaluate/new`, `/properties`,
`/compare`, `/evaluations/:id/:step`, `/settings`), a sidebar with five links and
three "not yet available" items, and no top bar. The screen called "My Properties"
is really the deal pipeline, and the spec reserves `/app/properties` for owned
properties.

Goals:

- Put every current screen under `/app/*`, following the route tree of the UX spec
  (sections 4.3 and 4.6), so later specs add routes beside them instead of
  reorganizing again.
- Build the shell of section 3.2 that the local product can use: top bar, grouped
  navigation, breadcrumbs, page header, "+ New" menu, notification bell.
- Rename the deal list from "My Properties" to "Deals".
- Keep every existing behavior, calculation, API shape and snapshot unchanged.
  Old URLs keep working through redirects.

## Scope

### In scope

- The `/app` route tree for all current screens, with stable route names (REQ-801).
- Redirects from every old path (REQ-802).
- A navigation registry and a rebuilt sidebar (REQ-803).
- A top bar with the command palette trigger, a "+ New" menu, a bell for lead
  notifications and an account menu (REQ-804).
- A shared page header and new breadcrumbs (REQ-805).
- The Deals rename, the import route and the new-leads filter by URL (REQ-806).
- Shortcut and palette updates (REQ-807), and the settings route (REQ-808).

### Out of scope

- Organizations, roles and the org switcher (roadmap C14), and role-based
  navigation. Navigation visibility is a code-level registry, not a permission.
- Any behavior for Listings, Leasing, Stays, Rent & Ledger, Maintenance, Sales,
  Portfolio, Inbox, Reports and Market. Amended 2026-12-27: they show in the sidebar
  and open a placeholder page only (REQ-809). Each module's real screens arrive
  with its own spec.
- New deal routes: `/app/deals/:id` (the redirect), `quick`, `results`,
  `scenarios`, `sensitivity`, `projections`, `comps`, `report` and
  `/app/deals/settings`. Each arrives with its own spec.
- Collapsing the sidebar to icons at the `lg` breakpoint. It needs an icon set and
  no icon library is installed (roadmap C7). The mobile drawer stays.
- The optional right rail, dark mode, a chart library and any new dependency.
- Any backend change. API paths stay `/api/v1/evaluations/...`.

## Users and Scenarios

The single local user opens `/app`, sees the shell, goes to Deals, opens a deal,
walks its steps, reads its history, compares deals, imports a CRM file and changes
provider settings. A user with an old bookmark such as `/evaluations/<id>/income`
lands on `/app/deals/<id>/income`. A user clicking the bell goes to the Deals list
filtered to new leads.

## Assumptions and Decisions

- Decided by the owner on 2026-12-27: old URLs redirect, the base path is `/app`
  with `/` redirecting to it, provider keys and webhook settings live at
  `/app/settings/integrations`, and there is no behavior change.
- The Deals rename follows the UX spec: `/app/deals` is the pipeline,
  `/app/properties` is reserved for owned properties (a later spec, after
  "Convert to property").
- [Assumption] The dev server and `vite preview` already serve `index.html` for
  unknown paths (history-mode fallback), so deep links under `/app` need no server
  change. The plan verifies this by a manual load of a deep link.
- [Assumption] No code outside the frontend builds URLs to the old paths. A search
  of `backend/app` found none.

## Functional Requirements

### REQ-801: Workspace route tree

- Behavior: All screens live under `/app`. Route names are stable identifiers that
  later specs build on.

  | Path | Name | Screen |
  | --- | --- | --- |
  | `/app` | `home` | Home |
  | `/app/deals` | `deals` | Deal pipeline (today's My Properties list) |
  | `/app/deals/new` | `deal-new` | New evaluation (strategy picker) |
  | `/app/deals/compare` | `deals-compare` | Compare |
  | `/app/deals/import` | `deals-import` | CRM import |
  | `/app/deals/:id/history` | `deal-history` | History |
  | `/app/deals/:id/history/:kind/:recordId` | `deal-snapshot` | Saved record |
  | `/app/deals/:id/activity` | `deal-activity` | Activity |
  | `/app/deals/:id/:step` | `deal-step` | Wizard step (the seven existing steps) |
  | `/app/settings/integrations` | `settings-integrations` | Provider key, webhook, shortcuts |
  | any other path | `not-found` | Not found |

  Fixed paths (`new`, `compare`, `import`, `history`, `activity`) win over `:id` and
  `:step`. An invalid `:step` is still rejected by the existing guard, now on the
  new path.
- Acceptance criteria: each row resolves to its screen. `/app/deals/new` is not
  parsed as a deal id. `/app/deals/<id>/bogus` shows the same result as the invalid
  step case today.

### REQ-802: Legacy redirects

- Behavior: Every old path replaces itself with its new path, keeping path
  parameters, query string and hash. The redirect uses history replace, so the Back
  button does not loop.

  | Old | New |
  | --- | --- |
  | `/` | `/app` |
  | `/evaluate/new` | `/app/deals/new` |
  | `/properties` | `/app/deals` |
  | `/compare` | `/app/deals/compare` |
  | `/evaluations/:id/history` | `/app/deals/:id/history` |
  | `/evaluations/:id/history/:kind/:recordId` | `/app/deals/:id/history/:kind/:recordId` |
  | `/evaluations/:id/activity` | `/app/deals/:id/activity` |
  | `/evaluations/:id/:step` | `/app/deals/:id/:step` |
  | `/settings` | `/app/settings/integrations` |
  | `/app/settings` | `/app/settings/integrations` |

- Acceptance criteria: a unit test for each row, including a query string
  (`/compare?ids=a&ids=b&metric=cash_on_cash`). The compare view receives the same
  query it received before.

### REQ-803: Navigation registry and sidebar

- Behavior: One registry module lists the navigation entries. Each entry has an id,
  label, target path, section and a status of `live`, `planned` or `hidden`. The
  sidebar renders from it. `live` entries are links, `planned` entries are links to
  a "Coming soon" placeholder page (amended 2026-12-27, REQ-809), `hidden` entries do
  not render.

  | Entry | Status now |
  | --- | --- |
  | Home | live |
  | Deals | live, with sub-entries Pipeline, New analysis, Compare, Import (live) and Market (planned) |
  | Portfolio, Inbox, Reports | planned |
  | Listings, Leasing, Stays, Rent & Ledger, Maintenance, Sales | planned (amended 2026-12-27; were hidden) |
  | Settings | live |

  The sub-entries of Deals show only while a Deals route is active. The current
  section link carries `aria-current="page"`. The unread-lead badge and its
  accessible name move from "My Properties" to "Deals".
- Acceptance criteria: nav labels and states match the table. Planned items are
  links to their placeholder route (REQ-809). Hidden items are absent from the DOM. The lead badge and its
  `aria-label` ("Deals, N new leads") still appear when unread leads exist.

### REQ-804: Top bar

- Behavior: A top bar spans the page above the sidebar and content. It holds, left
  to right: the brand, a "Search or jump…" button that opens the existing command
  palette, a "+ New" menu, a notification bell, and an account menu.
  - "+ New" lists "Deal analysis" (goes to `/app/deals/new`). Entries come from the
    same registry, so later modules add entries without editing the bar.
  - The bell shows the unread-lead count from the existing lead notifications
    store, and goes to `/app/deals?leads=new`. Its accessible name states the count.
    The existing live-region announcement of new leads stays.
  - The account menu lists "Settings" and "Keyboard shortcuts" (opens the existing
    help dialog). It has no sign-in or sign-out entry, because the app has no login
    today.
  - Menus use PrimeVue `Menu` (popup), are keyboard operable and close on Escape.
- Acceptance criteria: each control is reachable by keyboard and has an accessible
  name. The search button opens the same palette as `Ctrl/Cmd+K`. With zero unread
  leads the bell has no badge. The mobile menu button and drawer still work below
  `md`.

### REQ-805: Page header and breadcrumbs

- Behavior: A `PageHeader` component renders the page title, optional chips and an
  optional actions slot. Deal routes (`deal-step`, `deal-history`, `deal-snapshot`,
  `deal-activity`) show the deal name as the title with the strategy label chip and
  the existing save status where it is shown today, replacing the current
  "evaluation header" strip. Breadcrumbs read `Home › Deals › <deal name> ›
  <section>`, where the section is the step label, "History", "Saved record" or
  "Activity". Other routes show `Home › <page>` (for example `Home › Deals › Compare`).
  The deal name crumb links to the deal's current step.
- Acceptance criteria: the header and crumbs render the names above for each deal
  route. A deal whose name has not loaded yet shows "Deal" in the crumb, never a
  blank or an id.

### REQ-806: Deals rename, import route and leads filter

- Behavior:
  - Every user-visible "My Properties" becomes "Deals", and "Evaluate Property"
    becomes "New analysis" (nav, crumbs, palette, home, headings, links and the
    archived-deal message).
  - CRM import moves out of the list page to `/app/deals/import`. The Deals page
    keeps a link to it. A successful import offers a link back to Deals.
  - `?leads=new` on `/app/deals` turns on the existing "New" filter, and the filter
    button keeps working and reflects the query.
- Acceptance criteria: no user-visible "My Properties" string remains except in old
  specs. Opening `/app/deals?leads=new` shows only new leads. The import screen
  behaves as the embedded component did (same results, same errors).

### REQ-807: Palette and shortcuts

- Behavior: Palette commands, deal jump targets and the `g` shortcuts navigate to
  the new paths. Shortcut keys are unchanged (`n`, `g h`, `g p`, `g c`, `g s`); only
  labels change ("Deals" for `g p`).
- Acceptance criteria: each command and shortcut lands on its new path and the help
  dialog shows the new labels.

### REQ-808: Settings route

- Behavior: The existing settings screen is served at `/app/settings/integrations`.
  A sub-navigation inside Settings is not built until a second section exists.
- Acceptance criteria: the provider settings, webhook and shortcut toggle work at
  the new path and the old `/settings` redirects.

### REQ-809: Placeholder module routes (amendment, 2026-12-27)

- Behavior: Each `planned` registry entry has a route that renders one shared
  "Coming soon" page inside the shell. Routes: `/app/portfolio`, `/app/inbox`,
  `/app/reports`, `/app/listings`, `/app/leasing`, `/app/stays`, `/app/rent`,
  `/app/maintenance`, `/app/sales` and `/app/market`. The page has an `h1` with the
  module name and one sentence saying it is not built yet. It has no data, no
  actions and no API calls. Breadcrumbs read `Home › <module>`; Market reads
  `Home › Deals › Market` and keeps the Deals sub-navigation. The sidebar entry is a
  link marked with a "Coming soon" label, and carries `aria-current="page"` on its
  route. Unknown `/app/*` paths still render Not found.
- Acceptance criteria: every route above renders its module name as the `h1`. The
  nine top-level entries and the Market sub-entry are links. No request goes to the
  API from these pages. Adding a module later means changing its entry to `live`
  and its route to a real view.
- Traces to: the owner's request of 2026-12-27 to see all modules in the route tree.

## Non-Functional Requirements

### NFR-801: No behavior change

- Behavior: Calculations, API paths and payloads, snapshots and the database are
  untouched. No dependency is added or changed.
- Acceptance criteria: `git diff` shows no change under `backend/` and no change to
  `package.json` or `package-lock.json`. All backend and root tests still pass with
  the same counts.

### NFR-802: Accessibility and responsiveness

- Behavior: The shell keeps the skip link, a labeled `Primary` navigation, a
  labeled `Breadcrumb` navigation and the `main` landmark. The sidebar stays a
  drawer below `md`. Menus meet the keyboard rules of REQ-804.
- Acceptance criteria: the existing axe checks (`a11y.spec.ts`) include the top bar
  and the open "+ New" menu and report no serious or critical violation.

## Errors, Data, and State

- No new stored data. The lead filter lives in the URL query, the sidebar open
  state stays component-local.
- A stale bookmark that matches no old or new pattern shows the Not found page, as
  today.
- Deal routes keep today's behavior for unknown ids and archived deals.

## Financial Constraints

- Formulas: none touched.
- Units and periods: none touched.
- Defaults and benchmarks: none touched.
- Estimate and disclaimer requirements: unchanged. Existing disclaimers move with
  their screens.

## Testing and Validation

- Unit: a router test for REQ-801 and REQ-802 (table-driven), nav registry and
  sidebar rendering (REQ-803), top bar controls and menus (REQ-804), page header and
  crumbs (REQ-805), the leads query filter and import route (REQ-806), shortcut and
  palette targets (REQ-807).
- Existing unit tests that mention old paths or "My Properties" update to the new
  ones. A test that fails for any other reason is a regression and is fixed in the
  code, not the test.
- E2E: the 20 e2e specs that use old paths update to the new ones. Old-path e2e
  coverage reduces to one redirect journey. The agent cannot run e2e (it would write
  to the owner's real database). The owner runs the suite with servers stopped.
- Manual: load `/app/deals/<id>/income` directly in the dev server and in
  `vite preview`, and open an old bookmark.
- Commands: from `frontend/`, `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`,
  `test:unit`, `build`. From the repo root, `pytest tests/`. From `backend/`,
  `pytest tests/`.

## Risks and Open Questions

| Risk | Mitigation |
| --- | --- |
| 47 frontend files and 20 e2e specs reference old paths, so a missed link breaks a journey | A repo search for each old prefix in the verification step must return only the redirect table and its test |
| E2E specs cannot be run by the agent | The owner runs them before the work counts as accepted |
| "Deals" for the list and `g p` for the shortcut look inconsistent | Keys are kept to avoid a behavior change. A later spec may add `g d` |
| The registry grows into a permission system | It stays a plain list of statuses until organizations exist (C14) |
| Icon collapse at `lg` is a spec item we skip | Out of scope until an icon decision (C7). Recorded here so it is not lost |

Open questions: none that block approval. Provider and webhook settings are placed
under `integrations` by owner decision. The UX spec has no section for them, so the
UX spec gains a short amendment note listing it.
