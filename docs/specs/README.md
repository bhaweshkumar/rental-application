# Specifications

## Product direction

- [Platform package](platform/README.md): proposed, not yet reconciled with the
  current app; see the [platform roadmap](../plans/2026-12-25-platform-roadmap.md).

- [Vue redesign slice 1](2026-12-21-vue-redesign-slice-1-spec.md): approved
  specification; removes Streamlit; Vue shell, guided home, and persistent
  property evaluation through Financial Analysis.
- [Vue redesign slice 2](2026-12-22-vue-redesign-slice-2-spec.md): approved
  by owner 2026-12-22; decision loop (Save analysis, Investment Decision,
  History, Activity) and one verdict engine.
- [UI/UX redesign](2026-12-20-ui-ux-redesign-spec.md): superseded by the Vue
  redesign slice 1 specification for UI scope.
- [Rental investment decisions](product-north-star-spec.md): approved by the
  owner 2026-12-24; Phase 1 implemented, acceptance e2e run pending; Phases 2-5
  detailed criteria still need review.
- [Phase 5 Provider settings and lookup preview](phase-5-provider-settings-spec.md): approved
  2026-12-24 (subproject 5a, REQ-511 to REQ-520); implemented, pending acceptance.
- [Phase 5 Enrichment and external ARV](phase-5-enrichment-arv-spec.md): approved
  2026-12-24 (subproject 5b, REQ-521 to REQ-529); implemented, pending acceptance.
- [Phase 5 Property CSV import](phase-5-property-csv-import-spec.md): approved
  2026-12-24 (subproject 5c, REQ-501 to REQ-507); implemented, pending acceptance.
- [Phase 6 UX foundations](phase-6-ux-foundations-spec.md): approved 2026-12-26
  (REQ-601 to REQ-609); implemented and merged 2026-12-26, pending acceptance (Phase 6 e2e specs not yet run).
- [Phase 6 Strategy foundation](phase-6-strategy-foundation-spec.md): approved
  2026-12-26 (REQ-701 to REQ-707); spec 1 of 4 for Flip, Wholesale and STR; implemented, pending acceptance.
- [Phase 7 Workspace shell and route re-home](phase-7-workspace-shell-spec.md): approved
  2026-12-27 (REQ-801 to REQ-808); moves all screens under `/app/*` with redirects and builds the UX spec section 3.2 shell; must merge before the Flip spec; implemented, pending acceptance (e2e not run).
- [Phase 10 UI polish](phase-10-ui-polish-spec.md): implemented, pending acceptance (e2e and visual review not done); approved 2026-12-27
  (REQ-1101 to REQ-1109); design tokens, layout grids and density, presentation only;
  not yet implemented.
- [Phase 9 Wholesale strategy](phase-9-wholesale-strategy-spec.md): implemented, pending acceptance (e2e not run); approved 2026-12-27
- [Phase 11 Short-term rental strategy](phase-11-str-strategy-spec.md): implemented, pending acceptance (e2e not run); approved 2026-12-27
  (REQ-1201 to REQ-1211); spec 4 of 4 for Flip, Wholesale and STR.
