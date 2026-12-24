# Passive Real Estate Underwriting & Evaluation Engine

An institutional-grade, locally hosted full-stack application designed to evaluate rental property investments for passive investors. The system removes emotional bias by strictly evaluating the mathematics of a deal — benchmarked against 2026 macroeconomic standards, regulatory environments, and advanced financing structures (DSCR, BRRRR).

The application is a Vue 3 + TypeScript frontend (`frontend/`) over a FastAPI backend (`backend/app`). `rental_platform/` is the framework-free calculation package both build on. The previous Streamlit UI was removed; it remains in git history.

---

## Features

The Vue UI is not available yet. The calculation package `rental_platform/services/`
provides, with tests: Deal Verdict (Go/No-Go scorecard), market and regulatory
assumptions, acquisition/rehab and BRRRR modeling, financing (DSCR, FHA,
Conventional, creative), underwriting metrics (NOI, cap rate, DSCR,
cash-on-cash), proforma and DCF, tax and refinance, Profit First allocation,
and analysis snapshots. Outputs are estimates for decision support.

---

## Technology Stack

| Layer           | Technology                                                       |
| --------------- | ---------------------------------------------------------------- |
| UI / Frontend   | Vue 3 + TypeScript (Vite)                                        |
| Backend API     | FastAPI 0.115, SQLModel 0.0.22, Alembic 1.15                     |
| Financial Logic | Python, NumPy 2.0, NumPy-Financial 1.0                           |
| Testing         | Pytest 8.4                                                       |
| Data Validation | jsonschema 4.25                                                  |
| Storage         | Local JSON (settings & deal profiles), SQLite (backend database) |

---

## Project Structure

```
rental-application/
├── backend/                        # FastAPI backend
│   ├── alembic/                    # Database migrations
│   ├── alembic.ini                 # Alembic configuration
│   ├── app/                        # Backend application code
│   │   ├── config.py               # Settings and configuration
│   │   ├── database.py             # Database setup and session management
│   │   ├── main.py                 # FastAPI app factory
│   │   ├── middleware/             # Custom middleware
│   │   ├── models/                 # SQLModel database models
│   │   ├── routers/                # API route handlers
│   │   └── services/               # Business logic services
│   ├── requirements.txt            # Backend dependencies
│   └── tests/                      # Backend tests
├── rental_platform/
│   ├── constants/
│   │   └── real_estate.py          # Landlord flexibility scores, market phase definitions
│   ├── models/
│   │   └── domain.py               # DealProfile and all domain dataclasses
│   ├── services/                   # Pure business-logic modules (no UI framework)
│   │   ├── brrrr_service.py
│   │   ├── financing_service.py
│   │   ├── underwriting_service.py
│   │   ├── proforma_service.py
│   │   ├── tax_service.py
│   │   ├── profit_first_service.py
│   │   ├── verdict_service.py
│   │   └── crm_service.py
│   └── utils/
│       └── coercion.py             # Type-safe input helpers
├── tests/                          # Calculation-package Pytest suite (mirrors services/)
├── docs/
│   ├── specs/                      # Product and process specifications
│   ├── requirements/               # Original product requirements
│   └── plans/                      # Implementation planning documents
└── research/                       # Market research and reference material
```

---

## Setup

### Prerequisites

- Python 3.13 for the backend; Python 3.9+ for the calculation package
- Node.js (for the Vue frontend)
- Git

### Installation

1. Clone the repository:

   ```bash
   git clone <repo-url>
   cd rental-application
   ```

2. Set up the backend:

   ```bash
   cd backend
   python3.13 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   cd ..
   ```

   A new, empty backend database is initialized on startup. For an existing
   database, stop the backend and back it up before changing its schema. Test
   `alembic upgrade head` on a copy first; then explicitly run it against the
   intended `DATABASE_URL` from `backend/`. Startup rejects outdated or
   unversioned schemas without migrating them. Do not stamp an unverified
   database; reconcile its schema and migration history on a copy first.

3. Set up the calculation-package tests:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

---

## Run the app

