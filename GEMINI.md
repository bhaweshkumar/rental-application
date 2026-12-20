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
- `_spec/`, `_requirements/`, and `_plan/` contain product and implementation references. Read the relevant spec before changing a workflow.

## Change guidance

- Keep Streamlit rendering in pages; put reusable business calculations in `rental_platform/services/`.
- Preserve domain models and page/session-state behavior unless the task explicitly changes them.
- Treat financial values, percentages, time periods, and units explicitly. Preserve formulas and assumptions; do not silently change a benchmark or default.
- Add or update focused tests for behavior changes, especially zero or negative denominators, percentage boundaries, missing inputs, and workflow state transitions.
- Treat outputs as estimates for decision support. Do not present them as guaranteed returns or legal, tax, or investment advice.
- Keep API persistence and migrations aligned. Use existing SQLModel, repository, and Alembic patterns.
- Never add credentials or private API keys. Keep secrets in environment configuration and preserve the existing `.gitignore` protections.
- Prefer small changes. Do not refactor unrelated code or add dependencies without need.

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

Copilot and Gemini discover shared skills through `.agents/skills/`. Claude Code discovers them through `.claude/skills/`. Selected skills are linked from the tracked `_skills/` source so all three clients use the same content.
