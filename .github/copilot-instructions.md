# GitHub Copilot Instructions

Follow the shared project guide in `AGENTS.md` for architecture, financial-domain constraints, test commands, and skill selection.

This repository contains a Streamlit rental-underwriting frontend and a FastAPI/SQLModel backend. Keep calculations in `rental_platform/services/`, UI in `rental_platform/pages/`, and backend persistence in existing repository/model patterns. Preserve formulas, units, assumptions, and workflow behavior unless the request changes them.

Run `pytest tests/` for frontend changes and `cd backend && pytest tests/` for backend changes. Run both when a change crosses those boundaries. Never claim validation passed without running it.

Use matching skills from `.agents/skills/` when relevant. Do not assume a particular agent tool name; use the current client's native workflow.
