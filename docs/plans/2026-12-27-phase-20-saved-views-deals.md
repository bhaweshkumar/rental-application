# Phase 20 Saved Views on Deals Implementation Plan

## Goal

Save, apply, rename and delete named Deals filter views; star deals and filter to starred; offer a List/Board layout.
All state stays in `localStorage`. No backend, route, dependency or migration change.

## Source Specification

- `docs/specs/phase-20-saved-views-deals-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `frontend/src/dealsViews.ts` | Only code that touches the three `rental.deals.*` keys; validation and safe fallback | Create |
| `frontend/src/__tests__/dealsViews.spec.ts` | Storage module unit tests | Create |
| `frontend/src/views/DealsView.vue` | Views control, star toggle, Starred filter, List/Board layout | Modify |
| `frontend/src/views/__tests__/DealsViews.spec.ts` | View unit tests for the new behavior | Create |
| `frontend/e2e/phase20-saved-views.spec.ts` | Main journey and axe at 320px and 1280px | Create |

## Ordered Tasks

### Task 1: Storage module

- Requirements: REQ-2105, D2, D3, D4, D8
- Dependencies: none
- Files: `frontend/src/dealsViews.ts`, `frontend/src/__tests__/dealsViews.spec.ts`
- Steps: write failing tests; add read/write functions for views, stars (cap 500) and layout; name validation (1 to 40 trimmed, unique case-insensitive, max 20); writes return false when storage throws.
- Tests and expected results: corrupt, wrong-shape, wrong-version and throwing storage read as empty/list; limits and duplicates rejected; reads never write.

### Task 2: Save, apply, rename, delete views

- Requirements: REQ-2101, REQ-2102, D7, D11
- Dependencies: Task 1
- Files: `DealsView.vue`, `DealsViews.spec.ts`
- Steps: Views panel with inline name entry and inline delete confirm; apply order per D11; Custom versus view name by comparison; stale strategy message; status-line announcements.
- Tests and expected results: save and reject cases; apply with equal and differing `archived` (including failed load); Custom/name derivation; `?leads=new` sync.

### Task 3: Stars and Starred filter

- Requirements: REQ-2103, D3, D9, D10
- Dependencies: Task 1
- Files: `DealsView.vue`, `DealsViews.spec.ts`
- Steps: star button per row (`aria-pressed`, name includes deal, visible text), Starred toggle with count, AND with other filters, empty message.
- Tests and expected results: stars survive Active/Archived toggle; cap message; no network call on toggle.

### Task 4: List and Board layouts

- Requirements: REQ-2104, D6
- Dependencies: Tasks 1 and 2
- Files: `DealsView.vue`, `DealsViews.spec.ts`
- Steps: List/Board button group; Board changes only the container CSS (own scroll container); layout saved with views and under `rental.deals.layout`.
- Tests and expected results: same ids and counts in both layouts; existing test ids present in Board.

### Task 5: Non-regression, accessibility, e2e

- Requirements: NFR-2101, NFR-2102, NFR-2103
- Dependencies: Tasks 1 to 4
- Files: `frontend/e2e/phase20-saved-views.spec.ts`
- Steps: e2e journey and axe (Views open, Board on, 320px and 1280px) run only through an isolated config; run full frontend and backend checks. `--target-min` does not exist on this base (Phase 13 not merged) so new controls use `var(--space-5)` for min size [Assumption: swap to the token when Phase 13 lands].
- Tests and expected results: existing Deals specs unchanged and green; token-use baseline unchanged.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2101 | 2 | `DealsViews.spec.ts` save cases |
| REQ-2102 | 2 | apply/rename/delete cases |
| REQ-2103 | 3 | star and Starred cases |
| REQ-2104 | 4 | layout cases |
| REQ-2105 | 1 | `dealsViews.spec.ts` |
| NFR-2101 | 5 | `git diff` shows package*.json, backend, router untouched |
| NFR-2102 | 5 | e2e axe |
| NFR-2103 | 5 | existing Deals specs and token-use test |

## Release Verification

- Exact commands: from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`; `cd backend && .venv/bin/python -m pytest tests -q`; root `pytest tests -q`.
- Expected results: all pass; e2e specs of this phase pass on the isolated config.
- Data or migration checks: none; no migration.
