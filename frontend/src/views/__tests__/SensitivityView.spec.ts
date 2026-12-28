import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import { ApiError, runSensitivity, type SensitivityResult } from '@/api/client'
import SensitivityView from '../SensitivityView.vue'

vi.mock('vue-router', () => ({ useRoute: () => ({ params: { id: 'e1' } }) }))
vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  runSensitivity: vi.fn<typeof import('@/api/client').runSensitivity>(),
}))
const runMock = vi.mocked(runSensitivity)
const mountView = () => mount(SensitivityView, { global: { stubs: { EvaluationTabs: { template: '<nav />' } }, plugins: [PrimeVue] } })

const cell = (row_index: number, col_index: number, extra: object = {}) => ({
  row_index, col_index, step_label: 's', flexed_value: 1, value: 100, reason: null, pass_state: 'pass', rank: 3, is_base: false, ...extra,
})
const twoWay = (metric: 'monthly_cash_flow' | 'cap_rate', pass: string): SensitivityResult => ({
  mode: 'two_way',
  metric,
  metrics: ['monthly_cash_flow', 'dscr', 'cap_rate'],
  base: { engine_version: '2026.12.12', values: { monthly_cash_flow: 1, dscr: 1, cap_rate: 1 } },
  axes: [
    { input: 'purchase_price', label: 'Purchase price', unit: 'percent', steps: [{ step: 0, label: '0%' }, { step: 5, label: '+5%' }] },
    { input: 'monthly_rent', label: 'Monthly rent', unit: 'percent', steps: [{ step: 0, label: '0%' }] },
  ],
  cells: [cell(0, 0, { is_base: true, pass_state: pass }), cell(1, 0, { value: null, reason: 'invalid_input', pass_state: 'unknown', rank: null })],
}) as SensitivityResult

describe('SensitivityView', () => {
  beforeEach(() => vi.clearAllMocks())

  it('renders text values, base label, markers and Unknown with reason', async () => {
    runMock.mockResolvedValue(twoWay('monthly_cash_flow', 'fail'))
    const w = mountView()
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(runMock).toHaveBeenCalledWith('e1', { axes: [{ input: 'purchase_price' }, { input: 'monthly_rent' }], metric: 'monthly_cash_flow' })
    const cells = w.findAll('[data-testid="sens-cell"]')
    expect(cells[0]!.text()).toContain('$100.00')
    expect(cells[0]!.text()).toContain('Base case')
    expect(cells[0]!.text()).toContain('Misses target')
    expect(cells[0]!.text()).not.toMatch(/\bFail\b/)
    expect(cells[0]!.classes()).toContain('heat-3')
    expect(cells[1]!.text()).toContain('Unknown (invalid input)')
    expect(w.get('[role="region"]').attributes('tabindex')).toBe('0')
    expect(w.get('[role="region"]').attributes('aria-label')).toBeTruthy()
    expect(w.text()).toContain('Estimates for decision support, not guaranteed returns.')
  })

  it('shows no pass or fail marker for cap rate cells', async () => {
    runMock.mockResolvedValue(twoWay('cap_rate', 'none'))
    const w = mountView()
    await w.get('form').trigger('submit')
    await flushPromises()
    const first = w.findAll('[data-testid="sens-cell"]')[0]!
    expect(first.text()).toContain('100.00%')
    expect(first.text()).not.toMatch(/Pass|Fail|Criteria/)
  })

  it.each([['pass', 'Meets target'], ['fail', 'Misses target'], ['unknown', 'Criteria unknown'], ['not_applicable', 'Criteria not applicable']])(
    '%s shows "%s" and never Pass or Fail as a tag (REQ-2303)',
    async (state, words) => {
      runMock.mockResolvedValue(twoWay('monthly_cash_flow', state))
      const w = mountView()
      await w.get('form').trigger('submit')
      await flushPromises()
      const text = w.findAll('[data-testid="sens-cell"]')[0]!.text()
      expect(text).toContain(words)
      expect(text).not.toMatch(/\b(Pass|Fail)\b/)
    },
  )

  it('explains the heat color once in a legend above the grid (REQ-2303)', async () => {
    runMock.mockResolvedValue(twoWay('monthly_cash_flow', 'pass'))
    const w = mountView()
    await w.get('form').trigger('submit')
    await flushPromises()
    const legend = 'Color shows where a value ranks in this grid (green is highest), not whether it meets the target.'
    expect(w.text().split(legend).length - 1).toBe(1)
    expect(w.get('[data-testid="sens-legend"]').element.compareDocumentPosition(w.get('[role="region"]').element) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('sizes the three selects like other fields (REQ-2306)', () => {
    const src = readFileSync(resolve(__dirname, '../SensitivityView.vue'), 'utf8')
    const rule = src.match(/\.controls select\s*\{([^}]*)\}/)?.[1] ?? ''
    expect(rule).toContain('min-height: var(--target-min)')
    expect(rule).toContain('padding: var(--space-2)')
    expect(rule).toContain('font: inherit')
  })

  it('has no Save, Decide or Snapshot action', async () => {
    runMock.mockResolvedValue(twoWay('monthly_cash_flow', 'pass'))
    const w = mountView()
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.findAll('button').map((b) => b.text())).toEqual(['Run sensitivity'])
  })

  it('shows the 409 message instead of a grid', async () => {
    runMock.mockRejectedValue(new ApiError(409, 'sensitivity_not_supported', 'Sensitivity analysis is available for long-term rental evaluations only.'))
    const w = mountView()
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid="sens-error"]').text()).toContain('long-term rental')
    expect(w.find('[role="region"]').exists()).toBe(false)
  })

  it('blocks running with the same input twice', async () => {
    const w = mountView()
    await w.get('[data-testid="sens-second"]').setValue('purchase_price')
    expect(w.get('button').attributes('disabled')).toBeDefined()
  })
})
