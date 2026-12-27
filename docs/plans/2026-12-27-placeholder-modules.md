# Placeholder Module Routes Implementation Plan

## Goal

Show every planned module in the sidebar and give each a route that renders a shared
"Coming soon" page inside the shell. No module behavior, no backend change.

## Source Specification

- `docs/specs/phase-7-workspace-shell-spec.md`, REQ-809 (amendment of 2026-12-27) and
  the amended REQ-803. Status: approved by the owner's instruction "B" on 2026-12-27.

## Tasks

### Task 1: Registry, route and view (REQ-803, REQ-809)

- `frontend/src/workspaceNav.ts`: change Listings, Leasing, Stays, Rent & Ledger,
  Maintenance and Sales from `hidden` to `planned`. Give every `planned` entry
  `routes: ['module-<id>']`. Export `PLANNED_ENTRIES`, the flat list of planned
  entries including the Market child.
- `frontend/src/views/ModulePlaceholderView.vue`: `h1` with `route.meta.title` and one
  sentence. No API calls.
- `frontend/src/router/index.ts`: one route per planned entry, name `module-<id>`,
  before `not-found`. Market has `meta.section: 'deals'`.
- `frontend/src/components/AppShell.vue`: planned entries render as `RouterLink` with a
  "Coming soon" label; the current planned entry gets `aria-current="page"`.

### Task 2: Tests and docs

- Update `AppShell.spec.ts` (links, labels, aria-current, Market under Deals) and
  `e2e/shell.spec.ts` (planned items are links to a placeholder page; the owner runs
  e2e). Add a router test that each placeholder path resolves and renders its name,
  and that `/app/unknown` is still Not found.
- Update the `README.md` route list if it names the planned modules.

### Verification

From `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`,
`build`. `git diff main --stat -- backend frontend/package.json frontend/package-lock.json`
is empty.
