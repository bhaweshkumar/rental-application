# Rental Application Agent Guide

This file is the shared project guide. `AGENTS.md` points here. Claude Code imports it from `CLAUDE.md`, and GitHub Copilot also reads it as an agent instruction file.

## Application map

- `frontend/` is the Vue 3 + TypeScript UI (the only UI), built per `docs/plans/2026-12-21-vue-redesign-slice-1.md`.
  Slice 2 adds the decision loop: Analysis save, Decision step, History, snapshot and Activity views, per `docs/specs/2026-12-22-vue-redesign-slice-2-spec.md` and `docs/plans/2026-12-22-vue-redesign-slice-2.md`. Decisions are ADR-7 (`backend/app/services/decision_service.py`, `repositories/deal_repo.py`).
- `backend/app/services/calc/` contains rental and financial calculations. It is framework-free: no UI or web-framework imports (no FastAPI or SQLModel).
- `backend/app/models/domain/domain.py` is the canonical domain model (`backend/app/constants/` and `backend/app/utils/` hold calc constants and helpers).
- `backend/app/` contains the FastAPI application, SQLModel persistence, auth, and repositories.
- `backend/alembic/` contains backend database migrations.
- `backend/tests/calc/` covers the calculation services. `backend/tests/` covers the API and persistence layer. Root `tests/` holds repo-level checks (SDD gate, local service scripts).
- `docs/README.md` indexes all documentation (north star in `docs/product/`, research in `docs/research/`, superseded files in `docs/archive/`). `docs/specs/`, `docs/requirements/`, and `docs/plans/` contain product and implementation references. Read the relevant spec before changing a workflow.

## Change guidance

- Keep UI in `frontend/`; put business calculations in `backend/app/services/calc/` and expose them through the FastAPI backend.
- Preserve domain models and workflow behavior unless the task explicitly changes them.
- Treat financial values, percentages, time periods, and units explicitly. Preserve formulas and assumptions; do not silently change a benchmark or default.
- Add or update focused tests for behavior changes, especially zero or negative denominators, percentage boundaries, missing inputs, and workflow state transitions.
- Treat outputs as estimates for decision support. Do not present them as guaranteed returns or legal, tax, or investment advice.
- Keep API persistence and migrations aligned. Use existing SQLModel, repository, and Alembic patterns.
- Never add credentials or private API keys. Keep secrets in environment configuration and preserve the existing `.gitignore` protections.
- Prefer small changes. Do not refactor unrelated code or add dependencies without need.

## Spec-Driven Development

- Read relevant `docs/requirements/`, `docs/specs/`, and `docs/plans/` artifacts before changing application behavior.
- For behavior changes, write or update an approved spec with acceptance criteria before implementation, then create a plan traced to its requirement IDs.
- For bug fixes that match existing specified behavior, cite the existing spec. If no spec update is needed, state the reason in the pull request.
- Classify every pull request using the SDD section. Behavior changes require existing `docs/specs/` and `docs/plans/` paths; non-behavior changes require an exemption reason.
- Use `docs/specs/templates/spec-template.md` and `docs/plans/templates/plan-template.md` for new artifacts.
- Save new design specifications in `docs/specs/` and implementation plans in `docs/plans/`, overriding other default locations in skills.
- The CI check validates declarations and paths, not behavioral intent. Reviewers verify classification. Repository administrators must mark the check required to block merges.

## Validation

Run the smallest relevant test set first:

```bash
pytest tests/
```

For backend and calculation changes:

```bash
cd backend && pytest tests/
```

Run both suites when a change touches repo-level scripts or docs checks as well as the backend. Frontend: from `frontend/` run `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`, and `test:e2e` (the `NODE_USE_SYSTEM_CA=1` prefix is only needed behind a TLS-inspecting proxy; see `frontend/README.md`). Report the exact commands and results; do not claim tests passed without running them.

## Shared skills

Use the project skill that matches the task:

- `systematic-debugging` for bugs, failed tests, or unexpected behavior.
- `test-driven-development` for behavior changes and bug fixes.
- `verification-before-completion` before reporting completion.
- `requesting-code-review` for substantial changes or before merging.

All project skills live in `.agents/skills/`. Copilot and Gemini discover them there; Claude Code discovers the same skills through `.claude/skills/`, a symlink to that canonical directory.
