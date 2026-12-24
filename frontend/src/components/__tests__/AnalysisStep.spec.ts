import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, type EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import AnalysisStep from '../steps/AnalysisStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
}))
import { updateEvaluation } from '@/api/client'
const update = vi.mocked(updateEvaluation)

// Server results for backend/tests/test_evaluations_api.py FILLED (captured from compute_results).
const FILLED_RESULTS = {
  engine_version: '2026.12.3',
  complete: true,
  missing_fields: [],
  missing_fields_by_step: { property: [], income: [], financing: [], expenses: [] },
  output_states: { noi: 'available', cap_rate: 'available', cash_on_cash_return: 'available', dscr: 'available', monthly_cash_flow: 'available', total_cash_required: 'available', effective_gross_income: 'available', annual_operating_expenses: 'available' },
  verdict: {
    status: 'pass',
    reasons: ['Monthly cash flow meets or exceeds the $300 passive-income target.', 'DSCR meets or exceeds the 1.20 lender safety threshold.'],
  },
  outputs: {
    effective_gross_income: 27636.0, annual_operating_expenses: 8100.0, noi: 19536.0,
    monthly_cash_flow: 630.0462572312266, dscr: 1.631338137460354, cap_rate: 9.768,
    cash_on_cash_return: 13.148791455260382, total_cash_required: 57500.0,
  },
  financing: {
    loan_amount: 150000.0, down_payment: 50000.0, closing_costs: 6000.0,
    monthly_payment: 997.9537427687735, annual_debt_service: 11975.444913225281,
  },
}
const EMPTY_RESULTS = {
  engine_version: '2026.12.3',
  complete: false,
  missing_fields: ['state', 'purchase_price', 'monthly_rent', 'loan_amount', 'annual_property_taxes'],
  missing_fields_by_step: { property: ['state', 'purchase_price'], income: ['monthly_rent'], financing: ['loan_amount'], expenses: ['annual_property_taxes'] },
  verdict: { status: 'fail', reasons: ['Required inputs are missing for a complete verdict.'] },
  output_states: { effective_gross_income: 'unavailable', annual_operating_expenses: 'unavailable', noi: 'unavailable', monthly_cash_flow: 'unavailable', dscr: 'unavailable', cap_rate: 'unavailable', cash_on_cash_return: 'unavailable', total_cash_required: 'unavailable' },
  outputs: { effective_gross_income: null, annual_operating_expenses: null, noi: null, monthly_cash_flow: null, dscr: null, cap_rate: null, cash_on_cash_return: null, total_cash_required: null },
  financing: { loan_amount: null, down_payment: null, closing_costs: null, monthly_payment: null, annual_debt_service: null },
}

const detail = (results: Record<string, unknown>): EvaluationDetail => ({
  id: 'e1', name: 'Oak', current_step: 'analysis', revision: 1, inputs: { purchase_price: 200000 }, results,
})

async function mountWith(results: Record<string, unknown>, prep?: (s: ReturnType<typeof useEvaluationStore>) => void) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/evaluations/:id/history', name: 'evaluation-history', component: { template: '<div />' } }, { path: '/evaluations/:id/history/:kind/:recordId', name: 'analysis-snapshot', component: { template: '<div />' } }, { path: '/evaluations/:id/:step', name: 'evaluation', component: { template: '<i />' } }],
  })
  await router.push('/evaluations/e1/analysis')
  const store = useEvaluationStore()
  store.load(detail(results))
  prep?.(store)
  const w = mount(AnalysisStep, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return { w, store }
}
const val = (w: Awaited<ReturnType<typeof mountWith>>['w'], k: string) => w.get(`[data-testid="value-${k}"]`).text()

beforeEach(() => {
  setActivePinia(createPinia())
  update.mockReset()
})

