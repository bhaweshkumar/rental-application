import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { AnalysisDetail, EvaluationSummary } from '@/api/client'
import CompareView from '../CompareView.vue'
import DealsView from '../DealsView.vue'
import SnapshotView from '../SnapshotView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  compareEvaluations: vi.fn<typeof import('@/api/client').compareEvaluations>(),
  getAnalysis: vi.fn<typeof import('@/api/client').getAnalysis>(),
}))
import { compareEvaluations, getAnalysis, listEvaluations } from '@/api/client'

const item = (id: string, strategy?: string): EvaluationSummary => ({
  id, name: `N-${id}`, address: null, current_step: 'property', complete: true, updated_at: null, revision: 1, strategy, status: 'analysis',
})
const list = (...items: EvaluationSummary[]) => ({ items, counts: { total: items.length, incomplete: 0 } })
const Stub = { template: '<p>x</p>' }

async function mountWith(component: object, path: string, route = '/x') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: route, component }, { path: '/app/deals/:id/:step', component: Stub }, { path: '/app/deals/new', component: Stub }, { path: '/app/deals/compare', component: Stub }, { path: '/app/deals/import', component: Stub }],
  })
  await router.push(path)
  const w = mount(component, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.mocked(listEvaluations).mockReset()
  vi.mocked(compareEvaluations).mockReset()
  vi.mocked(getAnalysis).mockReset()
})

describe('Deals pipeline strategy label (REQ-912)', () => {
  it('shows each row strategy, reading a missing one as Long-term rental', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a', 'flip'), item('b', 'ltr'), item('c'), item('d', 'wholesale'), item('e', 'str')) as never)
    const w = await mountWith(DealsView, '/x')
    expect(w.findAll('[data-testid=strategy-label]').map((e) => e.text())).toEqual(['Flip', 'Long-term rental', 'Long-term rental', 'Wholesale', 'Short-term rental'])
  })
})

describe('Compare excludes Flip rows (REQ-912)', () => {
  beforeEach(() => {
    vi.mocked(listEvaluations).mockImplementation(async (archived) =>
      list(...(archived ? [] : [item('a', 'ltr'), item('b', 'ltr'), item('f', 'flip')])) as never)
  })

  it('disables a Flip row with the stated reason and keeps LTR rows selectable', async () => {
    const w = await mountWith(CompareView, '/x')
    const boxes = w.findAll('input[type=checkbox]')
    expect(boxes.map((b) => b.attributes('disabled') !== undefined)).toEqual([false, false, true])
    expect(w.get('[data-testid=not-ltr]').text()).toBe('Compare supports long-term rentals only.')
    expect(boxes[2]!.attributes('aria-describedby')).toBe('why-f')
  })

  it('a direct ?ids= link with a Flip id preselects the LTR ids and shows the message', async () => {
    const w = await mountWith(CompareView, '/x?ids=a&ids=f&ids=b')
    expect(w.get('[data-testid=compare-notice]').text()).toBe('Compare supports long-term rentals only.')
    expect(w.get('[data-testid=selection-count]').text()).toContain('2 of 6 selected')
    expect(w.findAll('input[type=checkbox]').map((b) => (b.element as HTMLInputElement).checked)).toEqual([true, true, false])
  })

  it('a server exclusion for an unsupported strategy reads as the same reason', async () => {
    vi.mocked(compareEvaluations).mockResolvedValue({
      metric: 'all_in_cost', direction: 'ascending', rows: [], excluded: [{ id: 'f', reason: 'unsupported_strategy' }],
    })
    const w = await mountWith(CompareView, '/x')
    await w.findAll('input[type=checkbox]').slice(0, 2).reduce(async (p, b) => (await p, void (await b.setValue(true))), Promise.resolve())
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid=excluded]').text()).toContain('Compare supports long-term rentals only.')
  })
})

describe('Snapshot view for a Flip record (REQ-910)', () => {
  it('renders the Flip figures stored in the payload', async () => {
    const analysis: AnalysisDetail = {
      id: 's1', origin: 'save', revision: 1, created_at: '2026-12-27T10:00:00Z', outdated: true,
      payload: {
        strategy: 'flip', warnings: [],
        results: {
          evaluation: { status: 'near', reasons: [], missing_fields: [] },
          flip: {
            net_profit: 26300, roi_pct: 22.42, annualized_roi_pct: 44.84, max_allowable_offer: 181500, total_cash_needed: 117300, hold_months: 6,
            costs: { purchase: 200000, closing: 6000, rehab_base: 45000, contingency: 4500, rehab_total: 49500, holding: 9000, points: 3200, interest: 9600, financing_total: 12800, selling: 26400, all_in: null },
          },
        },
      },
    }
    vi.mocked(getAnalysis).mockResolvedValue(analysis)
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals/:id/history/:kind/:recordId', component: SnapshotView }] })
    await router.push('/app/deals/e1/history/analysis/s1')
    const w = mount(SnapshotView, { global: { plugins: [router], stubs: { EvaluationTabs: { template: '<nav />' } } } })
    await flushPromises()
    const figures = w.get('[data-testid=flip-figures]').text()
    expect(figures).toContain('Net profit: $26,300.00')
    expect(figures).toContain('ROI: 22.42%')
    expect(figures).toContain('Annualized ROI (simple): 44.84%')
    expect(figures).toContain('Max allowable offer: $181,500.00')
    expect(figures).toContain('Hold: 6 months')
    expect(w.get('[data-testid=flip-snapshot-costs]').text()).toContain('All-in cost: Unknown')
    expect(w.text()).toContain('Near criteria')
    expect(w.text()).toContain('Outdated')
  })
})

