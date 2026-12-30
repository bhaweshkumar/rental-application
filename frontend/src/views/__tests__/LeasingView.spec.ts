import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getLeasesSummary: vi.fn<typeof import('@/api/client').getLeasesSummary>(),
  listLeases: vi.fn<typeof import('@/api/client').listLeases>(),
}))
import { getLeasesSummary, listLeases, type HubLease, type LeasesSummary } from '@/api/client'
import LeasingView from '../LeasingView.vue'

const summary: LeasesSummary = {
  active: 3, month_to_month: 1, expiring_30: 1, expiring_60: 2, expiring_90: 2, expired_active: 1,
  vacant_units: 4, monthly_rent_total: 4500, deposits_held_total: 9000,
}
const row = (o: Partial<HubLease> & { id: string }): HubLease => ({
  unit_id: 'u1', tenant_name: 'Tess Tenant', tenant_email: null, tenant_phone: null, start_on: '2026-01-01', end_on: '2027-01-01',
  month_to_month: false, monthly_rent: 1500, security_deposit: 1500, status: 'active', ended_on: null, end_reason: null, notes: null,
  days_remaining: 100, rent_changes: [], created_at: null,
  unit: { id: 'u1', name: 'Unit 1' }, property: { id: 'p1', name: 'Elm Court', address: '1 Elm St', archived: false }, ...o,
})
const page = (items: HubLease[]) => ({ items, total: items.length, limit: 50, offset: 0 })

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: LeasingView },
      { path: '/app/listings', name: 'module-listings', component: { template: '<p />' } },
      { path: '/app/listings/:propertyId/units/:unitId', name: 'unit-detail', component: { template: '<p />' } },
    ],
  })
  await router.push('/')
  await router.isReady()
  const w = mount(LeasingView, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}

beforeEach(() => {
  vi.mocked(getLeasesSummary).mockResolvedValue(summary)
  vi.mocked(listLeases).mockResolvedValue(page([row({ id: 'l1' })]))
})
afterEach(() => vi.useRealTimers())

