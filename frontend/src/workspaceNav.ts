// REQ-803: one registry for the workspace navigation. It is a plain list of statuses, not a
// permission system (organizations and roles are roadmap C14).
export type NavStatus = 'live' | 'planned' | 'hidden'
export type NavIconName = 'home' | 'deals' | 'portfolio' | 'inbox' | 'reports' | 'listings' | 'leasing' | 'stays' | 'rent' | 'maintenance' | 'sales' | 'settings' | 'pipeline' | 'plus' | 'compare' | 'import' | 'market' | 'panel'
export type NavGroup = 'workspace' | 'modules' | 'account'
export type NavSection = 'home' | 'deals' | 'reports' | 'listings' | 'leasing' | 'settings'

export interface NavEntry {
  id: string
  label: string
  path: string
  status: NavStatus
  /** Decorative icon shown beside the label (top-level and sub-entries). */
  icon?: NavIconName
  /** Sidebar group heading for top-level entries (REQ-1105). */
  group?: NavGroup
  /** Matches route.meta.section for top-level entries. */
  section?: NavSection
  /** Route names this entry is the current page for. */
  routes?: readonly string[]
  children?: readonly NavEntry[]
}

const DEAL_ROUTES = [
  'deals', 'deal-step', 'deal-history', 'deal-snapshot', 'deal-activity', 'deal-comps', 'deal-sensitivity',
  'deal-attachments', 'deal-inspection', 'deal-scenarios', 'deal-actuals', 'deal-quick', 'deal-settings',
] as const

export const NAV: readonly NavEntry[] = [
  { id: 'home', group: 'workspace', label: 'Home', path: '/app', status: 'live', icon: 'home', section: 'home', routes: ['home'] },
  {
    id: 'deals', group: 'workspace',
    icon: 'deals',
    label: 'Deals',
    path: '/app/deals',
    status: 'live',
    section: 'deals',
    children: [
      { id: 'deals-pipeline', icon: 'pipeline', label: 'Pipeline', path: '/app/deals', status: 'live', routes: DEAL_ROUTES },
      { id: 'deals-new', icon: 'plus', label: 'New analysis', path: '/app/deals/new', status: 'live', routes: ['deal-new'] },
      { id: 'deals-compare', icon: 'compare', label: 'Compare', path: '/app/deals/compare', status: 'live', routes: ['deals-compare'] },
      { id: 'deals-import', icon: 'import', label: 'Import', path: '/app/deals/import', status: 'live', routes: ['deals-import'] },
      { id: 'deals-market', icon: 'market', label: 'Market', path: '/app/market', status: 'live', routes: ['module-deals-market'] },
    ],
  },
  { id: 'portfolio', group: 'workspace', label: 'Portfolio', path: '/app/portfolio', status: 'planned', icon: 'portfolio', routes: ['module-portfolio'] },
  { id: 'inbox', group: 'workspace', label: 'Inbox', path: '/app/inbox', status: 'live', icon: 'inbox', routes: ['module-inbox'] },
  { id: 'reports', group: 'workspace', label: 'Reports', path: '/app/reports', status: 'live', icon: 'reports', section: 'reports', routes: ['reports', 'report'] },
  { id: 'listings', group: 'workspace', label: 'Listings', path: '/app/listings', status: 'live', icon: 'listings', section: 'listings', routes: ['module-listings', 'property-detail', 'unit-detail'] },
  { id: 'leasing', group: 'modules', label: 'Leasing', path: '/app/leasing', status: 'live', icon: 'leasing', section: 'leasing', routes: ['module-leasing'] },
  { id: 'stays', group: 'modules', label: 'Stays', path: '/app/stays', status: 'planned', icon: 'stays', routes: ['module-stays'] },
  { id: 'rent-ledger', group: 'modules', label: 'Rent & Ledger', path: '/app/rent', status: 'planned', icon: 'rent', routes: ['module-rent-ledger'] },
  { id: 'maintenance', group: 'modules', label: 'Maintenance', path: '/app/maintenance', status: 'planned', icon: 'maintenance', routes: ['module-maintenance'] },
  { id: 'sales', group: 'modules', label: 'Sales', path: '/app/sales', status: 'planned', icon: 'sales', routes: ['module-sales'] },
  { id: 'settings', group: 'account', label: 'Settings', path: '/app/settings/integrations', status: 'live', icon: 'settings', section: 'settings', routes: ['settings-integrations'] },
]

// Later modules add entries here instead of editing the top bar.
export const NEW_MENU: readonly { id: string; label: string; path: string }[] = [
  { id: 'deal-analysis', label: 'Deal analysis', path: '/app/deals/new' },
]

export const LEADS_PATH = { path: '/app/deals', query: { leads: 'new' } } as const

/** REQ-809: every planned entry (children included) gets a placeholder route. */
export const PLANNED_ENTRIES: readonly NavEntry[] = NAV.flatMap((e) => [e, ...(e.children ?? [])]).filter((e) => e.status === 'planned')
