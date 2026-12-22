# Rental Investment Platform
## Product Redesign, Functional Specification & Technical Implementation Plan

**Document type:** Product Requirements Document + Solution Architecture Specification  
**Product:** Rental Property Investment Evaluation Platform  
**Current implementation:** Python / Streamlit  
**Target architecture:** Vue 3 / TypeScript + Python / FastAPI  
**Initial deployment:** Local-first, single-user  
**Future deployment:** Multi-user hosted application

---

# 1. Product Vision

Transform the existing rental property evaluation application into a professional, intuitive, workflow-oriented real estate investment decision-support platform.

The application must help an investor evaluate rental properties, understand their financial feasibility, compare investment opportunities, preserve historical analyses, and make informed investment decisions.

The product should initially run on the user's local machine without requiring authentication or cloud infrastructure.

The architecture must support future user registration, authentication, multi-user workspaces, and public deployment without requiring a fundamental redesign.

The application must prioritize usability, workflow continuity, calculation accuracy, data persistence, and performance.

# 2. Core Product Principles

1. Workflow-first design rather than independent calculation screens.
2. Property-centric navigation and persistent evaluation context.
3. Progressive disclosure of advanced financial functionality.
4. Persistent user workspace with save, resume, compare and history capabilities.
5. Explainable financial calculations.
6. Separation of presentation, application logic, domain calculations and persistence.
7. Local-first operation with a future hosted deployment path.
8. Reusable design system and consistent interaction patterns.
9. No unnecessary complexity in the initial release.
10. Every feature must contribute to an identifiable investor task.

# 3. Mandatory Current-State Assessment

Before implementing the redesign, inspect the complete existing rental_platform repository.

Inventory:

- All Streamlit pages.
- All navigation and routing logic.
- All forms and input controls.
- All Python calculation modules.
- All financial formulas.
- All shared utilities and components.
- Existing state-management mechanisms.
- Existing databases and persistence.
- Existing configuration files.
- Dependencies and third-party integrations.
- Tests and test coverage.
- Existing advanced-mode functionality.
- Any existing design or implementation documentation.

Produce:

1. Current-state architecture document.
2. Existing feature inventory.
3. Screen-to-screen navigation map.
4. Financial calculation inventory.
5. Data model and persistence assessment.
6. Identified UX problems and technical debt.
7. Reusable functionality assessment.
8. Migration and regression strategy.

Do not discard existing functionality without documenting its purpose and disposition.

Do not rewrite working financial calculations merely to accommodate the new frontend.

# 4. Target Technology Architecture

## Frontend

- Vue 3.
- TypeScript.
- Vite.
- Vue Router.
- Pinia.
- Vuetify or PrimeVue.
- ECharts for financial visualization.
- Responsive design.
- Component-based architecture.

## Backend

- Python.
- FastAPI.
- Pydantic.
- Existing Python financial calculation modules.
- Domain-oriented application services.
- REST API.
- OpenAPI contracts.

## Persistence

Initial:
- SQLite.
- SQLAlchemy or equivalent repository abstraction.
- Database migrations.

Future:
- PostgreSQL.
- Multi-user isolation.
- Workspace-level authorization.

## Architecture principles

Use a modular monolith.

Separate:

- Presentation.
- Application services.
- Domain models.
- Financial calculation engine.
- Persistence.
- Authentication and authorization.
- External integrations.

The frontend must never independently reimplement core financial formulas.

The calculation engine must remain usable independently of the web interface.

# 5. Application Information Architecture

Implement the following navigation:

1. Home.
2. Evaluate Property.
3. My Properties.
4. Compare Opportunities.
5. My Portfolio.
6. Market Research.
7. Reports.
8. Settings.

Navigation must be consistent throughout the application.

Distinguish evaluated properties from owned properties.

The dashboard must summarize:

- Total evaluations.
- Evaluations in progress.
- Shortlisted opportunities.
- Completed analyses.
- Recently evaluated properties.
- Recently accessed work.
- Relevant next actions.

Provide prominent actions to create an evaluation and resume an existing evaluation.

Do not populate dashboards with meaningless decorative charts.

Every dashboard element must have a useful business purpose.

