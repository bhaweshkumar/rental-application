# Phase 5 Enrichment and External ARV Specification

## Status

Approved by the owner on 2026-12-24 after scoping answers (see Decisions), for
subproject 5b. It builds on 5a (`phase-5-provider-settings-spec.md`).

## Problem and Goals

With a key and consent from 5a, an investor can preview provider data but cannot
use it. This subproject lets the investor apply individual provider suggestions
to an evaluation, and records where each applied number came from, so a later
decision review can tell typed values from provider values. The provider value
estimate may become an ARV, which Feature 2 lists as an optional external
lookup. A provider value never overrides the investor.

## Scope

### In scope

- A suggestions panel on the Property step using the existing lookup route.
- Applying one suggestion at a time through the normal save path.
- Source labels and a saved-only provenance record in the evaluation and in
  saved snapshots.

### Out of scope

- Automatic or background lookups, lookups at evaluation creation or import,
  bulk apply, caching provider results, bedrooms, bathrooms, lot size, comparable
  properties as inputs, other providers, webhook enrichment (5d).

## Decisions (owner, 2026-12-24)

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-1 | A "Look up property data" action on the Property step shows suggestions beside the matching fields. Nothing is written until the investor clicks the button for one value and the save succeeds. | Auto-fill of empty fields |
| D-2 | Suggestible values: square feet, year built, asset type, annual property tax, monthly rent, and the provider value estimate as an ARV. Bedrooms, bathrooms, lot size and comparables are shown for reference only. | Facts and rent only |
| D-3 | Applied values carry a provenance note per field (provider, retrieval date, and the provider's range for rent and ARV), shown as a label beside the field and kept in saved snapshots. Editing the value removes the label. | No source record |
| D-4 | A field that already has a saved value is never replaced silently: the suggestion shows the provider value next to the saved one with an explicit "Replace" button. A field that is empty or shows an unsaved default offers "Use this". | Never offer to overwrite |

Rulings I made, open to correction:

- The provider value is the current as-is market value, not an after-repair
  value. It is labeled that way everywhere and applying it to ARV is an explicit
  investor choice with that wording on the button.
- The rent estimate is for a single unit. It is offered for apply only when the
  asset type (saved or suggested) is Single-Family, Condo or Townhome, or the unit
  count is 1; otherwise it is shown for reference as "per-unit estimate".
- The annual property tax suggestion is offered only when the expense entry mode
  is itemized, because the field is not used in the other modes.
- Provider property types map to the app's list only when unambiguous: Single
  Family to Single-Family, Condo to Condo, Townhouse to Townhome. Multi-Family,
  Apartment, Manufactured and Land produce no asset type suggestion.
- The lookup uses the evaluation's saved address; no address is typed here. An
  evaluation without an address cannot look up.
- `ENGINE_VERSION` stays as is: no calculation or results block changes. The
  snapshot gains an additive saved-only `inputs.provider_sources` group;
  `schema_version` stays 2.
- Asset type has no unsaved-default state: the shown value is treated as saved and
  the suggestion offers "Replace"; when the saved value equals the suggestion
  (for any suggestible field) the button reads "Record source" and changes only the
  provenance.
- Provenance is a note about a value, not an input: a provenance-only change, a
  null removal or a stale drop never bumps the revision or marks a decision
  outdated. Provenance values are typed per key (integer for square feet and year
  built, text for asset type, non-negative number for the rest; booleans rejected).
  A mismatch returns 422 with code `PROVIDER_SOURCE_MISMATCH` and the field key.
- Applying a property tax value saves the expenses group, which under Phase 2 A2
  REQ-011 sets any unset itemized expense to an explicit 0. The panel says so
  next to that button.

## Requirements

- REQ-521 (lookup shape): the 5a lookup property section gains
  `asset_type_suggestion` (an allowed asset type or null) using the mapping in
  the rulings. The sections' other fields are unchanged.
- REQ-522 (provenance input): the evaluation update accepts an optional
  `provider_sources` group keyed by `sq_ft`, `year_built`, `asset_type`,
  `monthly_rent`, `annual_property_taxes` or `arv`. Each entry has `provider`
  (only "RentCast"), `retrieved_at` (UTC, not in the future by more than five
  minutes), `value` (the applied value) and, for `monthly_rent` and `arv` only,
  optional `range_low` and `range_high` (non-negative, low not above high). An
  entry whose `value` differs from the stored field value after the same update
  returns 422 and stores nothing. A null entry removes it.
- REQ-523 (stale entries): an entry is live only while the stored field value
  equals its `value`. A changed or cleared field makes the entry stale: it is not
  shown, not returned, not written to snapshots, and is dropped on the next save.
- REQ-524 (output): the evaluation detail inputs and saved snapshots include live
  entries as `inputs.provider_sources`. Snapshots saved before this change reopen
  unchanged. Verdict, completeness, results and the decision gate are unchanged.
- REQ-525 (no automatic calls): the only provider calls come from an explicit
  click on the Property step. A call needs a key, consent and a saved address
  (5a gating applies). No provider data is stored except through REQ-522.
- REQ-526 (suggestions panel): the Property step shows the action only when a
  key and consent exist, with the 5a per-lookup notice. Each suggestion shows
  the provider value, its source and date, the provider range for rent and value,
  and the saved value when there is one. Buttons: "Use this" or "Replace" per
  D-4, and "Use as ARV (as-is value, not after repair)". Unavailable sections show
  the 5a fixed messages and "Unavailable", never 0. Applying saves through the
  existing save path, so revision conflicts behave as today.
- REQ-527 (rent, tax and asset rules): the rulings on single-unit rent, itemized
  tax and asset type mapping are enforced in the UI, and the panel explains why a
  suggestion has no apply button.
- REQ-528 (labels): a live entry shows "RentCast, <date>" beside the field on the
  Property, Income, Expenses and Value-add steps, with the range where present.
  Archived evaluations show labels but cannot look up or apply.
- REQ-529 (non-regression and privacy): the manual workflow is unchanged and works
  with no key or consent; a provider failure never blocks saving or the decision.
  The address and key are never logged. Provider values are estimates for
  decision support, not appraisals or guaranteed figures.

## Constraints

- No migration; Alembic head stays `0001_initial_schema`; no new dependency; no
  calculation change.
- Tests use fixtures only; no live network call.

## Testing and validation

Backend: mapping table, provenance accept, mismatch 422, range validation, future
date, null removal, stale handling (edit and clear), detail and snapshot output,
old snapshot reopens, verdict and completeness unchanged. Vue: each suggestion
state (empty, saved value, default, unavailable), single-unit rent rule, itemized
tax rule, label shown then removed after an edit, archived read-only, and the
action hidden without key or consent.

**Confidence:** High on rules; Medium on how the provider's value compares with a
true after-repair value (owner's judgment).
**Open questions:** none blocking.
