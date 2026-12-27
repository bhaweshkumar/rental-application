# Product Specification: Rental Investment Decisions

**Status:** Approved by the owner 2026-12-24. Phase 1 implemented on branch agents/vue-redesign, acceptance e2e run pending; Phases 2-5 detailed acceptance criteria still require review per section 8

**Scope:** Detailed first-release requirements and phased product roadmap

**Amendment A1 (2026-12-26, owner request):** widens product scope to Flip,
Wholesale, and short-term rental analysis. See section 2.1. Phases 1-5 and
FR-01 to FR-06 are unchanged.

## 1. Purpose

Help individual rental investors, especially beginners, make informed decisions
about a property's fit using transparent assumptions, financial estimates, and
risks. Experienced investors must also be able to work efficiently.

The primary outcome is a recorded decision on one property. Property
comparison, investor education, advanced analysis, and portfolio management
support that outcome. Estimates are decision support, not guarantees or legal,
tax, or investment advice.

The governing product direction and metric are in
[north-star.md](../product/north-star.md).

## 2. Scope and delivery

The first release targets US residential rental properties, including larger
multifamily properties. Inputs are entered manually; the property is assessed
using property-level totals. The release runs locally for one user without
requiring login. It does not depend on external data providers.

Existing capabilities remain available unless a later implementation explicitly
changes them. Later phases add comparison, deeper guidance, advanced analysis,
portfolio management, and hosted delivery. Detailed requirements for those
phases are not yet approved.

### 2.1 Amendment A1: strategy expansion (2026-12-26)

The owner widened the product from long-term rental decisions to investment
strategies beyond buy-and-hold. This amendment sets scope and principles only.
It adds no behavior; each strategy needs its own scoped spec and plan before
any code.

**In scope, as additions to existing capabilities:**

- **Short-term rental (STR):** nightly-rate and occupancy based underwriting of
  a property held as a rental.
- **Flip:** buy, renovate, and sell analysis (all-in cost, sale price, profit,
  return on investment, holding period).
- **Wholesale:** contract-assignment analysis (maximum allowable offer,
  assignment fee, end-buyer spread).
- **Multifamily unit mix:** per-unit rent and vacancy detail as an optional
  extension. Property-level totals stay valid (FR-01).
- **Analysis tools:** scenarios, sensitivity, and a Quick mode that apply to
  every supported strategy.

**Principles:**

1. **Additive.** Long-term rental assessments, formulas, defaults, results, and
   routes keep working. Flip, Wholesale, and STR do not change existing
   calculations. Routes and sub-navigation may be added or reorganized.
2. **Strategy-specific completeness.** FR-05 completeness is defined per
   strategy. Each strategy spec names the inputs that make a pursue/pass
   assessment complete; investigate-further stays available with gaps shown.
   Rent and financing requirements in FR-01 and FR-03 apply to rental
   strategies (long-term and STR), not to Flip or Wholesale.
3. **Same decision loop.** Pursue, Pass, and Investigate further, immutable
   snapshots, and outdated marking apply to every strategy. A snapshot records
   its strategy.
4. **Unknown is not zero.** The distinction in FR-01 to FR-04 applies to every
   new input and result.
5. **Assumptions are visible.** Defaults for the new strategies (for example
   closing costs, occupancy, seller or end-buyer margins, the 70% rule) are
   labeled editable assumptions with requirement IDs, never silent defaults or
   market facts.
6. **Decision support only.** Flip and Wholesale outputs are estimates, not
   profit guarantees or legal advice. Wholesale rules vary by state; the
   product does not state that any contract assignment is legal.
7. **Local-first.** Hosting, marketplace, and payments stay out of scope
   (separate deployment gate, section 8 Phase 5).

**Open items for the strategy specs:** the exact complete-assessment input sets
for Flip, Wholesale, and STR; STR market data and seasonality treatment;
wholesale legal disclosure wording; how each strategy's verdict maps onto
`pass`, `investigate`, and `fail`; and whether comps and ARV rules are shared
across Flip and Wholesale.