# 6. Property Evaluation Workflow

Implement a persistent evaluation workspace containing:

1. Property Details.
2. Rental Income.
3. Operating Expenses.
4. Financing.
5. Financial Analysis.
6. Advanced Analysis.
7. Investment Decision.

Every evaluation must have:

- Unique evaluation ID.
- Property reference.
- Evaluation name.
- Status.
- Created timestamp.
- Updated timestamp.
- Current workflow step.
- Saved assumptions.
- Current scenario.
- Calculation history.

Users must be able to navigate between steps without losing their data.

Implement autosave with visible save status.

Allow incomplete evaluations to be reopened.

Allow users to duplicate an evaluation.

Allow multiple scenarios for one property.

Allow multiple evaluations of the same property.

# 7. Functional Requirements

## 7.1 Property Details

Capture:

- Property address.
- Listing URL.
- Property type.
- Number of units.
- Purchase price.
- Estimated market value.
- Property condition.
- Year built.
- Renovation requirements.
- Property description.

## 7.2 Rental Income

Capture:

- Existing monthly rent.
- Market monthly rent.
- Number of rental units.
- Additional income.
- Vacancy percentage.
- Credit loss.
- Annual rent growth.

Support different rent assumptions for multiple units.

## 7.3 Operating Expenses

Capture:

- Property taxes.
- Insurance.
- Property management.
- Repairs and maintenance.
- Capital expenditure reserves.
- HOA.
- Utilities.
- Landscaping.
- Other recurring expenses.

Support both fixed-dollar and percentage-based assumptions where appropriate.

Clearly distinguish operating expenses from capital expenditures.

## 7.4 Financing

Support:

- Cash purchase.
- Conventional mortgage.
- DSCR loan.
- FHA financing where eligible.
- Custom financing.
- Seller financing.

Capture:

- Down payment.
- Interest rate.
- Loan term.
- Amortization.
- Loan fees.
- Closing costs.
- Reserves.
- Interest-only periods.
- Balloon payments where applicable.

Do not imply that every financing option is available for every property or borrower.

## 7.5 Financial Analysis

Calculate:

- Effective gross income.
- NOI.
- Cap rate.
- Mortgage payment.
- Annual debt service.
- Monthly cash flow.
- Annual cash flow.
- DSCR.
- Cash-on-cash return.
- Initial cash invested.
- Break-even occupancy.

Every result must have an explanation and calculation breakdown.

## 7.6 Advanced Analysis

Provide optional sections for:

- Multi-year pro forma.
- Rent growth.
- Expense inflation.
- Loan amortization.
- Equity buildup.
- IRR.
- NPV.
- Terminal value.
- Sensitivity analysis.
- Scenario comparisons.
- Refinancing.
- Exit strategy.
- Tax-related modeling.

Advanced screens must inherit the current evaluation context.

Never create an isolated advanced-mode experience.

## 7.7 Investment Decision

Provide:

- Financial feasibility assessment.
- Financing feasibility assessment.
- Operational risk assessment.
- Market risk assessment.
- Data completeness.
- Assumptions requiring validation.
- User-defined investment criteria.
- Investment notes.
- Decision status.

Supported decision statuses:

- Under evaluation.
- Shortlisted.
- On hold.
- Rejected.
- Pursuing acquisition.
- Acquired.

Do not present an automated assessment as a guaranteed investment outcome.

# 8. Workspace and Persistence

Create the following domain entities:

- Workspace.
- User.
- Property.
- Evaluation.
- EvaluationStep.
- Scenario.
- Financing.
- IncomeAssumption.
- ExpenseAssumption.
- CalculationRun.
- CalculationResult.
- InvestmentDecision.
- Attachment.
- AuditEvent.

A property and its evaluation must be separate entities.

Preserve historical assumptions and calculation results.

Each calculation run must record:

- Input snapshot.
- Calculation engine version.
- Execution timestamp.
- Output snapshot.
- Validation status.

Historical calculations must remain reproducible.

# 9. Authentication and Deployment Modes

Support two deployment profiles.

Local mode:
- Authentication disabled.
- Default local workspace.
- SQLite.
- Persistent local storage.
- Import and export.

