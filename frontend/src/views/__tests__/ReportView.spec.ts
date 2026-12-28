import { readFileSync } from 'node:fs'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

import { ApiError, getAnalysis, getEvaluation, listHistory } from '@/api/client'
import ReportView from '../ReportView.vue'

const route = { params: { dealId: 'd1' } as Record<string, string>, query: {} as Record<string, string> }
vi.mock('vue-router', () => ({ useRoute: () => route, RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } }))
vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getEvaluation: vi.fn<typeof import('@/api/client').getEvaluation>(),
  listHistory: vi.fn<typeof import('@/api/client').listHistory>(),
  getAnalysis: vi.fn<typeof import('@/api/client').getAnalysis>(),
}))
const evalMock = vi.mocked(getEvaluation)
const histMock = vi.mocked(listHistory)
const analysisMock = vi.mocked(getAnalysis)

const metric = (value: number | null) => ({ state: 'available', value })
const ltr = (extra: object = {}) => ({
  strategy: 'ltr',
  inputs: { evaluation: { property: { address: '1 Oak St', asset_type: 'Single-Family', state: 'Texas', sq_ft: 1500, year_built: null }, purchase_price: 200000 } },
  assumptions: { criteria: { dscr_target: 1.2 }, purchase_mode: 'financed', vacancy_is_override: false },
  results: {
    evaluation: {
      status: 'investigate', reasons: ['Cash flow is thin.'], criteria_results: [{ reason: 'DSCR meets the 1.20 target.' }],
      metrics: { noi: metric(18000), effective_gross_income: metric(30000), monthly_cash_flow: metric(0), dscr: metric(1.25), cap_rate: metric(12.5), cash_on_cash: metric(null), total_cash_required: metric(55000) },
    },
  },
  warnings: [{ code: 'RENT_ZERO', message: 'x' }],
  missing_fields: ['monthly_rent'],
  ...extra,
})
const detail = (payload: Record<string, unknown>, o: object = {}) => ({ id: 's1', origin: 'save', revision: 2, created_at: '2026-12-21T09:00:00Z', outdated: false, payload, ...o })
const setup = (payload: Record<string, unknown> | null, o: object = {}) => {
  evalMock.mockResolvedValue({ id: 'd1', name: 'Oak', current_step: 'income', revision: 2, inputs: {}, results: {} })
  histMock.mockResolvedValue({ items: payload ? [{ kind: 'analysis', id: 's1', created_at: '', revision: 2, outdated: false, status: 'pass' }] : [], next_offset: null, current_revision: 2 } as never)
  if (payload) analysisMock.mockResolvedValue(detail(payload, o))
}
const mountView = async () => { const w = mount(ReportView as never); await flushPromises(); return w }

beforeEach(() => { route.query = {}; vi.clearAllMocks() })

