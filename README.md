# Passive Real Estate Underwriting & Evaluation Engine

An institutional-grade, locally hosted full-stack application designed to evaluate rental property investments for passive investors. The system removes emotional bias by strictly evaluating the mathematics of a deal — benchmarked against 2026 macroeconomic standards, regulatory environments, and advanced financing structures (DSCR, BRRRR).

The application is a Vue 3 + TypeScript frontend (`frontend/`) over a FastAPI backend (`backend/app`). The framework-free calculations live in `backend/app/services/calc/`. The previous Streamlit UI was removed; it remains in git history.

---

## Features

The Vue UI covers the single-evaluation decision loop (see [Using the app](#using-the-app)).
The calculation services in `backend/app/services/calc/` provides, with tests: Deal Verdict (Go/No-Go scorecard), market and regulatory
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
│   │   ├── constants/              # Calculation constants
│   │   ├── models/                 # db/, schemas/, domain/ (calculation domain model)
│   │   ├── routers/                # API route handlers
│   │   ├── services/               # Business logic services; calc/ = framework-free calculations
│   │   └── utils/                  # Type-safe input helpers
│   ├── requirements.txt            # Backend dependencies
│   └── tests/                      # Backend tests
├── tests/                          # Repo-level checks (SDD gate, local service scripts)
└── docs/                           # See docs/README.md
    ├── product/                    # North star
    ├── requirements/               # Original product requirements
    ├── specs/                      # Specifications (platform/ = proposed platform package)
    ├── plans/                      # Implementation plans
    ├── research/                   # Market research and reference material
    └── archive/                    # Superseded documents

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
./scripts/start_frontend.sh    # Vite dev server, http://127.0.0.1:5173/app (workspace routes live under /app), proxies /api to the backend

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
  The launcher creates the file for the frontend too; only a raw `npm run dev`
  started before the file exists yields 401s until it is restarted.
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

### Using the app

- **Purchase mode:** each evaluation is `cash` or `financed`; the user must choose
  one. Cash hides loan fields and shows DSCR as "Not applicable". Closing costs are
  required in both modes.
- **Financing suggest-and-confirm:** 7.5% rate, 30-year term and 3% closing costs are
  pre-filled suggestions only. The field counts as missing until the user saves a
  value (an explicit 0 is valid). The engine defaults are unchanged.
- **Expenses:** enter either itemized lines or one total (monthly or annual). Switching
  method keeps the other method's values and never double counts; a converted figure
  is offered only as a suggestion. Unit count is on the Property step; assumption labels are on the income step.
- **Criteria:** DSCR and cash-flow targets are editable per evaluation (reset returns
  the default). A decision made before a later input or criteria edit is shown as outdated.
- **Archive:** Properties can archive and unarchive an evaluation and show archived ones.
  Archived evaluations are read-only (saves return 409); history and snapshots stay.
- **Local metric panel (Home):** per UTC month, decisions recorded (pursue, pass,
  investigate), complete decisions versus decisions with missing inputs. It is a
  measure of this installation only, not a verified count of unique investors.
- **Value-add (optional step, between Financing and Analysis):** it never blocks
  Analysis or Decision, and skipping it leaves completeness unchanged. Inputs: rehab
  level (None, Light, Medium, Heavy), rehab rate per sq ft, contingency %, after-repair
  value (ARV) and refinance LTV %. Level presets suggest a rate of $0, $20, $37.50 and
  $65 per sq ft; a suggestion is never saved until you confirm it, and you can type a
  custom rate instead. ARV and refinance LTV have no suggestion. Square feet must be
  confirmed on the Property step: the engine's 1,000 sq ft default does not count.
  Computed by the backend (`results.value_add`): base rehab = sq ft x rate; total
  rehab = base rehab plus contingency; all-in cost = purchase price + total rehab;
  equity capture = ARV - all-in cost (may be negative, shown with a "No equity
  captured" note); refinance loan = ARV x refinance LTV; cash out = refinance loan -
  all-in cost. Total capital needed = down payment + closing costs + total rehab for a
  financed purchase, and purchase price + closing costs + total rehab for cash. A
  value that cannot be computed shows "Unavailable" and names what is missing; Unknown
  is never shown as 0, while an entered 0 is a real 0. A chart and table compare
  all-in cost with ARV.
- **Market assumptions and risk labels:** Analysis shows a Market assumptions block.
  Landlord-flexibility risk is a label (Low Risk, High Risk, or Unknown), never a
  score. Texas, Indiana and Alabama are Low Risk; New Jersey and California are High
  Risk; every other state is Unknown. The label shows its as-of date (2026-12-20),
  source and a disclaimer: it is a project assumption, not a legal fact, lender
  decision or guarantee. Choose the market phase with the Market phase select on the
  Property step. Vacancy defaults to 5% (Recovery, Expansion) or 8%
  (Hyper-Supply, Recession) when you have not entered one; entering a vacancy makes it
  your override, which survives a market phase change until you reset it. The
  displayed source reads "Default for <phase>" or "Your override".
- **Compare (nav item and Properties link):** pick 2 to 6 saved evaluations (archived
  ones included), choose a metric (all-in cost, equity capture, monthly cash flow, cap
  rate, DSCR) and see them ranked side by side. All-in cost ranks lower-is-better, the
  rest higher-is-better. An evaluation missing a metric shows Unknown, is listed last
  and unranked, and is never treated as 0. Comparison is read-only. API:
  `GET /api/v1/evaluations/compare?ids=<id>&ids=<id>&metric=<metric>` (2 to 6
  distinct ids; ids that are not found are returned under `excluded`; an invalid
  count or metric returns 422).
- Outputs are estimates for decision support, not guarantees or advice.

### CRM JSON import

Properties has an import control (API `POST /api/v1/imports/crm-deals`, multipart
field `file`). The file must be a JSON array of saved-deal records (`asdict` of
`DealProfile`); address is required. Mapped only when present: address, asset type,
state, square feet, year built, purchase price, monthly rent and other income, and
itemized expenses. Financing, vacancy and rehab are not mapped. Each record becomes
an evaluation (missing inputs show as incomplete); no decision is recorded automatically. A record is a duplicate when its
normalized address (lowercase, trimmed, whitespace collapsed, punctuation stripped)
matches an existing evaluation (archived included) or an earlier record in the same
file; it is skipped and the report names the existing evaluation. The response and
UI report imported, skipped and failed records. Files over 5 MB are rejected (413,
not preserved); invalid JSON or wrong shape returns 422.

Source files are preserved in `imports_dir` (default `./imports`, relative to the
backend's working directory; set `IMPORTS_DIR`) with a generated name, mode `0600` in
a `0700` directory. They contain real financial data and are git-ignored.

### Upgrade, migration and recovery

Phase 2 (market assumptions, Value-add, Compare) also needs no database migration:
the Alembic head stays `0001_initial_schema`, and value-add inputs live in the
existing evaluation JSON. `ENGINE_VERSION` was `2026.12.7` then.

Phase 8 (Flip strategy, `docs/specs/phase-8-flip-strategy-spec.md`) needs no migration
either. `flip` is enabled in the strategy registry (`backend/app/services/strategies.py`),
its calculations live in `backend/app/services/calc/flip_service.py`, and its inputs are
stored under the `flip` and `flip_criteria` keys of the existing evaluation JSON.
`ENGINE_VERSION` was `2026.12.8` then; LTR results and snapshots are unchanged, and Flip
snapshots carry `strategy: "flip"` and a `results.flip` block (`schema_version` stays 2).
Status: implemented, pending acceptance; the Flip e2e specs are written but have not been run.

Phase 9 (Wholesale strategy, `docs/specs/phase-9-wholesale-strategy-spec.md`) needs no
migration either. `wholesale` is enabled in the registry, its calculations live in
`backend/app/services/calc/wholesale_service.py`, and its inputs are stored under the
`wholesale` and `wholesale_criteria` keys of the evaluation JSON (ARV is the shared
`value_add.arv`; the contract price is `purchase_price`). `ENGINE_VERSION` was `2026.12.9` then;
LTR and Flip results are unchanged, and Wholesale snapshots carry `strategy: "wholesale"` and a
`results.wholesale` block (`schema_version` stays 2).
Status: implemented, pending acceptance; the Wholesale e2e specs are written but have not been run.

Phase 11 (Short-term rental strategy, `docs/specs/phase-11-str-strategy-spec.md`) needs no
migration either. `str` is enabled in the registry, so every strategy is now enabled; its
calculations live in `backend/app/services/calc/str_service.py` (debt service and loan values come
from the existing LTR financing rules), and its inputs are stored under the `str` and
`str_criteria` keys of the evaluation JSON (including the optional 12-month occupancy and ADR
tables). `ENGINE_VERSION` is `2026.12.10`; LTR, Flip and Wholesale results are unchanged, and STR
snapshots carry `strategy: "str"` and a `results.str` block (`schema_version` stays 2). Compare stays
LTR-only. Status: implemented, pending acceptance; the STR e2e specs are written but have not been run.

Phase 1 completion introduced no schema change: the Alembic head stays
`0001_initial_schema`, and `ENGINE_VERSION` was `2026.12.3`. New inputs (purchase mode,
confirmation flags, criteria, per-method expenses, unit count) live in existing JSON
columns. `alembic upgrade head` on a copy of an existing database was run and left
the head unchanged.

1. Stop both services.
2. Back up the SQLite file: `backend/rental_platform.db` by default (`DATABASE_URL`
   default `sqlite:///./rental_platform.db`, relative to the backend's working
   directory), plus `imports/` if used. Copy the file while the backend is stopped.
3. Start the services. To restore, stop them and copy the backup file back.

Data compatibility:

- Legacy evaluations reopen. Those without a stored purchase mode show it as missing
  until the user chooses cash or financed; rate, term and closing costs likewise show
  missing until confirmed. Users reconfirm once.
- Prior analysis snapshots and recorded decisions are not rewritten and keep their
  stored values.
- New snapshots carry additive `market` and `value_add` keys; snapshots made before
  Phase 2 reopen unchanged without them.
- Evaluations saved before Phase 2 reopen with Value-add empty. Their square feet
  count as missing for Value-add until the Property step is saved again, because only
  a confirmed square-feet value is used.
- If a later release adds a migration, run it on a copy first, as described under Setup.

### Local MCP server (read-only, stdio)

`python -m app.mcp_server` lets an AI client on this machine (for example Claude Desktop or Claude Code) read your deals and run a stateless Quick verdict. It has five read-only tools (`list_deals`, `get_deal`, `list_analyses`, `get_analysis`, `quick_analyze`), opens no port, never writes to the database and removes lead contact data from every result. Spec: `docs/specs/phase-23-local-mcp-server-spec.md`.

Start the app once first so the database exists at the latest migration. Add this block to the client config, replacing the two paths with absolute paths on your machine (both `env` keys are required; a relative `DATABASE_URL` is not supported):

```json
{
  "mcpServers": {
    "rental-application": {
      "command": "/ABS/PATH/TO/backend/.venv/bin/python",
      "args": ["-m", "app.mcp_server"],
      "cwd": "/ABS/PATH/TO/backend",
      "env": {
        "DEPLOYMENT_MODE": "local",
        "DATABASE_URL": "sqlite:////ABS/PATH/TO/rental_platform.db"
      }
    }
  }
}
```

Privacy: the AI client sends tool results (deal names, addresses, prices, notes) to its model provider. Choose the client with that in mind. Keep the database out of WAL mode: a read-only connection to a WAL database can fail when the app is stopped. Outputs are estimates for decision support, not advice.

## Running Tests

Run repo-level checks (SDD gate, local service scripts):

```bash
source .venv/bin/activate
pytest tests/
```

Run backend and calculation tests (`backend/tests/calc/`):

```bash
cd backend
source .venv/bin/activate
pytest tests/
```

All business logic in `backend/app/services/calc/` and `backend/app/services/` has corresponding tests.

---

## Development Principles

- **Test-Driven Development (TDD):** All business logic is developed test-first.
- **Separation of Concerns:** The frontend handles UI only; `backend/app/services/calc/` contains all financial logic; domain models hold all state.
- **DRY:** Common calculations and constants are centralized in `constants/` and `utils/`.
- **YAGNI:** The simplest solution that satisfies the current specification is always preferred.

### Spec-Driven Development

- Start from the [documentation index](docs/README.md). Find originating requests in [requirements](docs/requirements/README.md), product behavior in [specifications](docs/specs/README.md), and implementation tasks in [plans](docs/plans/README.md).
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
