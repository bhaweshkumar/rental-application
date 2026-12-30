# Unit M1B: Leasing hub screen and nav

- Goal: build /app/leasing per docs/specs/phase-35-leasing-hub-spec.md (REQ-3503, REQ-3504, NFR-3502). Plan Task B: docs/plans/2026-12-29-phase-35-leasing-hub.md. Backend is built in parallel by M1A; code against the spec's API Contract and mock the API in unit tests.
- Scope files (only these may change): frontend/src/api/client.ts, frontend/src/views/LeasingView.vue (new), frontend/src/views/__tests__/LeasingView.spec.ts (new), frontend/src/router/index.ts, frontend/src/workspaceNav.ts, and existing frontend unit specs that assert Leasing is a placeholder (e.g. frontend/src/components/__tests__/AppShell.spec.ts)
- Acceptance criteria:
  - Every behavior in plan Task B step 1 has a test that failed first.
  - Phase 30 components/tokens and the Phase 34 nav only; .table-wrap scroll region with tabindex=0, role=region, aria-label (as ReportsView.vue); no new dependency; no page overflow at 320 px.
  - module-leasing route name kept; Leasing nav entry live; ModulePlaceholderView no longer serves /app/leasing.
  - Stale responses ignored; search debounced; summary and list fail independently with retry.
- Test command: cd frontend && NODE_USE_SYSTEM_CA=1 npm run type-check && NODE_USE_SYSTEM_CA=1 npm run lint && NODE_USE_SYSTEM_CA=1 npm run test:unit && NODE_USE_SYSTEM_CA=1 npm run build
- Depends on: -
- needs-human: no
- Definition of done: criteria met, test command green, reviewer APPROVE. Do not run e2e (ports collide with other worktrees).