## 3. Current starting point

- The existing [wizard](../../rental_platform/pages/deal_verdict_wizard.py)
  collects property, rent, financing, and expense inputs.
- [Verdict calculations](../../rental_platform/services/verdict_service.py)
  classify missing inputs as `Fail` and currently require financing values.
  Supporting incomplete assessments and cash purchases changes that behavior.
- Existing [underwriting services](../../rental_platform/services/underwriting_service.py)
  implement financial calculations. The new workflow must reuse or deliberately
  adapt them without silently changing existing formulas or other workflows.
- The backend [router](../../backend/app/routers/router.py) includes authentication
  routes; deal endpoints still need implementation. The backend deal model
  associates a deal with a user. Local no-login access and future account
  ownership therefore require an explicit compatibility design.
- Other analysis pages already exist. Their presence does not establish that
  they satisfy this specification's persistence or decision requirements.

## 4. First-release user journey

1. Start the local application without creating an account.
2. Create or resume an assessment for a residential rental property.
3. Enter known property, income, expense, and purchase information.
4. Choose cash purchase or financing and enter the relevant details.
5. Review estimates, assumptions, gaps, and results against editable criteria.
6. Record **Pursue**, **Pass**, or **Investigate further**.
7. Reopen the assessment and review the decision and its original inputs.

Users may save incomplete work and return later. An incomplete assessment is
not automatically a negative investment decision.

## 5. First-release functional requirements

### FR-01: Property and income

- Create, name, save, reopen, and edit an assessment.
- Record a US property location, residential property description, unit count,
  purchase price, expected monthly rental income, and optional other income.
- When other income is blank, use zero as a clearly labeled, editable
  assumption.
- Support one or more units through property-level totals; per-unit rent rolls
  are not required for this release.
- Distinguish an unknown value from an explicitly entered zero. Require a
  positive purchase price for a complete pursue/pass assessment. Allow explicit
  zero rent, with a warning to verify it.
- Display the units and time period of every financial input.

**Acceptance:** A user can reopen saved single-family and larger multifamily
assessments with their entered totals intact. An unknown rent is not treated as
an entered zero.

### FR-02: Expenses and assumptions

- Allow either an explicit total operating expense or an itemized breakdown.
  Label whether amounts are monthly or annual and normalize them consistently.
- A complete itemized breakdown requires property taxes, insurance, management,
  maintenance, HOA, utilities, and other expenses. Each category can be
  explicitly zero.
- Never add the total and its component items together. Keep the chosen entry
  method and show missing detail in the assessment.
- Allow explicit zero expenses with a warning; unknown expenses remain missing.
- Make vacancy and other calculation assumptions visible and editable. Label
  defaults as assumptions, not verified market facts.
- Explain whether vacancy applies to rent, other income, or both, and preserve
  the existing calculation's behavior unless an approved change specifies
  otherwise.

**Acceptance:** Equivalent monthly and annual expenses produce equivalent
annual totals. Switching expense methods does not double-count expenses.
Unknown and explicit zero amounts remain distinguishable after reopening.

### FR-03: Purchase and financing

- Require an explicit choice between a cash purchase and financing for a
  complete pursue/pass assessment.
- For financing, capture the information needed to calculate principal and
  debt service: down payment or loan amount, annual interest rate, and term.
  Validate ranges and allow an explicit zero interest rate.
- For cash purchases, do not require loan inputs. Annual debt service is zero
  and DSCR is **not applicable**, not zero or a failed criterion.
- Make acquisition costs and any rent-ready repairs visible as entered
  assumptions; do not imply that omitted costs are verified to be zero.
- Mark total initial cash required and cash-on-cash return unavailable until
  closing costs and rent-ready repairs are entered, including explicit zero.

**Acceptance:** Cash and financed examples can each be assessed without
inventing loan data. Zero-interest financing produces a valid payment.
Missing or invalid financing inputs cannot produce a complete pursue/pass
assessment.

### FR-04: Results and criteria

- Show estimated annual net operating income, monthly cash flow before tax,
  cap rate, cash-on-cash return, total initial cash required, and DSCR when
  applicable.