One-time setup: backend per [Setup](#setup) above, and frontend dependencies
(`cd frontend && NODE_USE_SYSTEM_CA=1 npm install`; the variable is only needed
behind a TLS-inspecting proxy, see `frontend/README.md`).

```bash
./scripts/start_backend.sh     # http://127.0.0.1:8000, DEPLOYMENT_MODE=local, per-installation credential required
./scripts/start_frontend.sh    # Vite dev server, http://127.0.0.1:5173, proxies /api to the backend

./scripts/stop_frontend.sh
./scripts/stop_backend.sh
```

The scripts are local-only and reject `DEPLOYMENT_MODE` values other than
`local`; a `LOCAL_AUTH_DISABLED` already set in the environment is kept. Each
start waits for its health check (backend `/health`, frontend `/`), and repeated
starts or stops are harmless. PID files and logs live in the ignored `.run/`
directory. The scripts do not install dependencies or run migrations.

### Local credential (required by default)

Breaking change: the launcher no longer defaults to no-login. On first start it
creates a random secret in `${XDG_CONFIG_HOME:-~/.config}/rental-application/local-credential`
(file mode `0600`, directory `0700`; override the location with
`LOCAL_CREDENTIAL_PATH`). An existing file is never overwritten and the secret
is never printed or logged. The backend requires it in the
`X-Rental-Local-Credential` header; the Vite dev server reads the file at start
and adds the header to proxied `/api` requests, so the browser never sees it.
Direct API clients (curl) must send the header themselves.

- Rotate: stop both services, delete the file, start both again (a new secret is created).
- Recover: if the UI shows 401 "Local credential ..." errors, check the file exists
  with mode `0600` (`chmod 600 <file>`), then restart the frontend (it reads the file only at start).
  Starting the frontend before the file exists also yields 401s until it is restarted.
- No-login (development only): set `LOCAL_AUTH_DISABLED=true` explicitly. Existing
  setups that relied on the old default must now set it or adopt the credential.
  The backend refuses it outside `DEPLOYMENT_MODE=local`.

To run the backend in the foreground (create the credential first by starting once
via `./scripts/start_backend.sh`, or use `LOCAL_AUTH_DISABLED=true` for dev only):

```bash
cd backend && source .venv/bin/activate
DEPLOYMENT_MODE=local LOCAL_CREDENTIAL_PATH="${XDG_CONFIG_HOME:-$HOME/.config}/rental-application/local-credential" uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

To run the frontend in the foreground:

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

API docs: `http://localhost:8000/docs`.

---

### CRM import source files

Imported CRM JSON source files are stored in `imports_dir` (default `./imports`, relative to the backend's working directory). They contain real financial data, are git-ignored, and the directory is configurable through the `IMPORTS_DIR` setting.

## Running Tests

Run calculation-package tests:

```bash
source .venv/bin/activate
pytest tests/
```

Run backend tests:

```bash
cd backend
source .venv/bin/activate
pytest tests/
```

All business logic in `rental_platform/services/` and `backend/app/services/` has corresponding tests.

---

## Development Principles

- **Test-Driven Development (TDD):** All business logic is developed test-first.
- **Separation of Concerns:** The frontend handles UI only; `rental_platform/services/` contains all financial logic; domain models hold all state.
- **DRY:** Common calculations and constants are centralized in `constants/` and `utils/`.
- **YAGNI:** The simplest solution that satisfies the current specification is always preferred.

### Spec-Driven Development

- Find originating requests in [requirements](docs/requirements/README.md), product behavior in [specifications](docs/specs/README.md), and implementation tasks in [plans](docs/plans/README.md).
- For behavior changes, approve a specification before writing a requirement-traced implementation plan.
- Start new artifacts from the [specification template](docs/specs/templates/spec-template.md) and [plan template](docs/plans/templates/plan-template.md).
- Classify every pull request. Behavior changes need spec and plan paths; other changes need an exemption reason.
- CI validates declarations and paths, not behavioral intent. Branch protection must require the `SDD evidence` check to block merges.

## AI Agent Setup

The root `AGENTS.md` and `GEMINI.md` share the project instructions. `CLAUDE.md` imports `AGENTS.md`, and `.github/copilot-instructions.md` provides Copilot-specific entry guidance.

Project skills use the shared Agent Skills layout in `.agents/skills/`. Copilot and Gemini discover skills there; `.claude/skills/` is a symlink to the same directory for Claude Code. Keep one canonical copy of each skill.

Use `systematic-debugging` for failures, `test-driven-development` for behavior changes, `verification-before-completion` before reporting results, and `requesting-code-review` for substantial changes.

---

## Core Financial Formulas

| Metric                             | Formula                                                       |
| ---------------------------------- | ------------------------------------------------------------- |
| Effective Gross Income (EGI)       | `GPR − (GPR × Vacancy Rate)`                                  |
| Net Operating Income (NOI)         | `EGI − Operating Expenses`                                    |
| Debt Service Coverage Ratio (DSCR) | `NOI ÷ Annual Debt Service` _(≥1.20 required; ≥1.30 optimal)_ |
| Cash-on-Cash Return (CoC)          | `Cash Flow Before Tax ÷ Total Cash Invested`                  |
| Cap Rate                           | `NOI ÷ Purchase Price`                                        |
| Cash Flow Before Tax (CFBT)        | `NOI − Annual Debt Service`                                   |
