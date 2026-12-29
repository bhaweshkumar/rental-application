import { describe, expect, it } from 'vitest'
import { createMemoryHistory, createRouter, type RouteRecordRaw } from 'vue-router'

import { routes, stepGuard } from '../index'

const Stub = { template: '<i />' }
function make() {
  const stubbed = routes.map((r) => ('component' in r ? { ...r, component: Stub } : r)) as RouteRecordRaw[]
  const router = createRouter({ history: createMemoryHistory(), routes: stubbed })
  router.beforeEach(stepGuard as Parameters<typeof router.beforeEach>[0])
  return router
}

describe('workspace routes (REQ-801)', () => {
  it.each([
    ['/app', 'home'],
    ['/app/deals', 'deals'],
    ['/app/deals/new', 'deal-new'],
    ['/app/deals/compare', 'deals-compare'],
    ['/app/deals/import', 'deals-import'],
    ['/app/deals/settings', 'deal-settings'],
    ['/app/deals/d1/history', 'deal-history'],
    ['/app/deals/d1/history/analysis/r1', 'deal-snapshot'],
    ['/app/deals/d1/activity', 'deal-activity'],
    ['/app/deals/d1/actuals', 'deal-actuals'],
    ['/app/deals/d1/income', 'deal-step'],
    ['/app/settings/integrations', 'settings-integrations'],
    ['/app/portfolio', 'module-portfolio'],
    ['/app/inbox', 'module-inbox'],
    ['/app/reports', 'reports'],
    ['/app/reports/d1', 'report'],
    ['/app/listings', 'module-listings'],
    ['/app/listings/p1', 'property-detail'],
    ['/app/listings/p1/units/u1', 'unit-detail'],
    ['/app/leasing', 'module-leasing'],
    ['/app/stays', 'module-stays'],
    ['/app/rent', 'module-rent-ledger'],
    ['/app/maintenance', 'module-maintenance'],
    ['/app/sales', 'module-sales'],
    ['/app/market', 'module-deals-market'],
    ['/app/unknown', 'not-found'],
    ['/nowhere', 'not-found'],
  ])('%s resolves to %s', async (path, name) => {
    const router = make()
    await router.push(path)
    expect(router.currentRoute.value.name).toBe(name)
  })

  it('Listings is a live section, not the placeholder (Phase 31)', () => {
    const router = make()
    for (const path of ['/app/listings', '/app/listings/p1', '/app/listings/p1/units/u1']) {
      expect(router.resolve(path).meta.section).toBe('listings')
    }
    expect(router.resolve('/app/listings/p1/units/u1').params).toEqual({ propertyId: 'p1', unitId: 'u1' })
  })

  it('rejects an invalid step on the new path', async () => {
    const router = make()
    await router.push('/app/deals/d1/bogus')
    expect(router.currentRoute.value.fullPath).toBe('/app/deals/d1/property')
  })
})

describe('legacy redirects (REQ-802)', () => {
  it.each([
    ['/', '/app'],
    ['/evaluate/new', '/app/deals/new'],
    ['/properties', '/app/deals'],
    ['/compare?ids=a&ids=b&metric=cash_on_cash', '/app/deals/compare?ids=a&ids=b&metric=cash_on_cash'],
    ['/evaluations/e1/history', '/app/deals/e1/history'],
    ['/evaluations/e1/history/decision/r9', '/app/deals/e1/history/decision/r9'],
    ['/evaluations/e1/activity', '/app/deals/e1/activity'],
    ['/evaluations/e1/income?x=1#top', '/app/deals/e1/income?x=1#top'],
    ['/settings', '/app/settings/integrations'],
    ['/app/settings', '/app/settings/integrations'],
  ])('%s -> %s', async (from, to) => {
    const router = make()
    await router.push(from)
    expect(router.currentRoute.value.fullPath).toBe(to)
  })
})

describe('redirect history (REQ-802)', () => {
  it('an initial-navigation redirect replaces the old path, so Back does not return to it', async () => {
    const router = make()
    await router.push('/evaluate/new')
    expect(router.currentRoute.value.fullPath).toBe('/app/deals/new')
    router.back()
    await new Promise((r) => setTimeout(r, 20))
    expect(router.currentRoute.value.fullPath).toBe('/app/deals/new')
  })
})
