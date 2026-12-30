import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter, type RouteRecordRaw } from 'vue-router'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getLeadNotifications: vi.fn<typeof import('@/api/client').getLeadNotifications>(),
}))
import { getLeadNotifications } from '@/api/client'
import { routes } from '@/router'
import { loadNavState } from '@/composables/useNavState'
import { useEvaluationStore } from '@/stores/evaluation'
import AppShell from '../AppShell.vue'

const Stub = { template: '<p>view</p>' }

async function shell(path: string, slots = {}, unread = 0, deal?: { id: string; name: string }) {
  localStorage.clear()
  loadNavState()
  vi.mocked(getLeadNotifications).mockResolvedValue({ unread })
  const router = createRouter({ history: createMemoryHistory(), routes: routes.map((r) => ('component' in r ? { ...r, component: Stub } : r)) as RouteRecordRaw[] })
  await router.push(path)
  await router.isReady()
  const pinia = createPinia()
  setActivePinia(pinia)
  if (deal) Object.assign(useEvaluationStore(), deal)
  const w = mount(AppShell, { global: { plugins: [router, pinia, PrimeVue] }, slots })
  await flushPromises()
  return w
}
const primary = (w: Awaited<ReturnType<typeof shell>>) => w.find('nav[aria-label="Primary"]')
const crumbText = (w: Awaited<ReturnType<typeof shell>>) => w.findAll('nav[aria-label="Breadcrumb"] li').map((li) => li.text())

describe('AppShell navigation (REQ-803)', () => {
  it('renders every module as a link; planned ones say "Coming soon"', async () => {
    const w = await shell('/app')
    expect(primary(w).findAll('.nav-row > a').map((a) => a.text().replace(' Coming soon', ''))).toEqual([
      'Home', 'Deals', 'Portfolio', 'Inbox', 'Reports', 'Listings', 'Leasing', 'Stays', 'Rent & Ledger', 'Maintenance', 'Sales', 'Settings',
    ])
    expect(primary(w).findAll('.soon')).toHaveLength(5)
    expect(primary(w).find('a[href="/app/rent"]').exists()).toBe(true)
    expect(w.findAll('[aria-disabled="true"]')).toHaveLength(0)
  })

  it('Listings is live: no "Coming soon" and current on its detail routes (Phase 31)', async () => {
    const w = await shell('/app/listings/p1/units/u1')
    const link = primary(w).find('a[href="/app/listings"]')
    expect(link.text()).toBe('Listings')
    expect(link.attributes('aria-current')).toBe('page')
  })

  it('Leasing is live: no "Coming soon" and current (Phase 35)', async () => {
    const w = await shell('/app/leasing')
    const link = primary(w).find('a[href="/app/leasing"]')
    expect(link.text()).toBe('Leasing')
    expect(link.attributes('aria-current')).toBe('page')
  })

  it('marks the open planned module as the current page', async () => {
    const w = await shell('/app/stays')
    expect(primary(w).findAll('[aria-current="page"]').map((el) => el.text())).toEqual(['Stays Coming soon'])
    expect(crumbText(w)).toEqual(['Home', 'Stays'])
  })

  it('shows the Deals sub-entries by default on any route (Phase 34 REQ-1103)', async () => {
    expect(primary(await shell('/app')).text()).toContain('Pipeline')
    const w = await shell('/app/deals/compare')
    const sub = w.get('ul.sub')
    expect(sub.findAll('a').map((a) => a.text())).toEqual(['Pipeline', 'New analysis', 'Compare', 'Import', 'Market'])
    expect(sub.findAll('[aria-current]').map((el) => el.text())).toEqual(['Compare'])
  })

  it.each([
    ['comps', '/app/deals/abc/comps'], ['sensitivity', '/app/deals/abc/sensitivity'], ['attachments', '/app/deals/abc/attachments'],
    ['inspection', '/app/deals/abc/inspection'], ['scenarios', '/app/deals/abc/scenarios'], ['actuals', '/app/deals/abc/actuals'],
    ['quick', '/app/deals/quick'], ['settings', '/app/deals/settings'],
  ])('marks Pipeline current in the Deals sub-menu on deal-%s', async (_n, path) => {
    const w = await shell(path)
    expect(w.get('ul.sub').findAll('[aria-current]').map((el) => el.text())).toEqual(['Pipeline'])
  })

  it('marks only the active section link with aria-current="page"', async () => {
    const w = await shell('/app/deals/new')
    expect(primary(w).findAll('[aria-current="page"]').map((el) => el.text())).toEqual(['Deals'])
    expect(primary(await shell('/app/settings/integrations')).findAll('[aria-current="page"]').map((el) => el.text())).toEqual(['Settings'])
  })

  it('keeps Deals active on a deal route', async () => {
    const w = await shell('/app/deals/abc/income')
    expect(primary(w).find('[aria-current="page"]').text()).toBe('Deals')
  })

  it('has landmarks, skip link and a menu toggle', async () => {
    const w = await shell('/app')
    expect(w.find('header').exists()).toBe(true)
    expect(w.find('main#main').exists()).toBe(true)
    expect(w.find('a.skip-link').attributes('href')).toBe('#main')
    const button = w.find('button.menu-button')
    expect(button.attributes('aria-expanded')).toBe('false')
    await button.trigger('click')
    expect(button.attributes('aria-expanded')).toBe('true')
    expect(w.get('#primary-nav').classes()).toContain('open')
  })

  it('shows the page-header slot only when provided', async () => {
    expect((await shell('/app')).find('.page-header-slot').exists()).toBe(false)
    const w = await shell('/app/deals/abc/income', { 'page-header': 'Maple St duplex' })
    expect(w.find('.page-header-slot').text()).toBe('Maple St duplex')
  })
})

