# Phase 34: Collapsible Navigation and UI Polish Specification

## Status

Approved

## Problem and Goals

The sidebar (`frontend/src/components/AppShell.vue`) opens a section's sub-menu only when the current route is inside that section. Users cannot open or close a sub-menu by hand, sub-entries have no icons, and the sidebar cannot be shrunk to give content more room. Goal: manual expand/collapse at both levels, icons on every entry, and a small set of consistency polish items, without changing routes, permissions, or the nav registry's statuses (REQ-803).

## Scope

### In scope

- Sidebar collapse to an icon rail and expand back (desktop).
- Per-parent expand/collapse toggle for sub-menus.
- Icon on every sub-entry.
- Nav polish, keyboard and accessibility, and content polish listed below.

### Out of scope

- New routes, roles, or nav entries; backend changes.
- Mobile drawer redesign (it keeps the current open/close behavior and always shows the expanded layout).
- Redesign of page content beyond the listed spacing and hover consistency.

## Users and Scenarios

- A user on a small laptop collapses the sidebar to read wide tables, then expands it again after reload with the same state.
- A user inside Deals collapses the Deals sub-menu to see the rest of the list, and reopens it later.
- A keyboard user toggles the sidebar and moves through nav links without the mouse.

## Assumptions and Decisions

- Decision: sidebar state is stored under localStorage key `rental.nav` as JSON `{ collapsed: boolean, closed: string[] }`. If storage throws, state is session-only (same pattern as `rental.shortcuts`).
- Decision: a parent's sub-menu is open unless the user closed it. Arriving at a route inside a closed section from another section opens it. A user closing it while inside the section is honored until they navigate into that section from elsewhere.
- Decision: collapsed rail width is `--sidebar-rail-width: 4rem` (new token in `tokens.css`).
- Decision: icons are added to `NavIcon.vue` (same 24x24 stroke style). No icon dependency is added.
- Assumption: only Deals has children today; the behavior is generic over `NavEntry.children`.

## Functional Requirements

### REQ-1101: Sidebar collapse and expand

- Behavior: a toggle button at the top of the nav collapses the sidebar to an icon-only rail and expands it back. Collapsed state persists across reloads. On viewports at or below 768px the toggle is hidden and the existing drawer applies, always expanded.
- Acceptance criteria:
  - Clicking the toggle switches between `--sidebar-width` and `--sidebar-rail-width`; the content column resizes to match.
  - The toggle has an accessible name ("Collapse sidebar" / "Expand sidebar") and `aria-expanded`.
  - After a reload the previous state is restored; with storage unavailable the toggle still works for the session.
  - At 320px width there is no horizontal scroll and the drawer is unaffected.

### REQ-1102: Collapsed rail behavior

- Behavior: in the rail only icons show. Every rail link keeps its accessible name (label hidden visually, not removed from the accessibility tree) and shows a tooltip with its label on hover and keyboard focus. Sub-menus are not shown in the rail; the parent link goes to its path. The unread-lead badge becomes a dot on the Deals icon and the accessible name still reads "Deals, N new leads". "Coming soon" text is hidden visually but stays in the accessible name.
- Acceptance criteria:
  - In the rail, each entry is still found by `getByRole('link', { name })`.
  - Tooltip appears on focus and hover and is dismissed with Escape or blur.
  - With unread leads, the dot is shown and the lead-badge test id and announcement region keep working.

### REQ-1103: Sub-menu expand and collapse

- Behavior: each parent with children has a toggle button (chevron) next to its link. The toggle opens or closes the sub-menu without navigating. A closed parent inside the current section still marks the section link as the current page.
- Acceptance criteria:
  - The toggle has `aria-expanded`, `aria-controls` pointing at the sub-list, and a name such as "Deals pages".
  - Open and closed state survives reload (`closed` list in `rental.nav`).
  - Navigating into a closed section from outside opens it.
  - Following the parent link itself still navigates.

### REQ-1104: Sub-entry icons

- Behavior: every sub-entry shows an icon: Pipeline, New analysis, Compare, Import, Market. New icon names extend `NavIconName`; the `NavEntry.icon` doc comment is updated so sub-entries may carry icons.
- Acceptance criteria:
  - Each child of Deals renders an icon; icons are decorative (`aria-hidden`).
  - Type-check passes with the extended union; a unit test asserts every `NAV` child has an `icon`.

### REQ-1105: Nav polish

- Behavior: the active item shows a left accent bar; width and chevron changes animate only when `prefers-reduced-motion: no-preference`; top-level entries are grouped under small labels "Workspace" (Home, Deals, Portfolio, Inbox, Reports, Listings), "Modules" (Leasing, Stays, Rent & Ledger, Maintenance, Sales) and "Account" (Settings). Group labels are hidden in the rail.
- Acceptance criteria:
  - Group labels are not links and do not affect `aria-current`.
  - No layout shift of content at or below 768px.
  - Axe has no violations in the shell chrome (top bar and sidebar) at 320px and 1280px on `/app` and `/app/deals`, expanded and collapsed. Page content is covered by the existing route sweeps.

### REQ-1106: Keyboard and accessibility

- Behavior: `Cmd+B` / `Ctrl+B` toggles the sidebar (modifier chord, works when single-key shortcuts are off, ignored while typing in a field or when a dialog is open). `ShortcutHelp` lists it. Up and Down arrow keys move focus between visible nav links when focus is inside the nav; Home and End go to first and last.
- Acceptance criteria:
  - The chord toggles state and persists it; it does nothing in an input or textarea.
  - ShortcutHelp shows `Cmd+B` or `Ctrl+B`.
  - Arrow keys skip links inside a closed sub-menu and do not scroll the page.

### REQ-1107: Content polish

- Behavior: breadcrumb separators render as chevron icons instead of "/"; page-header spacing and card hover/elevation use the same tokens across Deals pages.
- Acceptance criteria:
  - Breadcrumb separators are decorative (not read by screen readers); existing breadcrumb tests still pass.
  - Card hover and elevation values come from tokens (no new hard-coded values) in the files touched.

## Non-Functional Requirements

### NFR-1101: No regressions

- Behavior: existing routes, `aria-current` semantics (the section link is the single "page" marker), and nav registry statuses are unchanged.
- Acceptance criteria: existing AppShell, workspaceNav, and e2e specs pass; the frontend gate (type-check, lint, unit, build, e2e) is green.

## Errors, Data, and State

- Corrupt or unexpected `rental.nav` JSON falls back to defaults (expanded, nothing closed).
- Stored ids that no longer exist in the registry are ignored.

## Financial Constraints

- Formulas: none.
- Units and periods: none.
- Defaults and benchmarks: none.
- Estimate and disclaimer requirements: none.
