# Phase 7 Workspace Shell and Route Re-home Implementation Plan

## Goal

Move every current screen under `/app/*`, redirect the old paths, and build the
workspace shell (top bar, grouped navigation, page header, breadcrumbs) with no
behavior change to calculations, API or data.

## Source Specification

- `docs/specs/phase-7-workspace-shell-spec.md` (REQ-801 to REQ-808, NFR-801,
  NFR-802). Status: approved by the owner on 2026-12-27; implemented, pending acceptance (e2e not run).

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `frontend/src/router/index.ts` | `/app` route tree, stable names, legacy redirects, step guard on the new path | Modify |
| `frontend/src/router/legacyRedirects.ts` | Table of old to new paths and the redirect function | Create |
| `frontend/src/workspaceNav.ts` | Navigation registry: entries, statuses, "+ New" entries | Create |
| `frontend/src/components/AppShell.vue` | Top bar, sidebar from the registry, crumbs | Modify |
| `frontend/src/components/TopBar.vue` | Brand, search button, "+ New" menu, bell, account menu | Create |
| `frontend/src/components/PageHeader.vue` | Title, chips, actions slot | Create |
| `frontend/src/App.vue` | Use `PageHeader` for deal routes in place of the evaluation-header strip | Modify |
| `frontend/src/views/PropertiesView.vue` | Renamed to `DealsView.vue`; Deals copy, `?leads=new`, import link, no embedded import | Rename and modify |
| `frontend/src/views/ImportView.vue` | Hosts `CrmImport` at `/app/deals/import` | Create |
| `frontend/src/views/HomeView.vue`, `EvaluateNewView.vue`, `EvaluationStepView.vue`, `SettingsView.vue` | Updated links and copy | Modify |
| `frontend/src/components/CrmImport.vue`, `CommandPalette.vue`, `ShortcutHelp.vue` | Updated paths and labels | Modify |
| `frontend/src/composables/useShortcuts.ts` | New paths and labels, same keys | Modify |
| `frontend/src/**/__tests__/*`, `frontend/e2e/*.spec.ts` | Old paths and "My Properties" updated; new tests | Modify and create |
| `docs/specs/README.md`, `docs/plans/README.md`, roadmap, `README.md`, `frontend/README.md`, UX spec amendment note | Index rows, decision row, route references | Modify |

## Ordered Tasks

### Task 1: Route tree and legacy redirects

- Requirements: REQ-801, REQ-802, REQ-808.
- Dependencies: owner approval of the spec.
- Files: `router/index.ts`, `router/legacyRedirects.ts`, a new router unit test.
- Steps:
  1. Write the table-driven router test first: each row of the REQ-801 table
     resolves to the named route, each REQ-802 row redirects with params, query and
     hash kept, `/app/deals/new` is not a deal id, and an invalid step is rejected.
  2. Add the `/app` routes with the names from REQ-801. Register fixed paths before
     `:id` routes. Keep lazy-loaded views.
  3. Add `legacyRedirects.ts` and register each old path as a redirect record that
     uses a function returning `{ path, query, hash }`.
  4. Keep the existing global step guard, keyed on the new route name.
  5. Update every hard-coded path in `src` to the new tree (search the old
     prefixes `/evaluate`, `/properties`, `/compare`, `/evaluations/`, `/settings`
     in `frontend/src`; the API client's `/evaluations` calls are API paths and do
     not change).
- Tests and expected results: router test passes. `test:unit` passes after the
  path updates in existing tests. Searching `frontend/src` for the old prefixes
  returns only the redirect table and API client paths.

### Task 2: Navigation registry and sidebar

- Requirements: REQ-803.
- Dependencies: Task 1.
- Files: `workspaceNav.ts`, `AppShell.vue`, `AppShell.spec.ts`.
- Steps:
  1. Write the registry with the statuses of the REQ-803 table. Entries expose id,
     label, path, section, status and optional children.
  2. Render the sidebar from the registry: links for `live`, non-links with "Not
     yet available" for `planned`, nothing for `hidden`. Show the Deals children
     only while a Deals route is active. Keep the lead badge, its accessible name
     ("Deals, N new leads") and the live region.
  3. Tests: labels and states, no links for planned entries, hidden entries absent,
     `aria-current` on the active section, the badge name.
- Tests and expected results: updated `AppShell.spec.ts` passes.

### Task 3: Top bar

- Requirements: REQ-804, REQ-807.
- Dependencies: Task 2.
- Files: `TopBar.vue`, `AppShell.vue`, `useShortcuts.ts`, `CommandPalette.vue`,
  `ShortcutHelp.vue`, tests.
