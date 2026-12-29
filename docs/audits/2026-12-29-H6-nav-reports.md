# H6 audit: reports, navigation, shell, command palette (2026-12-29)

Method: code read of router, `workspaceNav.ts`, AppShell, TopBar, CommandPalette, ReportsView, ReportView, NotFoundView against existing specs and unit tests. Static review plus the test suites; no live browser session.

## Verified working
- Every `NAV` entry (live and planned, children included) has a route; planned entries map to the shared placeholder (`PLANNED_ENTRIES`).
- Legacy redirects keep params, query and hash; `/app/settings` redirects to integrations.
- Unknown path hits `not-found` (catch-all last); unknown deal step is replaced with `property` (global guard, so back does not loop).
- Section link carries `aria-current="page"`; a sub-entry carries `"true"`; mobile menu closes on route change.
- ReportsView: loading, error with Retry, empty, no-analysis rows ("Not available"), ids URL-encoded.
- ReportView: 404 vs generic error split; reloads on deal or `?analysis=` change.
- Palette: focus trap on Tab, arrow/Enter/Escape, archived-mode and load-error messages, focus return.

## Defects fixed
1. Palette opened `/app/deals/<id>/<step>` with an unencoded id, so an id containing `/`, `?` or `#` navigated to the wrong route. Test: `H6 palette deep link > encodes the deal id when opening an evaluation` (`frontend/src/components/__tests__/H6Palette.spec.ts`). Failed first with `expected 'a' to be 'a/b?c'`. Fix: `encodeURIComponent` in `CommandPalette.vue`. Real ids are UUIDs, so practical impact is low.

## Defects not fixed
1. Sidebar "Pipeline" sub-entry is not marked current on deal routes missing from `DEAL_ROUTES` in `frontend/src/workspaceNav.ts`: `deal-comps`, `deal-sensitivity`, `deal-attachments`, `deal-inspection`, `deal-scenarios`, `deal-actuals`, `deal-quick`, `deal-settings`. On those pages the Deals section is highlighted but no sub-entry is. Not fixed: `workspaceNav.ts` is outside H6 scope. Fix is adding those names to `DEAL_ROUTES` plus a test in AppShell.spec.ts.
2. Breadcrumbs on the sub-routes above in AppShell are correct only for `deal-*` names; `module-deals-market` shows `Home / Market`, not `Home / Deals / Market`, since its crumb path skips Deals. Left as is (behavior choice, not a spec violation found).

## Improvement suggestions (ranked)
1. (S) Fix the `DEAL_ROUTES` gap above.
2. (S) Derive `DEAL_ROUTES` from `routes` with `meta.section === 'deals'` so new deal routes cannot be missed.
3. (S) Add Reports and Listings to `NAV_COMMANDS` / `G_TARGETS`; the palette cannot reach them by command today.
4. (M) Palette: filter evaluations by address as well as name.
5. (M) Move focus to the `h1` on route change for screen-reader users.