describe('Snapshot view for a Wholesale record (REQ-1010)', () => {
  it('renders the Wholesale figures stored in the payload', async () => {
    const analysis: AnalysisDetail = {
      id: 's1', origin: 'save', revision: 1, created_at: '2026-12-27T10:00:00Z', outdated: true,
      payload: {
        strategy: 'wholesale', warnings: [],
        results: {
          evaluation: { status: 'meets_criteria', reasons: [], missing_fields: [] },
          wholesale: {
            end_buyer_max_price: 170000, max_contract_price: 158000, end_buyer_price: 162000, spread: 20000, fee_achievable: true,
            net_wholesale_profit: 10500, end_buyer_profit_estimate: 98000,
            costs: { assignment_fee: 12000, marketing: 500, closing: 1000, total: null },
          },
        },
      },
    }
    vi.mocked(getAnalysis).mockResolvedValue(analysis)
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals/:id/history/:kind/:recordId', component: SnapshotView }] })
    await router.push('/app/deals/e1/history/analysis/s1')
    const w = mount(SnapshotView, { global: { plugins: [router], stubs: { EvaluationTabs: { template: '<nav />' } } } })
    await flushPromises()
    const figures = w.get('[data-testid=wholesale-figures]').text()
    expect(figures).toContain('End-buyer MAO: $170,000.00')
    expect(figures).toContain('Spread vs contract: $20,000.00')
    expect(figures).toContain('Net wholesale profit: $10,500.00')
    expect(figures).toContain('End-buyer profit estimate: $98,000.00')
    expect(w.get('[data-testid=wholesale-snapshot-costs]').text()).toContain('Total costs: Unknown')
    expect(w.get('[data-testid=snapshot-strategy]').text()).toContain('Wholesale')
    expect(w.text()).toContain('Meets criteria')
    expect(w.text()).toContain('Outdated')
  })
})

describe('Snapshot view for a Short-term rental record (REQ-1210)', () => {
  const payload = (purchase_mode: string) => ({
    strategy: 'str', warnings: [], assumptions: { purchase_mode },
    results: {
      evaluation: { status: 'meets_criteria', reasons: [], missing_fields: [] },
      str: {
        revenue: 47450, noi: 13933.83, annual_debt_service: 0, annual_cash_flow: 13933.83, monthly_cash_flow: 1161.15, total_cash_needed: 334000,
        cash_on_cash_pct: 4.17, cap_rate_pct: 4.64, dscr: null, break_even_occupancy_pct: 30.71,
        costs: { platform_fees: 1423.5, management: 9490, str_tax: 3796, cleaning: 6326.67, operating_expenses: null },
      },
    },
  })
  async function open(p: unknown) {
    vi.mocked(getAnalysis).mockResolvedValue({ id: 's1', origin: 'save', revision: 1, created_at: '2026-12-27T10:00:00Z', outdated: true, payload: p } as AnalysisDetail)
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals/:id/history/:kind/:recordId', component: SnapshotView }] })
    await router.push('/app/deals/e1/history/analysis/s1')
    const w = mount(SnapshotView, { global: { plugins: [router], stubs: { EvaluationTabs: { template: '<nav />' } } } })
    await flushPromises()
    return w
  }

  it('renders the STR figures stored in the payload, DSCR not applicable for cash, and the outdated mark', async () => {
    const w = await open(payload('cash'))
    const figures = w.get('[data-testid=str-figures]').text()
    expect(figures).toContain('Monthly cash flow: $1,161.15')
    expect(figures).toContain('Annual revenue: $47,450.00')
    expect(figures).toContain('Occupancy break-even: 30.71%')
    expect(figures).toContain('Cash-on-cash: 4.17%')
    expect(figures).toContain('Cap rate: 4.64%')
    expect(figures).toContain('DSCR: Not applicable')
    expect(w.get('[data-testid=str-snapshot-costs]').text()).toContain('Cleaning: $6,326.67')
    expect(w.get('[data-testid=str-snapshot-costs]').text()).toContain('Operating expenses: Unknown')
    expect(w.get('[data-testid=snapshot-strategy]').text()).toContain('Short-term rental')
    expect(w.text()).toContain('Meets criteria')
    expect(w.text()).toContain('Outdated')
  })

  it('a financed record shows its DSCR ratio', async () => {
    const p = payload('financed')
    p.results.str.dscr = 1.16 as never
    expect((await open(p)).get('[data-testid=str-figures]').text()).toContain('DSCR: 1.16x')
  })
})
