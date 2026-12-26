# Rental Platform — Requirements Package

> **Status: proposed, not yet reconciled.** This package describes a larger platform than the current app. It conflicts in places with AGENTS.md (for example the proposed re-home under packages/rental_platform) and with the local-first scope of docs/specs/product-north-star-spec.md. Do not build a module from it until the conflict audit in docs/plans/2026-12-25-platform-roadmap.md is complete.

A unified platform for **buying, selling, renting (long-term and short-term), managing and evaluating** rental properties. These requirements draw on the reference repos in this folder and on the existing deal-evaluation app at `Personal/rental-application`.

## Documents

| # | Document | Scope |
|---|---|---|
| 1 | [goals-and-build-spec.md](./goals-and-build-spec.md) | Master spec: vision, personas, source feature map, architecture and invariants, modules M01–M29 (high and low level), role matrix, settings registry, state machines, compliance, NFRs, roadmap, LLM prompt template, dependency graph, repository coverage and exclusions |
| 2 | [ux-routes-flows-spec.md](./ux-routes-flows-spec.md) | Web app: benchmark platforms, information architecture, design system, route map with phases, deal-evaluation flows, core flows, "what shows when", accessibility, analytics, UX phases |
| 3 | [mcp-connectors-spec.md](./mcp-connectors-spec.md) | MCP server: auth (OAuth/CIMD), toolsets and schemas, write safety and confirmation, MCP Apps widgets, setup for Claude, ChatGPT, Copilot/VS Code, Cursor and Gemini, local stdio mode, MCP phases |

## Read order

1. goals-and-build-spec §1–§4 for context, invariants and stack.
2. goals-and-build-spec §8 for the roadmap (which phase comes next).
3. For each module: the goals-and-build-spec module section, then the UX routes and flows for it, then the MCP tools for it (if any).
4. Use the prompt template in goals-and-build-spec §9.2 to hand one module at a time to a coding agent.

## Build order (summary)

Three tracks, all starting from P0 Foundation:

- **Platform track:** P1 Marketplace → P2 Short-term stays (with ledger core) → P3 Long-term rentals → P4 Operations → P5 Sales → P6 Ecosystem
- **Deal track (M25):** P-D integrate existing LTR + BRRRR → P-D2 scenarios, sensitivity, multifamily, STR, Flip, manual comps, PDF/share → P-D3 Wholesale + market-data providers
- **MCP track (M26):** P-MCP0 local stdio → P-MCP1 remote read → P-MCP1.5 deal writes and widgets (with P-D2) → P-MCP2 operations (after P4) → P-MCP3 directories (with P6)

goals-and-build-spec §8 has the full table and §9.3 the dependency graph.

## Status

- Requirements: v1.1. Audited against the code of all ten repositories and the deal app; contradictions between the three documents resolved. If two statements still conflict, follow the precedence rule at the top of goals-and-build-spec.md.
- Deal-evaluation app (`Personal/rental-application`): not modified yet. It gets updated to match these specs once the requirements are signed off (re-home under `packages/rental_platform`, cents adapter, then the Table B services).
- MCP client setup snippets: marked "verify before publishing".
