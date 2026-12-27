// REQ-803: one registry for the workspace navigation. It is a plain list of statuses, not a
// permission system (organizations and roles are roadmap C14).
export type NavStatus = 'live' | 'planned' | 'hidden'
export type NavSection = 'home' | 'deals' | 'settings'

export interface NavEntry {
  id: string
  label: string
  path: string
  status: NavStatus
  /** Matches route.meta.section for top-level entries. */
  section?: NavSection
  /** Route names this entry is the current page for. */
  routes?: readonly string[]
  children?: readonly NavEntry[]
}

const DEAL_ROUTES = ['deals', 'deal-step', 'deal-history', 'deal-snapshot', 'deal-activity'] as const

export const NAV: readonly NavEntry[] = [
  { id: 'home', label: 'Home', path: '/app', status: 'live', section: 'home', routes: ['home'] },
  {
    id: 'deals',
    label: 'Deals',
    path: '/app/deals',
    status: 'live',
    section: 'deals',
    children: [
      { id: 'deals-pipeline', label: 'Pipeline', path: '/app/deals', status: 'live', routes: DEAL_ROUTES },
      { id: 'deals-new', label: 'New analysis', path: '/app/deals/new', status: 'live', routes: ['deal-new'] },
      { id: 'deals-compare', label: 'Compare', path: '/app/deals/compare', status: 'live', routes: ['deals-compare'] },
      { id: 'deals-import', label: 'Import', path: '/app/deals/import', status: 'live', routes: ['deals-import'] },
      { id: 'deals-market', label: 'Market', path: '/app/market', status: 'planned', routes: ['module-deals-market'] },
    ],
  },
  { id: 'portfolio', label: 'Portfolio', path: '/app/portfolio', status: 'planned', routes: ['module-portfolio'] },
  { id: 'inbox', label: 'Inbox', path: '/app/inbox', status: 'planned', routes: ['module-inbox'] },
  { id: 'reports', label: 'Reports', path: '/app/reports', status: 'planned', routes: ['module-reports'] },
  { id: 'listings', label: 'Listings', path: '/app/listings', status: 'planned', routes: ['module-listings'] },
  { id: 'leasing', label: 'Leasing', path: '/app/leasing', status: 'planned', routes: ['module-leasing'] },
  { id: 'stays', label: 'Stays', path: '/app/stays', status: 'planned', routes: ['module-stays'] },
  { id: 'rent-ledger', label: 'Rent & Ledger', path: '/app/rent', status: 'planned', routes: ['module-rent-ledger'] },
  { id: 'maintenance', label: 'Maintenance', path: '/app/maintenance', status: 'planned', routes: ['module-maintenance'] },
  { id: 'sales', label: 'Sales', path: '/app/sales', status: 'planned', routes: ['module-sales'] },
  { id: 'settings', label: 'Settings', path: '/app/settings/integrations', status: 'live', section: 'settings', routes: ['settings-integrations'] },
]

// Later modules add entries here instead of editing the top bar.
export const NEW_MENU: readonly { id: string; label: string; path: string }[] = [
  { id: 'deal-analysis', label: 'Deal analysis', path: '/app/deals/new' },
]

export const LEADS_PATH = { path: '/app/deals', query: { leads: 'new' } } as const

/** REQ-809: every planned entry (children included) gets a placeholder route. */
export const PLANNED_ENTRIES: readonly NavEntry[] = NAV.flatMap((e) => [e, ...(e.children ?? [])]).filter((e) => e.status === 'planned')