describe('ReportView content (REQ-1503)', () => {
  it('shows each section from the payload; null is Not provided and 0 stays 0', async () => {
    setup(ltr())
    const w = await mountView()
    expect(w.findAll('h1')).toHaveLength(1)
    expect(w.get('[data-testid="report-asof"]').text()).toContain('Latest analysis')
    const summary = w.get('[data-testid="report-summary"]').text()
    expect(summary).toContain('1 Oak St')
    expect(summary).toContain('$200,000.00')
    expect(summary).toMatch(/Year built\s*Not provided/)
    expect(w.get('[data-testid="report-verdict"]').text()).toContain('Needs review')
    expect(w.get('[data-testid="report-reasons"]').text()).toContain('Cash flow is thin.')
    const kpi = w.get('[data-testid="report-kpis"]').text()
    expect(kpi).toContain('Net operating income (per year)$18,000.00')
    expect(kpi).toContain('Monthly cash flow (per month)$0.00')
    expect(kpi).toContain('Cap rate12.50%')
    expect(kpi).toContain('Cash on cashNot provided')
    expect(w.get('[data-testid="report-assumptions"]').text()).toContain('Purchase modefinanced')
    expect(w.get('[data-testid="report-missing"]').text()).toBe('monthly_rent')
    expect(w.get('[data-testid="report-warnings"]').text()).toContain('Monthly rent is 0')
    expect(w.get('[data-testid="report-disclaimer"]').text()).toContain('not legal, tax, or investment advice')
  })

  it('prints each verdict reason once when both sources hold the same sentences (REQ-2301)', async () => {
    const both = ['Monthly cash flow meets the $300 target.', 'DSCR meets the 1.20 target.']
    const p = ltr()
    p.results.evaluation.reasons = both
    p.results.evaluation.criteria_results = both.map((reason) => ({ reason }))
    setup(p)
    const w = await mountView()
    for (const r of both) expect(w.text().split(r).length - 1).toBe(1)
    expect(w.find('[data-testid="report-criteria"]').exists()).toBe(false)
  })

  it('keeps distinct reasons from both sources and renders no empty list (REQ-2301)', async () => {
    setup(ltr())
    let w = await mountView()
    expect(w.get('[data-testid="report-reasons"]').findAll('li').map((l) => l.text())).toEqual(['Cash flow is thin.', 'DSCR meets the 1.20 target.'])
    const p = ltr()
    p.results.evaluation.reasons = []
    p.results.evaluation.criteria_results = []
    setup(p)
    w = await mountView()
    expect(w.find('[data-testid="report-reasons"]').exists()).toBe(false)
  })

  it('shows money in Key figures and money targets with $ and two decimals (REQ-2302)', async () => {
    const p = ltr()
    p.results.evaluation.metrics.noi = metric(19536)
    p.results.evaluation.metrics.effective_gross_income = metric(30000)
    p.results.evaluation.metrics.monthly_cash_flow = metric(630.05)
    p.assumptions = { criteria: { monthly_cash_flow_target: 300, dscr_target: 1.2 } } as never
    setup(p)
    const w = await mountView()
    const rows = w.get('[data-testid="report-kpis"]').findAll('tbody tr').map((r) => r.findAll('th,td').map((c) => c.text()))
    for (const label of ['Net operating income (per year)', 'Effective gross income (per year)', 'Monthly cash flow (per month)']) {
      expect(rows.find((r) => r[0] === label)![1]).toMatch(/^-?\$[\d,]+\.\d{2}$/)
    }
    const a = w.get('[data-testid="report-assumptions"]').text()
    expect(a).toContain('Target: Monthly cash flow target$300.00')
    expect(a).toContain('Target: DSCR target1.20x')
  })

  it.each([
    ['flip', { flip: { net_profit: 40000, roi_pct: 12.5, annualized_roi_pct: null, max_allowable_offer: 0, total_cash_needed: 1, costs: { all_in: 2 }, hold_months: 6 } }, 'Net profit$40,000.00', 'ROI12.50%'],
    ['wholesale', { wholesale: { net_wholesale_profit: 9000, fee_achievable: true } }, 'Net wholesale profit$9,000.00', 'Fee achievableYes'],
    ['str', { str: { revenue: 5, noi: 6, cash_on_cash_pct: 12.5, dscr: 1.1, nights_booked: 200 } }, 'Revenue (per year)$5.00', 'Nights booked (per year)200'],
  ])('%s KPIs read their own results block', async (strategy, results, a, b) => {
    setup({ ...ltr(), strategy, results: { evaluation: { status: 'pass', reasons: [], metrics: {} }, ...results } })
    const w = await mountView()
    const kpi = w.get('[data-testid="report-kpis"]').text()
    expect(kpi).toContain(a)
    expect(kpi).toContain(b)
  })

  it('an unregistered strategy shows the no-KPI note', async () => {
    setup({ ...ltr(), strategy: 'multifamily' })
    const w = await mountView()
    expect(w.get('[data-testid="report-no-kpis"]').text()).toBe('No KPIs available for this strategy.')
  })

  it('a snapshot report is labeled, reads only that analysis, and notes stale inputs', async () => {
    route.query = { analysis: 's9' }
    setup(ltr(), { outdated: true })
    const w = await mountView()
    expect(w.get('[data-testid="report-asof"]').text()).toContain('Saved snapshot')
    expect(w.find('[data-testid="report-stale"]').exists()).toBe(true)
    expect(histMock).not.toHaveBeenCalled()
    expect(analysisMock).toHaveBeenCalledWith('d1', 's9')
  })

  it('latest report makes the D10 reads: deal, history, one analysis', async () => {
    setup(ltr())
    await mountView()
    expect([evalMock.mock.calls.length, histMock.mock.calls.length, analysisMock.mock.calls.length]).toEqual([1, 1, 1])
  })

  it('pages history until an analysis is found', async () => {
    setup(ltr())
    histMock.mockReset()
    histMock.mockResolvedValueOnce({ items: [{ kind: 'decision', id: 'x' }], next_offset: 50, current_revision: 2 } as never)
      .mockResolvedValueOnce({ items: [{ kind: 'analysis', id: 's1' }], next_offset: null, current_revision: 2 } as never)
    await mountView()
    expect(histMock).toHaveBeenLastCalledWith('d1', 50)
    expect(analysisMock).toHaveBeenCalledWith('d1', 's1')
  })

  it('no saved analysis shows the empty state and a disabled Print button (D9)', async () => {
    setup(null)
    const w = await mountView()
    expect(w.find('[data-testid="report-empty"]').exists()).toBe(true)
    expect(w.get('[data-testid="print-btn"]').attributes('disabled')).toBeDefined()
  })

  it('an unknown deal shows the not-found state', async () => {
    evalMock.mockRejectedValue(new ApiError(404, 'NOT_FOUND', 'x'))
    const w = await mountView()
    expect(w.get('[role="alert"]').text()).toContain('unavailable')
  })
})

describe('ReportView print (REQ-1504)', () => {
  it('the button calls window.print once', async () => {
    setup(ltr())
    const spy = vi.spyOn(window, 'print').mockImplementation(() => undefined)
    const w = await mountView()
    await w.get('[data-testid="print-btn"]').trigger('click')
    expect(spy).toHaveBeenCalledTimes(1)
  })

  it('report links are not rendered with their URL as text', async () => {
    setup(null)
    const w = await mountView()
    for (const a of w.findAll('a')) expect(a.text()).not.toContain('/app/')
  })

  const css = readFileSync(`${process.cwd()}/src/views/ReportView.vue`, 'utf8')
  const printBlock = css.slice(css.indexOf('@media print'))

  it('print stylesheet hides the shell and buttons and controls page breaks', () => {
    expect(css).toMatch(/@page\s*{\s*margin:/)
    expect(printBlock).toMatch(/:not\(\.content\)[^{]*\.no-print[^{]*{\s*display:\s*none/)
    expect(printBlock).toMatch(/\.report tr[^{]*\.kpi-block[^{]*{\s*break-inside:\s*avoid/)
    expect(printBlock).toMatch(/h1[^{]*h2[^{]*{\s*break-after:\s*avoid/)
  })

  it('print stylesheet never prints link targets', () => {
    expect(css).not.toMatch(/::after\s*{[^}]*attr\(href\)/)
  })
})