describe('AnalysisStep', () => {
  it('shows exact formatted fixture values', async () => {
    const { w } = await mountWith(FILLED_RESULTS)
    const expected: Record<string, string> = {
      noi: '$19,536.00', cap_rate: '9.77%', cash_on_cash_return: '13.15%', dscr: '1.63x',
      monthly_cash_flow: '$630.05', total_cash_required: '$57,500.00',
      effective_gross_income: '$27,636.00', annual_operating_expenses: '$8,100.00',
      monthly_payment: '$997.95', annual_debt_service: '$11,975.44', loan_amount: '$150,000.00',
      down_payment: '$50,000.00', closing_costs: '$6,000.00',
    }
    for (const [k, v] of Object.entries(expected)) expect(val(w, k)).toBe(v)
    expect(w.get('[data-testid="verdict-status"]').text()).toContain('Meets criteria')
    expect(w.text()).toContain('DSCR meets or exceeds the 1.20 lender safety threshold.')
    expect(w.text()).toContain('effective gross income minus operating expenses')
    expect(w.text()).toContain('2026.12.3')
    expect(w.get('[data-testid="disclaimer"]').text()).toMatch(/estimates for decision support.*not guaranteed returns.*not legal, tax, or investment advice/)
    expect(w.text()).not.toContain('Updating')
  })

  it('null values say not available, name missing inputs, and link to the step', async () => {
    const { w } = await mountWith(EMPTY_RESULTS)
    expect(val(w, 'dscr')).toBe('Not available yet')
    expect(val(w, 'noi')).toBe('Not available yet') // service reports 0 from missing inputs; never shown as $0
    expect(val(w, 'monthly_payment')).toBe('Not available yet')
    const card = w.get('[data-testid="metric-total_cash_required"]')
    expect(card.text()).toContain('Purchase price (Property)')
    const link = card.findAll('a').find((a) => a.text().startsWith('Purchase price'))!
    expect(link.attributes('href')).toBe('/evaluations/e1/property')
  })

  it('DSCR with no debt service says No debt', async () => {
    const r = { ...FILLED_RESULTS, output_states: { ...FILLED_RESULTS.output_states, dscr: 'not_applicable' }, outputs: { ...FILLED_RESULTS.outputs, dscr: null }, financing: { ...FILLED_RESULTS.financing, annual_debt_service: 0 } }
    const { w } = await mountWith(r)
    expect(val(w, 'dscr')).toBe('No debt')
  })

  it('negative cash flow has a minus sign and text', async () => {
    const r = { ...FILLED_RESULTS, outputs: { ...FILLED_RESULTS.outputs, monthly_cash_flow: -125.5 } }
    const { w } = await mountWith(r)
    expect(val(w, 'monthly_cash_flow')).toBe('-$125.50')
    expect(w.get('[data-testid="metric-monthly_cash_flow"]').text()).toContain('Negative cash flow')
  })

  it('shows Updating instead of stale values while dirty or saving', async () => {
    update.mockReturnValue(new Promise(() => {})) // save never returns: entry flush leaves status saving
    const { w, store } = await mountWith(FILLED_RESULTS, (s) => s.setInput('income', 'monthly_rent', 1))
    expect(store.status).toBe('saving')
    expect(val(w, 'noi')).toBe('Updating…')
    expect(w.text()).not.toContain('$19,536.00')
  })

  it('flushes pending edits on entry and then shows the returned results', async () => {
    update.mockImplementation(async () => ({ ...detail({ ...FILLED_RESULTS, outputs: { ...FILLED_RESULTS.outputs, noi: 1000 } }), revision: 2 }))
    const { w, store } = await mountWith(FILLED_RESULTS, (s) => s.setInput('income', 'monthly_rent', 1))
    expect(update).toHaveBeenCalledTimes(1)
    expect(store.status).toBe('saved')
    expect(val(w, 'noi')).toBe('$1,000.00')
  })

  it('does not save on entry when nothing is pending', async () => {
    await mountWith(FILLED_RESULTS)
    expect(update).not.toHaveBeenCalled()
  })

  it('failed save keeps inputs, shows the error, and marks results out of date', async () => {
    update.mockRejectedValue(new ApiError(500, 'SERVER_ERROR', 'Calculation failed.'))
    const { w, store } = await mountWith(FILLED_RESULTS, (s) => s.setInput('income', 'monthly_rent', 7))
    await flushPromises()
    expect(store.status).toBe('failed')
    expect((store.draft.income as { monthly_rent: number }).monthly_rent).toBe(7)
    expect(w.get('[data-testid="unsaved"]').text()).toContain('Calculation failed.')
    expect(w.get('[data-testid="unsaved"]').text()).toContain('out of date')
    expect(val(w, 'noi')).toBe('$19,536.00')
  })
})

describe('AnalysisStep projection', () => {
  it('still renders without a projection block (older saved results)', async () => {
    const { w } = await mountWith(FILLED_RESULTS)
    expect(w.find('[data-testid="projection"]').exists()).toBe(false)
    expect(val(w, 'noi')).toBe('$19,536.00')
  })

  it('renders the projection section when present', async () => {
    const { w } = await mountWith({ ...FILLED_RESULTS, projection: { status: 'unavailable', reasons: ['gross rent is unknown'], assumptions: {}, years: [], terminal_sale_value: null, outstanding_loan_principal: null, terminal_proceeds: null, net_present_value: null, irr_pct: null } })
    expect(w.get('[data-testid="projection"]').text()).toContain('gross rent is unknown')
  })
})
