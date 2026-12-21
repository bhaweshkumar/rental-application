# Passive Real Estate Underwriting & Evaluation Engine

An institutional-grade, locally hosted full-stack application designed to evaluate rental property investments for passive investors. The system removes emotional bias by strictly evaluating the mathematics of a deal — benchmarked against 2026 macroeconomic standards, regulatory environments, and advanced financing structures (DSCR, BRRRR).

The application consists of a Streamlit frontend for user interaction and a FastAPI backend providing REST API services.

---

## Features

The application is organized into task-oriented navigation groups:

### Home

- **Home** — Guided entry point, deal counts by source, recent recorded
  activity with links to saved history, and a guide to advanced tools.

### Deals

- **Deal pipeline** — Track local JSON and backend deals, and explicitly import
  selected local records without changing the source file.
- **Compare properties** — Compare available estimates for saved local and
  backend deals.

### Analyze

- **Deal Verdict Wizard** — Step-by-step guided workflow that produces a Go/No-Go verdict with a color-coded risk scorecard.
- **Saved analyses and decisions** — Explicitly save analyses, record decisions
  against a saved analysis, and restore a historical analysis to an editable
  draft. This requires the local backend and credential configuration below.

### Advanced tools

- **Market & Regulatory** — Select state and market cycle phase; applies automatic landlord-flexibility risk scores based on eviction timelines.
- **Acquisition & Rehab Modeler** — Estimate rehab costs by scope (Light / Medium / Heavy), compute all-in acquisition cost, and model BRRRR equity capture.
- **Capital Markets Simulator** — Model DSCR, FHA, Conventional, and Creative (Subject-To / Seller Carryback) loan structures to determine financing cost and total cash required.
- **Underwriting Engine** — Calculates the "Big Four" institutional metrics: NOI, Cap Rate, DSCR, and Cash-on-Cash Return, with pass/fail benchmarks.
- **Proforma & DCF** — Generates a multi-year Discounted Cash Flow (DCF) proforma with configurable rent growth and expense inflation assumptions.
- **Tax & Refinance** — Models cost segregation, bonus depreciation schedules, and cash-out refinance proceeds post-rehab.
- **Profit Allocation** — Implements the "Profit First" cash-management system, auto-calculating monthly account sweeps from gross income.

### Reports

- **Deal Summary Report** — Consolidated, printable deal scorecard aggregating all analysis modules.

### Settings

- **Settings & Integrations** — Configure API keys and third-party data-source integrations (ARV, rent comps, property data).

---

## Technology Stack

| Layer           | Technology                                                       |
| --------------- | ---------------------------------------------------------------- |
| UI / Frontend   | Streamlit 1.50                                                   |
| Backend API     | FastAPI 0.115, SQLModel 0.0.22, Alembic 1.15                     |
| Financial Logic | Python 3.9, NumPy 2.0, NumPy-Financial 1.0, Pandas 2.3           |
| Charting        | Altair 5.5                                                       |
| Testing         | Pytest 8.4                                                       |
| Data Validation | jsonschema 4.25                                                  |
| Storage         | Local JSON (settings & deal profiles), SQLite (backend database) |

---

## Project Structure

```
rental-application/
├── app.py                          # Streamlit entry point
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
│   ├── pages/                      # One module per Streamlit page
│   │   ├── dashboard.py
│   │   ├── deal_verdict_wizard.py
│   │   ├── market_regulatory_intake.py
│   │   ├── acquisition_rehab_modeler.py
│   │   ├── capital_markets_simulator.py
│   │   ├── underwriting_engine.py
│   │   ├── proforma_generator.py
│   │   ├── tax_optimizer.py
│   │   ├── profit_first_allocator.py
│   │   ├── deal_summary_report.py
│   │   ├── crm_funnel.py
│   │   └── settings_page.py
│   ├── services/                   # Pure business-logic modules (no Streamlit)
│   │   ├── brrrr_service.py
│   │   ├── financing_service.py
│   │   ├── underwriting_service.py
│   │   ├── proforma_service.py
│   │   ├── tax_service.py
│   │   ├── profit_first_service.py
│   │   ├── verdict_service.py
│   │   ├── crm_service.py
│   │   ├── data_integration_service.py
│   │   └── settings_service.py
│   ├── session/
│   │   └── state_manager.py        # Centralized Streamlit session-state initialization
│   └── utils/
│       └── coercion.py             # Type-safe input helpers
├── tests/                          # Frontend Pytest test suite (mirrors services/)
├── docs/
│   ├── specs/                      # Product and process specifications
│   ├── requirements/               # Original product requirements
│   └── plans/                      # Implementation planning documents
└── research/                       # Market research and reference material
```