- [Phase 12 PrimeVue tables](phase-12-primevue-tables-spec.md): implemented, pending acceptance (e2e not run)
- [Phase 13 Narrow-screen and target-size fixes](phase-13-narrow-screen-target-size-spec.md): approved 2026-12-27, implemented, pending acceptance (e2e partly run) (REQ-1401 to REQ-1405)
- [Phase 19 Snapshot schema fix](phase-19-snapshot-schema-fix-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 21 CSV import dry-run](phase-21-csv-import-dry-run-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 20 Saved views on Deals](phase-20-saved-views-deals-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 15 Quick mode verdict](phase-15-quick-mode-verdict-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 18 Multifamily unit mix](phase-18-multifamily-unit-mix-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 17 Manual comps and ARV range](phase-17-manual-comps-arv-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 16 Sensitivity grid](phase-16-sensitivity-grid-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 14 Print report view](phase-14-print-report-view-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 22 UI polish](phase-22-ui-polish-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 25 Deals settings defaults](phase-25-deals-settings-defaults-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 23 Local MCP server](phase-23-local-mcp-server-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 24 Estimated vs actual](phase-24-estimated-vs-actual-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 26 Tasks and inbox](phase-26-tasks-and-inbox-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 27 Market data adapters](phase-27-market-data-adapters-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 28 Scenarios and financing extras](phase-28-scenarios-and-financing-extras-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 29 Attachments and inspection](phase-29-attachments-and-inspection-spec.md): implemented, pending acceptance (e2e partly run)
- [Phase 30 Design system and screen restyle](phase-30-design-system-spec.md): approved 2026-12-28; slices 30a to 30d built and merged
- [Phase 31 Listings module](phase-31-listings-module-spec.md): approved 2026-12-28; built on branch agents/p31-listings (Tasks 1 to 9). Property, Unit and Listing records, record only, no public surface
- [Phase 32 Leasing module](phase-32-leasing-module-spec.md): approved 2026-12-28; built on branch aidlc/L5 (units L1 to L5, AI-DLC). Lease record on a unit with rent history, record only, not a legal lease
- [Phase 8 Flip strategy](phase-8-flip-strategy-spec.md): implemented, pending acceptance (e2e not run); approved 2026-12-27
  (REQ-901 to REQ-912); spec 2 of 4 for Flip, Wholesale and STR; built on the Phase 6
  foundation and the Phase 7 `/app` route tree; not yet implemented.
- [Phase 5 Lead notifications](phase-5-lead-notifications-spec.md): proposed
  2026-12-25 (subproject 5e, REQ-541 to REQ-548); implemented, pending acceptance.
- [Phase 5 Webhook lead intake](phase-5-webhook-lead-intake-spec.md): proposed
  2026-12-24 (subproject 5d, REQ-531 to REQ-539); implemented, pending acceptance.
- [Phase 4 Portfolio and lead management](2026-12-20-phase-4-portfolio-lead-management-spec.md):
  Amendment A1 (2026-12-24, Vue and API delivery of the pipeline, REQ-404 to REQ-410) is
  approved; its implementation plan is implemented, pending acceptance.
- [Phase 3 Proforma and DCF](phase-3-proforma-dcf-spec.md): approved first
  Phase 3 subproject specification; Amendment A1 (2026-12-24, Vue and API
  delivery) is approved; its implementation plan is implemented, pending
  acceptance.
- [Phase 3 Refinance and Tax](phase-3-refinance-tax-spec.md): approved second
  Phase 3 subproject specification; Amendment A1 (Vue and API delivery) is
  approved; its implementation plan is implemented, pending acceptance.
- [Phase 3 Profit First](phase-3-profit-first-spec.md): approved final
  Phase 3 subproject specification; Amendment A1 (Vue and API delivery) is
  approved; its implementation plan is implemented, pending acceptance.
- [Phase 2 market, rehab, and comparison](phase-2-market-rehab-comparison-spec.md):
  approved Phase 2 specification; Amendment A1 (2026-12-24, Vue and API
  delivery) is approved; its implementation plan is implemented, pending
  acceptance.

## Earlier specifications

- [Application specification](application-spec.md)
- [Comprehensive feature specification](comprehensive-feature-spec.md)
- [Market and regulatory intake](feature-1-macro-filter.md)
- [Acquisition and rehab modeler](feature-2-acquisition-rehab-modeler.md)
- [Capital markets simulator](feature-3-capital-markets-simulator.md)
- [Underwriting engine](feature-4-underwriting-engine.md)
- [Proforma and DCF generator](feature-5-proforma-dcf-generator.md)
- [BRRRR refinance and tax modeler](feature-6-brrrr-refinance-modeler.md)
- [Profit First allocation](feature-7-profit-first-blueprint.md)
- [Automated lead funnel](feature-8-automated-lead-funnel.md)
- [Data integration strategy](feature-9-data-integration-strategy.md)

## Process designs and template

- [SDD setup design](2026-12-19-spec-driven-development-design.md): historical
  process design.
- [SDD document reorganization](2026-12-20-sdd-document-reorganization-design.md):
  approved reorganization.
- [Specification template](templates/spec-template.md)
