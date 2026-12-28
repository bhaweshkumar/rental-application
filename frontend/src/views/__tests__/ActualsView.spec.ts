import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import { ACTUAL_LINES, ApiError, deleteActualMonth, getActuals, putActualMonth, rebaselineActuals, type ActualsPayload, type ActualsRow } from '@/api/client'
import ActualsView from '../ActualsView.vue'
import { routes } from '@/router'

vi.mock('vue-router', async (orig) => ({ ...(await orig<typeof import('vue-router')>()), useRoute: () => ({ params: { id: 'e1' } }) }))
vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getActuals: vi.fn<typeof import('@/api/client').getActuals>(),
  putActualMonth: vi.fn<typeof import('@/api/client').putActualMonth>(),
  deleteActualMonth: vi.fn<typeof import('@/api/client').deleteActualMonth>(),
  rebaselineActuals: vi.fn<typeof import('@/api/client').rebaselineActuals>(),
}))
const getMock = vi.mocked(getActuals)
const putMock = vi.mocked(putActualMonth)
const delMock = vi.mocked(deleteActualMonth)
const rebaseMock = vi.mocked(rebaselineActuals)

const stubs = { RouterLink: { props: ['to'], template: '<a><slot /></a>' }, EvaluationTabs: { template: '<nav />' } }
const mountView = () => mount(ActualsView, { global: { stubs, plugins: [PrimeVue] } })

const row = (o: Partial<ActualsRow> = {}): ActualsRow => ({ actual: null, baseline: null, variance: null, variance_pct: null, favorable: null, ...o })
const month = (period = '2027-01', lineOver: Record<string, ActualsRow> = {}, totalOver: Record<string, ActualsRow> = {}) => ({
  period,
  lines: Object.fromEntries(ACTUAL_LINES.map((l) => [l, null])) as never,
  comparison: {
    lines: { ...Object.fromEntries(ACTUAL_LINES.map((l) => [l, row()])), ...lineOver } as never,
    totals: {
      total_income: row({ complete: false }), total_expenses: row({ complete: false }), noi: row({ complete: false }), cash_flow: row({ complete: false }),
      ...totalOver,
    } as never,
  },
  updated_at: null,
})
const payload = (o: Partial<ActualsPayload> = {}): ActualsPayload => ({
  revision: 0, baseline: null, months: [], ytd: [], can_record: true, strategy_supported: true, archived: false, ...o,
})
const baseline = (newer = false) => ({ snapshot_id: 's1', assessment_revision: 3, created_at: '2026-12-20T10:00:00Z', newer_available: newer })

beforeEach(() => vi.clearAllMocks())

