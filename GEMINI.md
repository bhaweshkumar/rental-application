# Rental Application Agent Guide

This file is the shared project guide. `AGENTS.md` points here. Claude Code imports it from `CLAUDE.md`, and GitHub Copilot also reads it as an agent instruction file.

## Application map

- `app.py` starts the Streamlit frontend.
- `rental_platform/pages/` contains page-level UI and workflow orchestration.
- `rental_platform/services/` contains rental and financial calculations.
- `rental_platform/models/domain.py` is the canonical frontend domain model.
- `rental_platform/session/state_manager.py` initializes Streamlit session state.
- `backend/app/` contains the FastAPI application, SQLModel persistence, auth, and repositories.
- `backend/alembic/` contains backend database migrations.
- `tests/` covers frontend and rental workflows. `backend/tests/` covers the API and persistence layer.
- `docs/specs/`, `docs/requirements/`, and `docs/plans/` contain product and implementation references. Read the relevant spec before changing a workflow.

## Change guidance

- Keep Streamlit rendering in pages; put reusable business calculations in `rental_platform/services/`.
- Preserve domain models and page/session-state behavior unless the task explicitly changes them.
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

For backend changes:

```bash
cd backend && pytest tests/
```

Run both suites when a change crosses frontend and backend boundaries. Report the exact commands and results; do not claim tests passed without running them.

## Shared skills

Use the project skill that matches the task:

- `systematic-debugging` for bugs, failed tests, or unexpected behavior.
- `test-driven-development` for behavior changes and bug fixes.
- `verification-before-completion` before reporting completion.
- `requesting-code-review` for substantial changes or before merging.

All project skills live in `.agents/skills/`. Copilot and Gemini discover them there; Claude Code discovers the same skills through `.claude/skills/`, a symlink to that canonical directory.
