# GitHub Copilot Instructions

Follow the shared project guide in `AGENTS.md` for architecture, financial-domain constraints, test commands, and skill selection.

This repository contains a Vue 3 + TypeScript frontend (`frontend/`, added in slice 1) and a FastAPI/SQLModel backend, with `rental_platform/` as the framework-free calculation package. Keep calculations in `rental_platform/services/`, UI in `frontend/`, and backend persistence in existing repository/model patterns. Preserve formulas, units, assumptions, and workflow behavior unless the request changes them.

Run `pytest tests/` for frontend changes and `cd backend && pytest tests/` for backend changes. Run both when a change crosses those boundaries. Never claim validation passed without running it.

Use matching skills from `.agents/skills/` when relevant. Do not assume a particular agent tool name; use the current client's native workflow.

## Spec-Driven Development

Follow the approved spec-first workflow in `AGENTS.md`. Use
`docs/specs/templates/spec-template.md` and `docs/plans/templates/plan-template.md`.
Behavior changes require an approved specification, a traced plan, and a
completed SDD pull-request declaration.