- Steps:
  1. Build `TopBar.vue` with the controls of REQ-804. Use PrimeVue `Menu` in popup
     mode for "+ New" and the account menu. The search button calls the existing
     palette open function. The bell reads the lead notifications store.
  2. Mount it in `AppShell.vue` and keep the mobile menu button.
  3. Point palette commands, deal jump targets and the `g` shortcuts at the new
     paths. Keys stay. Labels change as in REQ-807.
  4. Tests: control names, keyboard open and Escape close, bell count and no badge
     at zero, the search button opens the palette, shortcut targets.
- Tests and expected results: new and updated unit tests pass.

### Task 4: Page header, breadcrumbs, Deals page and import route

- Requirements: REQ-805, REQ-806.
- Dependencies: Task 3.
- Files: `PageHeader.vue`, `App.vue`, `AppShell.vue` (crumbs), `DealsView.vue`
  (renamed with `git mv`), `ImportView.vue`, `HomeView.vue`,
  `EvaluateNewView.vue`, `EvaluationStepView.vue`, `CrmImport.vue`, tests.
- Steps:
  1. `git mv PropertiesView.vue DealsView.vue` and update the router import and all
     references.
  2. Build `PageHeader.vue`. Use it for deal routes with the deal name, strategy
     label chip and the existing save status. Remove the old strip from `App.vue`.
  3. Rebuild the crumbs per REQ-805. The deal crumb falls back to "Deal" while the
     name loads.
  4. Rename user-visible strings per REQ-806. Move `CrmImport` into `ImportView`.
     The Deals page gets a link to it, and a successful import offers a link back.
  5. Read `?leads=new` on mount to set the existing filter.
  6. Tests: header and crumb text per deal route, the fallback, the leads query,
     the import view, and no remaining "My Properties" string in `src`.
- Tests and expected results: all unit tests pass. A search for "My Properties" in
  `frontend/src` returns nothing.

### Task 5: E2E specs, docs and verification

- Requirements: NFR-801, NFR-802, and acceptance evidence for all REQs.
- Dependencies: Tasks 1 to 4.
- Files: the 20 e2e specs that use old paths, `a11y.spec.ts`, `shell.spec.ts`, docs.
- Steps:
  1. Update the e2e specs to the new paths and labels. Add one redirect journey
     (old bookmark to new URL, query kept). Extend `a11y.spec.ts` for the top bar
     and the open "+ New" menu. Do not run e2e: it would write to the owner's
     database. The owner runs it.
  2. Docs: index rows in both READMEs, a roadmap decision row (C28: re-home under
     `/app`, supersedes the first C9 row) and the Task 4 ordering note (shell
     before the Flip spec), route examples in `README.md` and `frontend/README.md`,
     and a short amendment note in the UX spec listing `settings/integrations`.
  3. Mark the spec and plan "implemented, pending acceptance".
- Tests and expected results: see Release Verification.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-801 | 1 | Router test, route table |
| REQ-802 | 1, 5 | Table-driven redirect test, e2e redirect journey |
| REQ-803 | 2 | `AppShell.spec.ts` |
| REQ-804 | 3, 5 | Top bar tests, `a11y.spec.ts` |
| REQ-805 | 4 | Header and crumb tests |
| REQ-806 | 4 | Deals, import and query tests, string search |
| REQ-807 | 3 | Shortcut and palette tests |
| REQ-808 | 1 | Redirect test, settings view test |
| NFR-801 | 5 | Empty diff under `backend/` and for `package*.json`, suite counts unchanged |
| NFR-802 | 3, 5 | Keyboard tests, axe checks (owner runs e2e) |

## Release Verification

- Exact commands, from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`,
  `NODE_USE_SYSTEM_CA=1 npm run lint`, `NODE_USE_SYSTEM_CA=1 npm run test:unit`,
  `NODE_USE_SYSTEM_CA=1 npm run build`. From the repo root: `pytest tests/`. From
  `backend/`: `pytest tests/`.
- Expected results: all clean. Root 30 passed. Backend 1431 passed, 1 xfailed
  (unchanged). Frontend unit count is at least 384 plus the new tests.
- Data or migration checks: none.
  `git diff main --stat -- backend frontend/package.json frontend/package-lock.json`
  is empty.
- Searches that must come back clean: the old route prefixes outside the redirect
  table, API client and docs; and "My Properties" in `frontend/src` and
  `frontend/e2e`.
- Manual: open `/app/deals/<id>/income` directly (dev server and `vite preview`)
  and an old bookmark.
- Owner acceptance: the owner runs `NODE_USE_SYSTEM_CA=1 npm run test:e2e` from
  `frontend/` with servers stopped and a temporary database.