describe('AppShell breadcrumbs (REQ-805)', () => {
  it.each([
    ['/app', ['Home']],
    ['/app/deals', ['Home', 'Deals']],
    ['/app/deals/compare', ['Home', 'Deals', 'Compare']],
    ['/app/deals/new', ['Home', 'Deals', 'New analysis']],
    ['/app/deals/import', ['Home', 'Deals', 'Import']],
    ['/app/settings/integrations', ['Home', 'Settings']],
    ['/app/deals/quick', ['Home', 'Deals', 'Quick verdict']],
  ])('%s', async (path, expected) => {
    expect(crumbText(await shell(path))).toEqual(expected)
  })

  it.each([
    ['/app/deals/e1/income', 'Income'],
    ['/app/deals/e1/history', 'History'],
    ['/app/deals/e1/history/analysis/r1', 'Saved record'],
    ['/app/deals/e1/activity', 'Activity'],
    ['/app/deals/e1/sensitivity', 'Sensitivity'],
    ['/app/deals/e1/comps', 'Comps and ARV'],
  ])('deal route %s ends with %s and names the deal', async (path, last) => {
    const w = await shell(path, {}, 0, { id: 'e1', name: 'Maple St duplex' })
    expect(crumbText(w)).toEqual(['Home', 'Deals', 'Maple St duplex', last])
    expect(w.findAll('nav[aria-label="Breadcrumb"] a')[2]!.attributes('href')).toBe('/app/deals/e1/property')
  })

  it('Deal settings has no deal crumb and no link to a missing deal id', async () => {
    const w = await shell('/app/deals/settings')
    expect(crumbText(w)).toEqual(['Home', 'Deals', 'Deal settings'])
    expect(w.findAll('nav[aria-label="Breadcrumb"] a').every((a) => !a.attributes('href')!.includes('undefined'))).toBe(true)
  })

  it('shows "Deal" while the name has not loaded, never an id', async () => {
    expect(crumbText(await shell('/app/deals/e1/income'))[2]).toBe('Deal')
    expect(crumbText(await shell('/app/deals/e1/income', {}, 0, { id: 'other', name: 'Other' }))[2]).toBe('Deal')
  })
})

describe('AppShell lead badge', () => {
  it('hides the badge at 0 and keeps the plain link name', async () => {
    const w = await shell('/app', {}, 0)
    expect(w.find('[data-testid="lead-badge"]').exists()).toBe(false)
    const link = primary(w).findAll('a').find((a) => a.text() === 'Deals')!
    expect(link.attributes('aria-label')).toBeUndefined()
  })

  it('shows the count and includes it in the accessible name', async () => {
    const w = await shell('/app', {}, 3)
    expect(w.get('[data-testid="lead-badge"]').text()).toBe('3')
    expect(w.get('[data-testid="lead-badge"]').element.closest('a')!.getAttribute('aria-label')).toBe('Deals, 3 new leads')
    expect(w.findAll('[data-testid="lead-badge"]')).toHaveLength(1)
  })

  it('uses the singular and caps at 99+', async () => {
    const one = await shell('/app', {}, 1)
    expect(primary(one).get('a[aria-label]').attributes('aria-label')).toBe('Deals, 1 new lead')
    const many = await shell('/app', {}, 150)
    expect(many.get('[data-testid="lead-badge"]').text()).toBe('99+')
    expect(primary(many).get('a[aria-label]').attributes('aria-label')).toBe('Deals, 150 new leads')
  })

  it('announces an increase in a polite live region', async () => {
    vi.useFakeTimers()
    try {
      const w = await shell('/app', {}, 1)
      const region = w.get('[data-testid="lead-announcement"]')
      expect(region.attributes('aria-live')).toBe('polite')
      expect(region.text()).toBe('')
      vi.mocked(getLeadNotifications).mockResolvedValue({ unread: 2 })
      await vi.advanceTimersByTimeAsync(60_000)
      expect(region.text()).toBe('1 new lead')
    } finally {
      vi.useRealTimers()
    }
  })
})