describe('LeasingView (REQ-3503)', () => {
  it('renders h1, disclaimer, summary and rows linking to unit-detail', async () => {
    const w = await mountView()
    expect(w.get('h1').text()).toBe('Leasing')
    expect(w.text()).toContain('owner-entered records for tracking, not accounting, legal, or tax records')
    expect(w.get('[data-testid="leasing-summary"]').text()).toContain('$4,500')
    expect(w.get('[data-testid="leasing-summary"]').text()).toContain('$9,000')
    expect(w.get('[data-testid="leasing-vacant-link"]').attributes('href')).toBe('/app/listings')
    const r = w.get('[data-testid="leasing-table"] tbody tr')
    expect(r.text()).toContain('Tess Tenant')
    expect(r.text()).toContain('Elm Court')
    expect(r.get('a').attributes('href')).toBe('/app/listings/p1/units/u1')
    expect(listLeases).toHaveBeenCalledTimes(1)
    expect(listLeases).toHaveBeenCalledWith({ status: 'active', expiring_within: undefined, q: undefined })
  })

  it('scroll region is focusable and labeled', async () => {
    const w = await mountView()
    const region = w.get('.table-wrap')
    expect(region.attributes('tabindex')).toBe('0')
    expect(region.attributes('role')).toBe('region')
    expect(region.attributes('aria-label')).toBeTruthy()
  })

  it('flags 30 days or fewer with text, expired-still-active, month-to-month, archived', async () => {
    vi.mocked(listLeases).mockResolvedValue(page([
      row({ id: 'a', days_remaining: 12 }),
      row({ id: 'b', days_remaining: -3, end_on: '2026-12-01' }),
      row({ id: 'c', month_to_month: true, end_on: null, days_remaining: null }),
      row({ id: 'd', status: 'ended', ended_on: '2026-06-01', days_remaining: null, property: { id: 'p1', name: 'Elm Court', address: null, archived: true } }),
    ]))
    const w = await mountView()
    const rows = w.findAll('[data-testid="leasing-table"] tbody tr').map((r) => r.text())
    expect(rows[0]).toContain('Ends in 12 days')
    expect(rows[1]).toContain('Expired, still active')
    expect(rows[2]).toContain('Month-to-month')
    expect(rows[3]).toContain('Archived')
  })

  it('each filter sends one request', async () => {
    const w = await mountView()
    await w.get('#leasing-status').setValue('all')
    await flushPromises()
    expect(listLeases).toHaveBeenCalledTimes(2)
    expect(listLeases).toHaveBeenLastCalledWith({ status: 'all', expiring_within: undefined, q: undefined })
    await w.get('#leasing-expiring').setValue('60')
    await flushPromises()
    expect(listLeases).toHaveBeenCalledTimes(3)
    expect(listLeases).toHaveBeenLastCalledWith({ status: 'all', expiring_within: 60, q: undefined })
    expect(getLeasesSummary).toHaveBeenCalledTimes(1)
  })

  it('debounces search into one request', async () => {
    const w = await mountView()
    vi.useFakeTimers()
    const input = w.get('#leasing-search')
    await input.setValue('t')
    await input.setValue('te')
    await input.setValue(' tess ')
    expect(listLeases).toHaveBeenCalledTimes(1)
    await vi.advanceTimersByTimeAsync(400)
    await flushPromises()
    expect(listLeases).toHaveBeenCalledTimes(2)
    expect(listLeases).toHaveBeenLastCalledWith({ status: 'active', expiring_within: undefined, q: 'tess' })
  })

  it('ignores a stale response', async () => {
    const w = await mountView()
    let slow!: (v: ReturnType<typeof page>) => void
    vi.mocked(listLeases).mockReturnValueOnce(new Promise((res) => { slow = res }))
    vi.mocked(listLeases).mockResolvedValueOnce(page([row({ id: 'new', tenant_name: 'Newer Person' })]))
    await w.get('#leasing-status').setValue('all')
    await w.get('#leasing-status').setValue('ended')
    await flushPromises()
    slow(page([row({ id: 'old', tenant_name: 'Older Person' })]))
    await flushPromises()
    expect(w.text()).toContain('Newer Person')
    expect(w.text()).not.toContain('Older Person')
  })

  it('failed summary keeps the table; retry reloads only the summary', async () => {
    vi.mocked(getLeasesSummary).mockRejectedValueOnce(new Error('x'))
    const w = await mountView()
    expect(w.get('[data-testid="leasing-summary-error"]').text()).toContain('Could not load')
    expect(w.find('[data-testid="leasing-table"]').exists()).toBe(true)
    await w.get('[data-testid="leasing-summary-retry"]').trigger('click')
    await flushPromises()
    expect(w.find('[data-testid="leasing-summary-error"]').exists()).toBe(false)
    expect(w.get('[data-testid="leasing-summary"]').text()).toContain('$4,500')
    expect(listLeases).toHaveBeenCalledTimes(1)
  })

  it('failed list keeps the summary; retry reloads only the list', async () => {
    vi.mocked(listLeases).mockRejectedValueOnce(new Error('x'))
    const w = await mountView()
    expect(w.get('[data-testid="leasing-list-error"]').text()).toContain('Could not load')
    expect(w.find('[data-testid="leasing-summary"]').exists()).toBe(true)
    await w.get('[data-testid="leasing-list-retry"]').trigger('click')
    await flushPromises()
    expect(w.find('[data-testid="leasing-table"]').exists()).toBe(true)
    expect(getLeasesSummary).toHaveBeenCalledTimes(1)
  })

  it('empty state links to Listings', async () => {
    vi.mocked(listLeases).mockResolvedValue(page([]))
    const w = await mountView()
    const empty = w.get('[data-testid="leasing-empty"]')
    expect(empty.get('a').attributes('href')).toBe('/app/listings')
  })

  it('shows visible "Showing N of M" and a narrow-filters note only when truncated', async () => {
    vi.mocked(listLeases).mockResolvedValue({ items: [row({ id: 'a' }), row({ id: 'b' })], total: 120, limit: 50, offset: 0 })
    const w = await mountView()
    const count = w.get('[data-testid="leasing-count"]')
    expect(count.text()).toBe('Showing 2 of 120 leases')
    expect(count.classes()).not.toContain('sr-only')
    expect(w.get('[data-testid="leasing-truncated"]').text()).toMatch(/narrow the filters or search/i)
  })

  it('shows no truncation note when all rows are shown', async () => {
    const w = await mountView()
    expect(w.get('[data-testid="leasing-count"]').text()).toBe('Showing 1 of 1 leases')
    expect(w.find('[data-testid="leasing-truncated"]').exists()).toBe(false)
  })
})