describe('ActualsView', () => {
  it('is routed at /app/deals/:id/actuals under the deals section, ahead of the step catch-all', () => {
    const i = routes.findIndex((r) => r.name === 'deal-actuals')
    expect(routes[i]).toMatchObject({ path: '/app/deals/:id/actuals', meta: { section: 'deals', title: 'Actuals' } })
    expect(i).toBeLessThan(routes.findIndex((r) => r.name === 'deal-step'))
  })

  it('blank sends null and typed 0 sends 0; blank is never turned into 0', async () => {
    getMock.mockResolvedValue(payload())
    putMock.mockResolvedValue({ revision: 1, month: month() })
    const w = mountView()
    await flushPromises()
    await w.get('#actuals-period').setValue('2027-01')
    await w.get('#actuals-rent').setValue(' 1200.50 ')
    await w.get('#actuals-hoa').setValue('0')
    await w.get('form').trigger('submit')
    await flushPromises()
    const lines = putMock.mock.calls[0]![3]
    expect(putMock.mock.calls[0]!.slice(0, 3)).toEqual(['e1', '2027-01', 0])
    expect(lines.rent).toBe('1200.50')
    expect(lines.hoa).toBe('0')
    expect(lines.utilities).toBeNull()
    expect(Object.values(lines).filter((v) => v === null)).toHaveLength(8)
  })

  it('shows the empty state naming the baseline', async () => {
    getMock.mockResolvedValue(payload())
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="actuals-empty"]').text()).toBe('No actuals yet.')
    expect(w.text()).toContain('latest saved analysis')
    expect(w.text()).toContain('not accounting, tax, or legal advice')
  })

  it('disables the form when there is no saved analysis', async () => {
    getMock.mockResolvedValue(payload({ can_record: false }))
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="actuals-no-baseline"]').text()).toContain('Save an analysis first')
    expect(w.get('#actuals-rent').attributes('disabled')).toBeDefined()
  })

  it('shows Partial, Not recorded and n/a as text, with favorable words', async () => {
    getMock.mockResolvedValue(payload({
      revision: 1, baseline: baseline(),
      months: [month('2027-01',
        {
          rent: row({ actual: 1000, baseline: 900, variance: 100, variance_pct: 11.11, favorable: true }),
          hoa: row({ actual: 50, baseline: null }),
          insurance: row({ actual: 80, baseline: 100, variance: -20, variance_pct: -20, favorable: true }),
          property_taxes: row({ actual: 300, baseline: 250, variance: 50, variance_pct: 20, favorable: false }),
        },
        { total_income: row({ actual: 1000, baseline: 900, variance: 100, variance_pct: 11.11, favorable: true, complete: false }) })],
    }))
    const w = mountView()
    await flushPromises()
    const text = w.text()
    expect(text).toContain('Compared with analysis revision 3')
    expect(text).toContain('Partial')
    expect(text).toContain('Not recorded')
    expect(text).toContain('$100.00 (Favorable)')
    expect(text).toContain('$50.00 (Unfavorable)')
    expect(text).toContain('11.11%')
    const hoa = w.findAll('tr').find((r) => r.text().startsWith('HOA'))!
    expect(hoa.text()).toContain('n/a')
  })

  it('shows a retryable error', async () => {
    getMock.mockRejectedValueOnce(new ApiError(500, 'BOOM', 'Server error'))
    getMock.mockResolvedValueOnce(payload())
    const w = mountView()
    await flushPromises()
    expect(w.get('[role="alert"]').text()).toContain('Server error')
    await w.get('button').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('No actuals yet.')
  })

  it('archived is read-only: no form, delete or re-baseline, table still renders', async () => {
    getMock.mockResolvedValue(payload({ archived: true, revision: 1, baseline: baseline(true), months: [month()] }))
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="actuals-archived"]').text()).toBe('Archived deals are read-only.')
    expect(w.find('form').exists()).toBe(false)
    expect(w.text()).not.toContain('Delete')
    expect(w.find('[data-testid="actuals-newer"]').exists()).toBe(false)
    expect(w.find('table').exists()).toBe(true)
  })

  it('newer analysis shows a notice and Re-baseline reloads the payload', async () => {
    getMock.mockResolvedValue(payload({ revision: 1, baseline: baseline(true), months: [month()] }))
    rebaseMock.mockResolvedValue(payload({ revision: 2, baseline: baseline(false), months: [month()] }))
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="actuals-newer"]').text()).toContain('Analysis has changed since this baseline')
    await w.get('[data-testid="actuals-newer"] button').trigger('click')
    await flushPromises()
    expect(rebaseMock).toHaveBeenCalledWith('e1', 1)
    expect(w.find('[data-testid="actuals-newer"]').exists()).toBe(false)
  })

  it('revision conflict keeps typed values and reloads on confirm', async () => {
    getMock.mockResolvedValue(payload())
    putMock.mockRejectedValue(new ApiError(409, 'REVISION_CONFLICT', 'conflict'))
    const w = mountView()
    await flushPromises()
    await w.get('#actuals-period').setValue('2027-01')
    await w.get('#actuals-rent').setValue('777')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid="actuals-conflict"]').text()).toContain('Actuals changed elsewhere; reload')
    getMock.mockClear()
    await w.get('[data-testid="actuals-conflict"] button').trigger('click')
    await flushPromises()
    expect(getMock).toHaveBeenCalledTimes(1)
    expect((w.get('#actuals-rent').element as HTMLInputElement).value).toBe('777')
  })

  it('unsupported strategy shows the message and no form', async () => {
    getMock.mockResolvedValue(payload({ strategy_supported: false }))
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="actuals-unsupported"]').text()).toBe('Actuals are available for long-term rental deals only.')
    expect(w.find('form').exists()).toBe(false)
  })

  it('renders 422 field errors beside the field with its label', async () => {
    getMock.mockResolvedValue(payload())
    putMock.mockRejectedValue(new ApiError(422, 'INVALID_AMOUNT', 'x', [{ code: 'INVALID_AMOUNT', errors: [{ field: 'rent', message: 'Use at most two decimal places.' }] }]))
    const w = mountView()
    await flushPromises()
    await w.get('#actuals-period').setValue('2027-01')
    await w.get('#actuals-rent').setValue('12.345')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('#err-rent').text()).toBe('Rent collected: Use at most two decimal places.')
    expect(w.get('#actuals-rent').attributes('aria-invalid')).toBe('true')
  })

  it('delete uses the current revision', async () => {
    getMock.mockResolvedValue(payload({ revision: 4, baseline: baseline(), months: [month('2027-02')] }))
    delMock.mockResolvedValue(payload({ revision: 5, baseline: baseline() }))
    const w = mountView()
    await flushPromises()
    await w.get('button[aria-label="Delete 2027-02"]').trigger('click')
    await flushPromises()
    expect(delMock).toHaveBeenCalledWith('e1', '2027-02', 4)
    expect(w.text()).toContain('No actuals yet.')
  })

  it('does arithmetic on no API money field (ADR-6)', () => {
    const source = readFileSync(join(__dirname, '../ActualsView.vue'), 'utf8')
    expect(source).not.toMatch(/\.(actual|baseline|variance|variance_pct)\s*[-+*/]\s*[\w(]/)
    expect(source).not.toMatch(/[\w)\]]\s*[-+*]\s*\w*\.(actual|baseline|variance|variance_pct)\b/)
  })
})
