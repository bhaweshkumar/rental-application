# Unit M1C: Leasing hub journey, scan, docs

- Goal: REQ-3504 docs and REQ-3505 journey. Plan Task C: docs/plans/2026-12-29-phase-35-leasing-hub.md.
- Scope files (only these may change): frontend/e2e/phase35-leasing-hub.spec.ts (new), frontend/e2e/phase34-nav.spec.ts, docs/README.md, docs/specs/phase-32-leasing-module-spec.md
- Acceptance criteria: journey per spec REQ-3505 passes alone and cleans up created records; /app/leasing added to the phase34 axe and overflow page list; docs index and Phase 32 cross-link updated.
- Test command: cd frontend && NODE_USE_SYSTEM_CA=1 npx playwright test e2e/phase35-leasing-hub.spec.ts e2e/phase34-nav.spec.ts --workers=1 (ports 4173 and 8000 must be free)
- Depends on: M1A, M1B
- needs-human: no
- Definition of done: criteria met, test command green, then coordinator runs the full serial e2e; reviewer APPROVE.
