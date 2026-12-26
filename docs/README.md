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
