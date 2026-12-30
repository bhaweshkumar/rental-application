import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

import { isStep } from '@/steps'
import { PLANNED_ENTRIES } from '@/workspaceNav'
import { legacyRedirectRoutes } from './legacyRedirects'

declare module 'vue-router' {
  interface RouteMeta {
    section?: 'home' | 'deals' | 'reports' | 'listings' | 'leasing' | 'settings'
    title?: string
  }
}

// REQ-801: every screen lives under /app. Route names are stable identifiers for later specs.
export const routes: RouteRecordRaw[] = [
  { path: '/app', name: 'home', component: () => import('@/views/HomeView.vue'), meta: { section: 'home', title: 'Home' } },
  { path: '/app/deals', name: 'deals', component: () => import('@/views/DealsView.vue'), meta: { section: 'deals', title: 'Deals' } },
  { path: '/app/deals/new', name: 'deal-new', component: () => import('@/views/EvaluateNewView.vue'), meta: { section: 'deals', title: 'New analysis' } },
  { path: '/app/deals/quick', name: 'deal-quick', component: () => import('@/views/QuickView.vue'), meta: { section: 'deals', title: 'Quick verdict' } },
  { path: '/app/deals/compare', name: 'deals-compare', component: () => import('@/views/CompareView.vue'), meta: { section: 'deals', title: 'Compare' } },
  { path: '/app/deals/import', name: 'deals-import', component: () => import('@/views/ImportView.vue'), meta: { section: 'deals', title: 'Import' } },
  { path: '/app/deals/settings', name: 'deal-settings', component: () => import('@/views/DealSettingsView.vue'), meta: { section: 'deals', title: 'Deal settings' } }, // before /app/deals/:id/... (D9)
  { path: '/app/deals/:id/history', name: 'deal-history', component: () => import('@/views/HistoryView.vue'), meta: { section: 'deals', title: 'History' } },
  {
    path: '/app/deals/:id/history/:kind/:recordId',
    name: 'deal-snapshot',
    component: () => import('@/views/SnapshotView.vue'),
    meta: { section: 'deals', title: 'Saved record' },
  },
  { path: '/app/deals/:id/actuals', name: 'deal-actuals', component: () => import('@/views/ActualsView.vue'), meta: { section: 'deals', title: 'Actuals' } },
  { path: '/app/deals/:id/activity', name: 'deal-activity', component: () => import('@/views/ActivityView.vue'), meta: { section: 'deals', title: 'Activity' } },
  { path: '/app/deals/:id/comps', name: 'deal-comps', component: () => import('@/views/CompsView.vue'), meta: { section: 'deals', title: 'Comps and ARV' } }, // before the step catch-all (D13)
  { path: '/app/deals/:id/sensitivity', name: 'deal-sensitivity', component: () => import('@/views/SensitivityView.vue'), meta: { section: 'deals', title: 'Sensitivity' } },
  { path: '/app/deals/:id/attachments', name: 'deal-attachments', component: () => import('@/views/AttachmentsView.vue'), meta: { section: 'deals', title: 'Attachments' } },
  { path: '/app/deals/:id/inspection', name: 'deal-inspection', component: () => import('@/views/InspectionView.vue'), meta: { section: 'deals', title: 'Inspection' } },
  { path: '/app/deals/:id/scenarios', name: 'deal-scenarios', component: () => import('@/views/ScenariosView.vue'), meta: { section: 'deals', title: 'Scenarios' } },
  { path: '/app/deals/:id/:step', name: 'deal-step', component: () => import('@/views/EvaluationStepView.vue'), meta: { section: 'deals', title: 'Evaluation' } },
  {
    path: '/app/settings/integrations',
    name: 'settings-integrations',
    component: () => import('@/views/SettingsView.vue'),
    meta: { section: 'settings', title: 'Settings' },
  },
  // Phase 14 (REQ-1501): Reports is live; the picker and the per-deal report.
  { path: '/app/reports', name: 'reports', component: () => import('@/views/ReportsView.vue'), meta: { section: 'reports', title: 'Reports' } },
  { path: '/app/reports/:dealId', name: 'report', component: () => import('@/views/ReportView.vue'), meta: { section: 'reports', title: 'Report' } },
  // Phase 26: the Inbox is live; route name kept (D12).
  { path: '/app/inbox', name: 'module-inbox', component: () => import('@/views/InboxView.vue'), meta: { title: 'Inbox' } },
  // Phase 27 (REQ-2806): Market is live; the route name stays module-deals-market.
  { path: '/app/market', name: 'module-deals-market', component: () => import('@/views/MarketView.vue'), meta: { section: 'deals', title: 'Market' } },
  // Phase 31: Listings is live. module-listings keeps its route name (D12 pattern, as Inbox and Market).
  { path: '/app/listings', name: 'module-listings', component: () => import('@/views/PropertiesView.vue'), meta: { section: 'listings', title: 'Listings' } },
  { path: '/app/listings/:propertyId', name: 'property-detail', component: () => import('@/views/PropertyDetailView.vue'), meta: { section: 'listings', title: 'Property' } },
  { path: '/app/listings/:propertyId/units/:unitId', name: 'unit-detail', component: () => import('@/views/UnitDetailView.vue'), meta: { section: 'listings', title: 'Unit' } },
  // Phase 35: Leasing is live; module-leasing keeps its route name.
  { path: '/app/leasing', name: 'module-leasing', component: () => import('@/views/LeasingView.vue'), meta: { section: 'leasing', title: 'Leasing' } },
  // REQ-809: planned modules open one shared placeholder until their own spec ships.
  ...PLANNED_ENTRIES.map((e) => ({
    path: e.path,
    name: `module-${e.id}`,
    component: () => import('@/views/ModulePlaceholderView.vue'),
    meta: { title: e.label },
  })),
  ...legacyRedirectRoutes,
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { title: 'Not found' } },
]

export const stepGuard = (to: { name?: unknown; params: Record<string, unknown> }) =>
  to.name === 'deal-step' && !isStep(to.params.step)
    ? { name: 'deal-step', params: { id: to.params.id as string, step: 'property' }, replace: true }
    : true

const router = createRouter({ history: createWebHistory(import.meta.env.BASE_URL), routes })

// A global guard (not beforeEnter) so param-only changes between steps are validated too.
router.beforeEach(stepGuard as Parameters<typeof router.beforeEach>[0])

export default router
