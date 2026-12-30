# Documentation Index

## Contents

- [product/](product/north-star.md): product north star (purpose, primary user, outcome metric).
- [requirements/](requirements/README.md): original product requests and requirements.
- [specs/](specs/README.md): approved and proposed specifications, templates.
  - [specs/platform/](specs/platform/README.md): proposed larger-platform package (goals, UX, MCP). Not yet reconciled with the current app.
  - [specs/templates/](specs/templates/spec-template.md): specification template.
- [plans/](plans/README.md): implementation plans traced to specs.
  - [plans/templates/](plans/templates/plan-template.md): plan template.
  - [Platform roadmap reconciliation](plans/2026-12-25-platform-roadmap.md): draft; conflict audit for the platform package.
- Phase 35 [Leasing hub](specs/phase-35-leasing-hub-spec.md) ([plan](plans/2026-12-29-phase-35-leasing-hub.md)): portfolio view of all leases with summary, filters, and search at `/app/leasing`.
- [research/](research/detailed-research-document.md): market research and reference material.
- [archive/](archive/development-plan-underwriting-engine.md): superseded documents, kept for history.

## Where does a new document go

| Document | Location |
| --- | --- |
| Specification or design | `docs/specs/` |
| Implementation plan | `docs/plans/` |
| Research or reference material | `docs/research/` |
| Superseded document | `docs/archive/` |

The SDD gate (see [AGENTS.md](../AGENTS.md)) requires behavior-change pull
requests to cite existing `docs/specs/` and `docs/plans/` paths, so specs and
plans must live in those folders.

## Layout change 2026-12-27

The top-level `rental_platform/` package moved into the backend: `rental_platform/services/` is now `backend/app/services/calc/`, `rental_platform/models/` is `backend/app/models/domain/`, and `rental_platform/constants/` and `rental_platform/utils/` are `backend/app/constants/` and `backend/app/utils/`. Calculation tests moved from `tests/` to `backend/tests/calc/`. Older specs and plans keep the old paths as history.