- Show calculation inputs, assumptions, units, and relevant warnings alongside
  results. If a necessary input is unknown or a denominator is invalid, mark
  the affected result unavailable and explain why; do not display a fabricated
  zero or a successful result.
- Provide clearly labeled, editable starting benchmarks. Explain each result
  against the investor's selected criteria and show why a criterion is not
  applicable or cannot be evaluated. Defaults are not lender approval rules or
  universal recommendations.
- Start with the existing preferred thresholds of $300 monthly cash flow and
  1.20 DSCR. The DSCR criterion does not apply to cash purchases.
- Provide concise explanations of key terms for beginners without forcing
  experienced users through a separate learning flow.
- Apply existing financial formulas and units consistently; any formula or
  benchmark changes require explicit review and regression tests.

**Acceptance:** Known cash and financed examples produce auditable results
consistent with their stated assumptions. A cash purchase displays DSCR as not
applicable. Missing inputs and zero denominators are not presented as valid
numeric results.

### FR-05: Decision and history

- Allow **Pursue**, **Pass**, and **Investigate further** as user decisions,
  distinct from any computed assessment.
- Pursue/pass require a positive purchase price, explicitly entered rent and
  expenses, and a valid cash or financed purchase choice. Investigate further
  may be recorded with missing inputs, which must be shown. (For Flip,
  Wholesale, and STR the required set is defined per strategy; see section 2.1.)
- Warn before recording decisions based on explicit zero rent or expenses.
- Save each decision with its timestamp, decision type, assessment inputs,
  assumptions, criteria, calculation results, and missing-input list as a
  snapshot.
- Retain prior snapshots. When a relevant input, assumption, or criterion
  changes, mark the prior decision outdated until the investor records a new
  decision; do not silently rewrite history.
- Archive assessments rather than deleting them. Archived assessments retain
  their decision history and remain included in local metrics.

**Acceptance:** Incomplete pursue/pass is blocked with an actionable list of
gaps; investigate further remains available. Editing an assessment preserves
the old snapshot and visibly marks the decision outdated after reopening.

### FR-06: Local persistence and data control

- Persist assessments and decision snapshots locally across app restarts.
- Keep persistence behind a local-only backend API. The frontend must not
  access the database directly. Provide clear errors when saving or loading
  fails; do not claim a save succeeded.
- Support a single local user without an interactive login. Preserve a clear
  path to account ownership and authorization before hosted deployment.
- Bind local services to loopback by default. The implementation must address
  unauthorized local and browser-origin requests; loopback binding alone is
  not sufficient authorization. Do not enable a login bypass in hosted mode.
- Use a per-installation secret in a user-only local file. The frontend reads
  it server-side and presents it to the local API; hosted mode never accepts it.
- Preserve existing user data and document any migration or recovery steps.
  No data is sent to external analytics services in the local release.
- Offer an explicit import of existing CRM JSON deals. Preserve the source
  file, detect duplicates, and report imported, skipped, and failed records.

**Acceptance:** Saved assessments and immutable decision snapshots survive a
restart. A failed save is reported. Local no-login behavior cannot be enabled
in a hosted deployment without an explicit secure design.

## 6. North Star measurement

The North Star is **monthly investors who complete an assessment and record a
decision**, with the tiered completeness rules in FR-05. Count an investor once
per month and report pursue, pass, and investigate-further decisions separately.
An investigate-further decision with visible gaps qualifies under the approved
definition; it must not be reported as a complete pursue/pass assessment.
The metric is unchanged by Amendment A1: a decision on any supported strategy
counts. Report the strategy as an additional breakdown next to decision type.

For the local single-user release, record only the local information necessary
to derive this measure and the decision-type breakdown. A local profile can
represent one installation, not a verified unique investor across devices.
Do not claim an aggregate investor count or transmit usage data without a
separately approved consent and identity design. Assign decisions to the UTC
calendar month when recorded. Keep archived assessments and their decision
history in the local metric. No permanent deletion or correction workflow is
specified for the first release.

