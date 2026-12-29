# Phase 31 Listings Module Specification

## Status

Approved 2026-12-28 (user approval; archive-block and manual-leased rulings below). Platform track: P1, first module after the Phase 30 UX overhaul. Roadmap: `docs/plans/2026-12-25-platform-roadmap.md`.

## Problem and Goals

The app evaluates deals but has no record of an asset the owner actually holds. Leasing, Rent and Ledger, and Maintenance all need a unit to attach to.

Goals:

- Record properties and units as managed assets, created by converting a closed deal or by hand.
- Track a unit's status and its listing history (asking rent, availability, where it is posted).
- Keep the link to the originating deal, so estimated-versus-actual can compare underwriting with real asking and signed rent later.

Success: an owner can convert a deal into a property, see its units, record a listing, and later see what the unit asked over time.

## Scope

### In scope

- `Property`, `Unit` and `Listing` records, with API, persistence, an Alembic migration and Vue screens (list, detail, forms).
- Convert-from-deal for single-family (one unit) and multifamily (units from the deal's unit mix).
- Unit status and listing lifecycle, with a status history.
- Single-user, local mode only, matching the app today.

### Out of scope

- Any public page, public feed, syndication or renter-facing surface. Record only (user decision, 2026-12-28).
- Search, map, chat, renter portal, plans, photos upload pipeline beyond attachment links already supported.
- Organizations, staff, roles, owner portals. Records must stay compatible with adding an owner id later.
- Leases, rent, deposits, maintenance. Leasing will own the `leased` transitions.

## Users and Scenarios

- Owner closes on a deal and converts it into a property with its units.
- Owner marks a vacant unit as listed at an asking rent, records the sites it is posted on, later ends the listing (rented, withdrawn or expired).
- Owner reviews a unit's listing history to see asking rent changes and days on market.

## Assumptions and Decisions

- **D1 [Decision]** Three tables: Property, Unit, Listing (trade-off table agreed in conversation, option A). A unit has many listings over time, at most one active.
- **D2 [Decision]** Record only: no publishing, no public surface.
- **D3 [Assumption]** A deal converts at most once per property. A deal keeps its decisions and snapshots untouched. The property stores the deal id as a reference.
- **D4 [Assumption]** Single-family deals create one unit. Multifamily deals create one unit per row of the deal's unit mix, expanded by count.
- **D5 [Assumption]** Unit status is `vacant`, `listed`, `leased`, `offline`. Listing creation sets `listed`, ending a listing sets `vacant` (or `leased` only when Leasing exists). Until Leasing ships, an ended-as-rented listing sets `leased` by the owner's explicit choice.
- **D6 [Decision, supersedes the cents assumption]** [Evidence] Existing deal money is dollars as `float` (`Money` in `backend/app/models/schemas/evaluations.py`, `monthly_rent` in `domain.py`). Listing and unit money therefore uses the same `Money` type in dollars, USD only. Cents are a later platform-wide change, not this phase.
- **D10 [Decision]** Archiving a property is blocked while any of its units has an active listing (user, 2026-12-28). The API returns 409 with the unit ids; the owner ends the listing first.
- **D11 [Decision]** Ending a listing as `rented` lets the owner set the unit to `leased` manually (user, 2026-12-28). Leasing later takes over that transition.
- **D12 [Evidence-based ruling]** A multifamily unit-mix row holds only label, count, monthly rent and vacancy, not beds, baths or square feet. Conversion copies label and monthly rent (as target rent) and leaves beds, baths and square feet empty (nullable). Single-family copies `sq_ft` from the deal's property details and leaves beds and baths empty.
- **D13 [Ruling]** Conversion requires deal status `closed`, matching the spec's "closed deal" scenario. Properties can also be created by hand with no deal.
- **D7 [Assumption]** UI follows the Phase 30 design system (PrimeVue controls, `DataToolbar`, `EmptyState`, tokens). Native selects stay per the 30d amendment.

## Functional Requirements

### REQ-3101: Property registry

- Behavior: create, read, update and archive properties. Fields: name, address, property type, optional originating deal id, notes. Archive hides a property from lists but keeps its records, and is blocked while a unit has an active listing (D10).
- Acceptance criteria: API and UI cover each action. Archived properties are excluded from default lists and shown with a filter. Validation rejects an empty name or address.

### REQ-3102: Unit registry

- Behavior: units belong to one property. Fields: label, beds, baths, square feet (all optional), status, target rent (optional, dollars), notes. Units can be added, edited and archived.
- Acceptance criteria: a unit cannot exist without a property. When given, beds and baths must be zero or more (zero beds is a studio) and square feet must be greater than zero. Unit labels are unique within a property.

### REQ-3103: Convert a deal to a property

- Behavior: from a deal, "Convert to property" creates a property and its units (D3, D4) and links it back to the deal.
- Acceptance criteria: the deal must be `closed` (D13). Single-family creates one unit. Multifamily creates units equal to the sum of unit-mix counts, copying label and monthly rent per D12; labels get a numeric suffix per unit (for example "2BR 1", "2BR 2"). Converting the same deal twice is blocked with a clear message that links to the existing property. The deal record and its snapshots are unchanged after conversion.

### REQ-3104: Listings

- Behavior: a listing records asking rent, available date, channels (free-text tags such as "Zillow"), description and status `active`, `ended`. Ending a listing records an end date and an end reason: `rented`, `withdrawn`, `expired`.
- Acceptance criteria: a unit can have at most one active listing, enforced in the API and the database. Creating a listing sets the unit to `listed`. Ending it applies D5. Asking rent must be greater than zero. Available date may be in the past (already vacant).

### REQ-3105: Listing history and days on market

- Behavior: a unit detail shows all its listings, newest first, with asking rent, dates and end reason, plus days on market per listing.
- Acceptance criteria: days on market equals the end date (or today for an active listing) minus the start date, in whole days, never negative. Asking rent changes on an active listing are recorded as history rows, not overwritten.

### REQ-3106: Screens and navigation

- Behavior: a Properties entry in the shell replaces the Listings placeholder. Property list, property detail (units), unit detail (status, listings), and forms for each, built to the Phase 30 anatomy: page header with lede, toolbar, table or cards, empty state, loading and error states.
- Acceptance criteria: each screen has an empty, loading and error state. Keyboard operation and 320 px layout pass the existing axe loop. Every control is a PrimeVue component or an approved native exemption.

## Non-Functional Requirements

### NFR-3101: Compatibility

- Behavior: existing deals, snapshots and decisions behave identically. The migration is additive.
- Acceptance criteria: all existing backend and frontend tests pass unchanged. The migration upgrades and downgrades cleanly on a throwaway database. Agents never run Alembic against the real database.

### NFR-3102: Owner-ready shape

- Behavior: records carry no owner or organization column yet, but every repository access goes through a single access point that can take an owner filter later.
- Acceptance criteria: no endpoint reads another table directly. A note in the plan names the one place an owner filter would be added.

### NFR-3103: Performance

- Behavior: list and detail screens stay responsive at 1,000 properties and 5,000 units.
- Acceptance criteria: list endpoints paginate and the property list query uses an index on archived state. The existing bundle-size budget is not exceeded by more than 5 percent gzip. [Assumption: budget unchanged from Phase 30.]

## Errors, Data, and State

- Status transitions: `vacant -> listed` (listing created), `listed -> vacant | leased` (listing ended), `vacant <-> offline` and `leased -> vacant` by the owner. Anything else (including `leased -> offline` and any change to a `listed` or archived unit) returns 409 `INVALID_STATE`. Writes are conditional on the status that was validated, so a race with another tab cannot overwrite a listed unit.
- Final-review rulings (2026-12-28): edits are last-write-wins (no `expected_revision`) in this phase; per-unit listing history and per-property unit lists are not paginated (bounded in practice; conversion is capped at 500 units); an archived unit frees its label (partial unique index on `archived = false`) and has no restore route yet; archiving a property while another tab creates a listing has a small residual window (single-user local app), unit-level writes are conditional.
- Deleting is archive-only. Hard delete is not offered.
- Conflict handling for edits follows the existing revision pattern used by deals. [Assumption: reuse that pattern; confirm in the plan.]
- Data classification: addresses are personal-adjacent data. No renter or tenant data is stored in this phase.

## Financial Constraints

- Formulas: days on market as in REQ-3105. No derived financial metrics in this phase.
- Units and periods: rent is a monthly amount in USD (cents internally, dollars in the UI).
- Defaults and benchmarks: none. Target rent is optional and not defaulted from underwriting.
- Estimate and disclaimer requirements: asking rent is an owner-entered value, not a market estimate or guarantee. Any later comparison with underwriting is decision support only.

## Testing and Validation

- Backend: repository and API tests for CRUD, conversion (single-family, multifamily, double-convert block), one-active-listing constraint, status transitions, and days on market boundaries (same day, negative guard).
- Frontend: component tests for the three forms and the conversion action; empty, loading and error states for each screen.
- E2E: convert a deal, create and end a listing, check history. Add the new routes to the 320/1280 axe loop.
- Review focus: converting a deal with an empty unit mix, a unit mix count of zero, ending an already ended listing, creating a second active listing from two tabs, and archiving a property with an active listing.

## Risks and Open Questions

| Risk or question | Impact | Mitigation or owner |
| --- | --- | --- |
| Unit status will be shared with Leasing | A later module may need different transitions | Keep transitions in one service, document them as the contract |
| No owner column yet | A later multi-owner migration touches every table | NFR-3102 single access point; additive migration later |
| Money stays float dollars like deals | Rounding in later ledger work | Cents move is a later platform change (D6) |
| Archiving a property with an active listing | Orphaned active listing | Blocked (D10) |
| Free-text channels | Messy data for later syndication | Accept for now; revisit if a feed is ever added |

**Confidence:** High on scope and data shape (decisions confirmed, money verified in code); Medium on screen detail, which the plan settles.