describe('collapsible sidebar and sub-menus (Phase 34)', () => {
  const sidebarBtn = (w: Awaited<ReturnType<typeof shell>>) => w.get('button[data-testid="sidebar-toggle"]')

  it('toggles the rail with an accessible name and aria-expanded (REQ-1101)', async () => {
    const w = await shell('/app')
    expect(sidebarBtn(w).attributes('aria-label')).toBe('Collapse sidebar')
    expect(sidebarBtn(w).attributes('aria-expanded')).toBe('true')
    expect(w.get('.shell').classes()).not.toContain('rail')
    await sidebarBtn(w).trigger('click')
    expect(sidebarBtn(w).attributes('aria-label')).toBe('Expand sidebar')
    expect(sidebarBtn(w).attributes('aria-expanded')).toBe('false')
    expect(w.get('.shell').classes()).toContain('rail')
    expect(JSON.parse(localStorage.getItem('rental.nav')!).collapsed).toBe(true)
  })

  it('keeps every link name, the lead badge and tooltips in the rail (REQ-1102)', async () => {
    const w = await shell('/app', {}, 2)
    await sidebarBtn(w).trigger('click')
    const deals = primary(w).get('a[href="/app/deals"].parent')
    expect(deals.attributes('aria-label')).toBe('Deals, 2 new leads')
    expect(w.find('[data-testid="lead-badge"]').exists()).toBe(true)
    expect(deals.attributes('data-tip')).toBe('Deals')
    const rent = primary(w).get('a[href="/app/rent"]')
    expect(rent.text()).toContain('Rent & Ledger')
    expect(rent.text()).toContain('Coming soon')
    expect(w.find('ul.sub').exists()).toBe(false)
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(primary(w).classes()).toContain('tip-dismissed')
    await primary(w).trigger('mouseleave')
    expect(primary(w).classes()).not.toContain('tip-dismissed')
  })

  it('toggles a section without navigating and keeps the section marked (REQ-1103)', async () => {
    const w = await shell('/app/deals/compare')
    const btn = w.get('button[aria-label="Deals pages"]')
    expect(btn.attributes('aria-expanded')).toBe('true')
    const list = w.get('ul.sub')
    expect(btn.attributes('aria-controls')).toBe(list.attributes('id'))
    await btn.trigger('click')
    expect(btn.attributes('aria-expanded')).toBe('false')
    expect(btn.attributes('aria-controls')).toBeUndefined()
    expect(w.find('ul.sub').exists()).toBe(false)
    expect(w.vm.$route.path).toBe('/app/deals/compare')
    expect(primary(w).findAll('[aria-current="page"]').map((el) => el.text())).toEqual(['Deals'])
    await btn.trigger('click')
    expect(w.find('ul.sub').exists()).toBe(true)
  })

  it('restores a closed section after reload and reopens it on entry from elsewhere', async () => {
    const w = await shell('/app')
    await w.get('button[aria-label="Deals pages"]').trigger('click')
    expect(JSON.parse(localStorage.getItem('rental.nav')!).closed).toEqual(['deals'])
    await w.vm.$router.push('/app/deals/compare')
    await flushPromises()
    expect(w.find('ul.sub').exists()).toBe(true)
  })

  it('stays closed when moving inside the closed section', async () => {
    const w = await shell('/app/deals')
    await w.get('button[aria-label="Deals pages"]').trigger('click')
    await w.vm.$router.push('/app/deals/compare')
    await flushPromises()
    expect(w.find('ul.sub').exists()).toBe(false)
  })

  it('groups entries under non-link headings and hides nothing from links (REQ-1105)', async () => {
    const w = await shell('/app')
    const heads = primary(w).findAll('.nav-group')
    expect(heads.map((h) => h.text())).toEqual(['Workspace', 'Modules', 'Account'])
    expect(heads.some((h) => h.element.closest('a'))).toBe(false)
  })
})

describe('breadcrumb separators (Phase 34 REQ-1107)', () => {
  it('uses decorative chevron icons between crumbs, none before the first', async () => {
    const w = await shell('/app/deals/compare')
    const items = w.findAll('nav[aria-label="Breadcrumb"] li')
    expect(items.length).toBeGreaterThan(1)
    expect(items[0]!.find('svg').exists()).toBe(false)
    for (const li of items.slice(1)) {
      const sep = li.get('svg.crumb-sep')
      expect(sep.attributes('aria-hidden')).toBe('true')
    }
  })
})

describe('closed section on first load (Phase 34 REQ-1103)', () => {
  it('stays closed when the first route resolves after mount', async () => {
    localStorage.clear()
    localStorage.setItem('rental.nav', JSON.stringify({ collapsed: false, closed: ['deals'] }))
    loadNavState()
    vi.mocked(getLeadNotifications).mockResolvedValue({ unread: 0 })
    const router = createRouter({ history: createMemoryHistory(), routes: routes.map((r) => ('component' in r ? { ...r, component: Stub } : r)) as RouteRecordRaw[] })
    const pinia = createPinia()
    setActivePinia(pinia)
    const w = mount(AppShell, { global: { plugins: [router, pinia, PrimeVue] } })
    await router.push('/app/deals')
    await flushPromises()
    expect(w.find('ul.sub').exists()).toBe(false)
  })
})