## 7. Non-functional requirements

- **Correctness:** Validate financial input ranges, periods, percentage
  boundaries, zero denominators, and cash versus financed cases.
- **Transparency:** Identify missing inputs, assumptions, limitations, and
  unavailable outputs. Do not present defaults as current market facts.
- **Privacy:** Keep local financial and usage data on the device. Avoid
  including sensitive property or financial details in logs.
- **Reliability:** Surface persistence and API errors and preserve existing
  data during changes. Reopening must reproduce recorded snapshots.
- **Usability:** Provide a guided beginner path with understandable terminology
  and an efficient path for experienced investors.
- **Compatibility:** Preserve existing workflows and results except where this
  specification explicitly changes the decision workflow. Keep frontend
  calculations, backend persistence, and migrations in their established layers.

## 8. Implementation phases

| Phase | Outcome | Scope and exit gate |
| --- | --- | --- |
| 1. Local decision foundation | An investor can record and revisit an informed decision. | Deliver FR-01 through FR-06 and local measurement, including core financing and underwriting (Features 3 and 4). Exit when cash, financed, incomplete, and edited-after-decision journeys pass acceptance tests. |
| 2. Market, rehab, and comparison | Investors can assess the property's context and compare alternatives. | Complete market and regulatory intake (Feature 1), acquisition and rehab modeling (Feature 2), and comparison. Exit when assumptions, missing data, costs, and comparisons are explainable and tested. |
| 3. Advanced analysis and cash planning | Investors can explore long-term and operational scenarios. | Complete projections and DCF (Feature 5), refinance and tax modeling (Feature 6), and Profit First allocation (Feature 7). Exit when reviewed formulas, edge cases, and assumptions are tested. |
| 4. Portfolio and lead management | Investors can manage prospective deals and existing holdings. | Expand the manual lead pipeline foundation for Feature 8 and define actual-versus-estimated portfolio workflows. Exit when saved records and status transitions survive restart. |
| 5. Optional integrations and hosting | Investors can opt into external data and lead automation; hosted accounts become possible. | Complete webhook automation (Feature 8) and external data sourcing (Feature 9). Support local-first integrations where practical; define hosting, consent, ownership, migration, and security as separate deployment gates. |
| 6. Strategy expansion (Amendment A1) | Investors can analyze STR, Flip, and Wholesale deals, plus scenarios, sensitivity, Quick mode, and multifamily unit mix, in the same decision loop. | Added 2026-12-26. Detailed requirements are not yet approved; each strategy needs a scoped spec and plan. Start only after the Phase 1-5 acceptance e2e run passes. Hosting stays a separate gate. |

The map below assigns each existing feature to a completion phase. The original
specifications are historical inputs, not evidence that functionality works or
that every original assumption is still appropriate. Validate and update their
requirements before implementation when they conflict with the North Star,
current facts, or correct financial treatment. Do not silently change existing
formulas, defaults, or workflows. Detailed acceptance criteria for Phases 2–5
require review before implementation.

### Feature completion map