---

## Setup

### Prerequisites

- Python 3.13 for the backend; Python 3.9+ for the frontend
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

3. Set up the frontend:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

---

## Running the Application

For local analysis history, configure a private credential file shared by the
backend and frontend processes. For a new installation, create it once:

```bash
mkdir -p "$HOME/.config/rental-platform"
chmod 700 "$HOME/.config/rental-platform"
export LOCAL_CREDENTIAL_PATH="$HOME/.config/rental-platform/credential"
python3 -c 'import os, secrets; fd = os.open(os.environ["LOCAL_CREDENTIAL_PATH"], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, secrets.token_urlsafe(32).encode()); os.close(fd)'
```

The exclusive create command refuses to overwrite an existing credential.
Keep this file private and do not commit or share its contents. A process
running as the same operating-system user can read it.

### Start and stop scripts (macOS/Linux)

After creating both virtualenvs and the credential file above, run from the
repository root; activating a virtualenv is not required:

```bash
./scripts/start_backend.sh     # http://127.0.0.1:8000
./scripts/start_frontend.sh    # http://127.0.0.1:8501

./scripts/stop_frontend.sh
./scripts/stop_backend.sh
```

Each start command waits for its health endpoint before reporting readiness,
then returns with the service running in the background. Open the frontend
URL manually. Repeated starts do not create duplicate processes; repeated
stops are harmless. The scripts also work from another directory when invoked
by their absolute path.

Both services default to the repository's absolute `deals.json` path and
`$HOME/.config/rental-platform/credential`. To override these, export
`LOCAL_DEALS_PATH` and `LOCAL_CREDENTIAL_PATH` with the same absolute paths
before starting either service. These are local-only launchers and reject
`DEPLOYMENT_MODE` values other than `local`. Other backend settings retain
their existing environment and `backend/.env` behavior.

PID files, process identity tokens, and append-only logs live in the ignored
`.run/` directory (`frontend.log` and `backend.log`). Stop scripts verify the
recorded process identity and never kill an unrelated process occupying a
port. They manage only services started by these scripts. If a port is already
occupied, stop its service using the original terminal or launcher.

The scripts do not install dependencies, create credentials, or run database
migrations. A failed startup reports its log path. Automatic code reload is
disabled so shutdown tracks a single managed service; stop and restart after
code changes. Do not remove PID files while a managed service is running.

### Manual foreground startup

1. Start the backend API in local mode:

   ```bash
   # Run from the repository root before changing directory.
   export LOCAL_DEALS_PATH="$PWD/deals.json"
   cd backend
   source .venv/bin/activate
   export LOCAL_CREDENTIAL_PATH="$HOME/.config/rental-platform/credential"
   export DEPLOYMENT_MODE=local
   uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
   ```

   The API will be available at `http://localhost:8000` with documentation at `http://localhost:8000/docs`.

2. Start the frontend (in a separate terminal):
   ```bash
   source .venv/bin/activate
   export LOCAL_CREDENTIAL_PATH="$HOME/.config/rental-platform/credential"
   export LOCAL_DEALS_PATH="$PWD/deals.json"
   streamlit run app.py --server.address 127.0.0.1
   ```
   The app will open at `http://localhost:8501` in your browser.

The deal pipeline identifies local JSON records and backend records separately.
Saved analyses and decisions are stored in the backend; Home provides links
to recent history when the backend is available. If import status cannot be
verified, local writes are disabled rather than risking duplicate records.

Set `LOCAL_DEALS_PATH` to the same absolute JSON file path in both processes.
Read-only pages fall back to `deals.json` when it is unset, but local-mode
imports and protected JSON writes require the backend source configuration.
The frontend verifies the backend path before writing. A stale import reports
a record-level conflict; reload the pipeline and select the current record.
Imported JSON copies remain read-only in the UI.

Local mutations and imports share a SQLite sidecar named
`<source-path>.rental-lock.sqlite3`. It stores no deal content, releases its
lock on process exit, and must remain in place while either process runs.
The source directory must be writable and support local SQLite file locking;
network filesystems and external editors do not participate in this protocol.
Do not delete the sidecar to clear a busy error: wait for the other operation
to finish and retry. A failed operation does not report success.

---

## Running Tests

Run frontend tests:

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
- **Separation of Concerns:** Pages handle UI only; services contain all financial logic; domain models hold all state.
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