Hosted mode:
- Authentication required.
- PostgreSQL.
- User-specific workspaces.
- Authorization.
- Tenant isolation.
- Audit logging.

Do not couple financial calculations or domain services to authentication sessions.

# 10. User Experience Requirements

Implement:

- Persistent application shell.
- Consistent navigation.
- Breadcrumbs.
- Property context header.
- Workflow progress indicator.
- Autosave status.
- Clear form validation.
- Helpful empty states.
- Confirmation for destructive actions.
- Explainable financial metrics.
- Progressive disclosure.
- Responsive layouts.
- Accessible controls.

Advanced sections should be collapsed or optional by default.

Avoid displaying every possible financial field simultaneously.

Avoid excessive cards, decorative charts, unnecessary gradients, oversized headings, and disconnected dashboards.

Prefer a clean, professional financial application aesthetic.

# 11. Performance and Reliability

Establish measurable performance budgets.

- Initial page load target: under 2 seconds under representative local conditions.
- Standard input interactions: under 200 ms.
- Standard underwriting calculation: under 500 ms.
- No full-page reload during SPA navigation.
- No loss of saved evaluation data after navigation or restart.
- Graceful handling of API and calculation failures.
- No unnecessary calculation execution.
- Cache expensive calculations using versioned input fingerprints.

Use decimal-safe financial arithmetic.

Implement unit tests for formulas and integration tests for complete evaluation workflows.

# 12. Security

Implement secure authentication and authorization for hosted mode.

Protect workspace boundaries at the API and persistence layers.

Validate all user input on the backend.

Never trust frontend-only authorization.

Protect credentials and secrets.

Implement secure file handling and appropriate upload validation.

Do not expose local database files or private evaluation data through public routes.

# 13. Quality Assurance

Required testing:

- Financial calculation unit tests.
- Financial regression tests against the existing application.
- API integration tests.
- Database persistence tests.
- Evaluation workflow tests.
- Scenario comparison tests.
- Authentication and authorization tests.
- End-to-end UI tests.
- Responsive and accessibility tests.
- Performance tests.

Test interrupted workflows, application restarts, incomplete evaluations and historical result retrieval.

# 14. Implementation Sequence

Phase 0: Repository discovery and current-state assessment.

Phase 1: Product information architecture and UX wireframes.

Phase 2: Backend and financial calculation modernization.

Phase 3: Local persistence and workspace implementation.

Phase 4: Vue application shell and design system.

Phase 5: Property evaluation workflow.

Phase 6: Dashboard, history and comparison.

Phase 7: Advanced analysis and reporting.

Phase 8: Regression testing and release.

Phase 9: Hosted authentication and multi-user readiness.

Do not skip discovery and wireframing.

Do not implement all phases in one uncontrolled code-generation task.

# 15. Definition of Done

The redesign is complete when:

1. The application runs locally without requiring authentication.
2. Users can create and save property evaluations.
3. Users can resume incomplete evaluations.
4. Users can navigate through a coherent guided workflow.
5. Advanced screens preserve evaluation context.
6. Existing financial calculations have regression coverage.
7. Results can be explained and reproduced.
8. Multiple properties can be compared.
9. Historical evaluations remain accessible.
10. The dashboard summarizes actual user activity.
11. Data persists across application restarts.
12. The architecture supports a future authenticated hosted deployment.

# 16. Mandatory Agent Instructions

Act as a senior product designer, UX architect, principal software architect and full-stack engineering lead.

Treat this document as the product direction, not permission to blindly implement every feature.

First inspect the existing repository.

Then produce the current-state assessment and proposed screen architecture.

Next create the detailed wireframes and interaction specifications.

Only after the UX direction is approved should implementation begin.

Preserve working business logic.

Do not remove existing capabilities without documenting the impact.

Do not introduce microservices or unnecessary infrastructure.

Do not build decorative dashboards.

Do not treat advanced mode as a separate application.

Do not make assumptions about existing code, calculations or persistence without inspecting them.

Every implemented feature must have an explicit user story, acceptance criteria and tests.

The primary success criterion is that an investor can move from a property opportunity to a well-understood, saved investment decision through a cohesive and intuitive workflow.