| Feature | Existing foundation and remaining work | Completion |
| --- | --- | --- |
| [1. Market and regulatory intake](feature-1-macro-filter.md) | State and market selections and some risk labels exist. Complete the explainable assessment and vacancy scenarios, with sourced, dated, user-visible assumptions. Review the original fixed state scores and automatic vacancy adjustments before adopting them. | Phase 2 |
| [2. Acquisition and rehab](feature-2-acquisition-rehab-modeler.md) | Rehab and equity estimates exist. Add adjustable cost assumptions, total capital needed, and all-in versus ARV visualization. External ARV lookup depends on Feature 9. | Phase 2 for manual modeling; Phase 5 for optional external ARV |
| [3. Capital markets](feature-3-capital-markets-simulator.md) | Loan payment calculation and loan-type selection exist. Support cash and financed decisions, configurable criteria, and clear FHA eligibility/occupancy disclosures. Review loan-specific assumptions against current authoritative sources. | Phase 1 for the core decision workflow; Phase 3 for advanced loan scenarios |
| [4. Underwriting](feature-4-underwriting-engine.md) | NOI, DSCR, cap rate, and cash-on-cash calculations exist. Complete cash-purchase handling, input completeness, unavailable results, and explainable criteria without silently changing formulas. | Phase 1 |
| [5. Proforma and DCF](feature-5-proforma-dcf-generator.md) | Growth-based projections exist. Add and validate discounted cash flow, terminal value, and IRR, including unavailable or ambiguous results. | Phase 3 |
| [6. BRRRR refinance and tax](feature-6-brrrr-refinance-modeler.md) | Basic refinance and depreciation estimates exist. Model outstanding loan payoff, refinance costs, cash recovered, and remaining capital; review the “infinite return” and tax-free claims rather than presenting them as guarantees. | Phase 3 |
| [7. Profit First allocation](feature-7-profit-first-blueprint.md) | Annual bucket allocations exist. Complete allocation validation, operating-expense limit comparison, warnings, and a clearly assumed sweep schedule. | Phase 3 |
| [8. Lead funnel](feature-8-automated-lead-funnel.md) | Manual local deal save/load exists. Complete pipeline statuses and management first, then optional webhook intake, enrichment, and notification with explicit missing-data handling. | Phase 4 for manual pipeline; Phase 5 for automation |
| [9. Data integration](feature-9-data-integration-strategy.md) | A provider client exists. Complete credential configuration, standardized property/rent results, error handling, and CSV import; review provider availability and terms before selecting integrations. | Phase 5 |

### Cross-feature release gates

- **Phase 1:** Test Feature 3's cash/financed core and Feature 4's calculations,
  missing inputs, editable criteria, and decision snapshots. When FHA is
  offered, provide the reviewed disclosure rather than treating selection as
  lender approval.
- **Phase 2:** Test both market scenarios and explicit vacancy assumptions;
  test the original light/heavy rehab examples, custom rates, capital needed,
  and chart values. Preserve manual ARV entry when no provider is configured.
- **Phase 3:** Test the original proforma growth examples, valid and
  unavailable IRR, refinance payoff and fee examples, capital remaining, and
  allocation totals and expense-limit warnings. Record any approved deviations
  from the historical specifications.
- **Phase 4:** Test manual pipeline creation, status changes, save/reload,
  import, and isolation between prospective deals and existing holdings.
- **Phase 5:** Test provider responses and failures with fixtures, missing
  credentials, CSV validation, webhook authentication, duplicate deliveries,
  enrichment failure, and user notification. External data use requires
  informed opt-in; local inbound connectivity must not expose the app publicly
  by default. Hosted deployment has its own authorization and migration gate.

Existing capabilities stay available unless an approved change explicitly
modifies them. Features assigned to later phases must not block Phase 1's
manual decision workflow. Phase ordering is a planning recommendation;
dependencies, provider availability, and estimates require separate plans.

## 9. Validation and release gate

- Add focused tests for cash and financed purchases, zero versus unknown
  values, expense entry modes, missing-input gating, editable criteria, and
  outdated decision snapshots.
- Test monthly metric counting and the decision-type breakdown without
  transmitting local data.
- Exercise save, reload, restart, migration, and explicit failure paths.
- Verify existing shared calculations and workflows do not regress.
- Run `pytest tests/` for frontend changes and `cd backend && pytest tests/`
  for backend changes; run both when a phase crosses those boundaries.

## 10. Decisions required during implementation planning

1. Specify local secret provisioning, ownership, and migration without exposing
   an unauthenticated hosted API.
2. Define how existing verdict thresholds map to editable criteria without
   silently changing other workflows.
3. Define validation limits for itemized expense and financing fields.
4. Define how local metric records are derived from retained decision snapshots.
5. Define persistence schemas, API contracts, migration strategy, and snapshot
   versioning against the existing domain model.
6. (A1) For each new strategy, define the complete-assessment input set, its
   default assumptions as requirement IDs, its verdict mapping, and how a
   snapshot records the strategy.
