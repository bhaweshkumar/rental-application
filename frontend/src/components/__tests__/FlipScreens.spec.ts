import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, getDecisionReadiness, type DecisionReadiness, type EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import DecisionStep from '../steps/DecisionStep.vue'
import FinancingStep from '../steps/FinancingStep.vue'
import FlipAnalysisStep from '../steps/FlipAnalysisStep.vue'
import FlipPlanStep from '../steps/FlipPlanStep.vue'
import ValueAddStep from '../steps/ValueAddStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
  getDecisionReadiness: vi.fn<typeof import('@/api/client').getDecisionReadiness>(),
}))
import { updateEvaluation } from '@/api/client'
const update = vi.mocked(updateEvaluation)
const readinessMock = vi.mocked(getDecisionReadiness)

// Server results for the spec worked example (captured from backend/tests/test_evaluation_flip_api.py).
const WORKED = {
  engine_version: '2026.12.11', complete: true, missing_fields: [],
  missing_fields_by_step: { property: [], financing: [], value_add: [], flip: [] },
  criteria: { mao_pct: { value: 70, is_default: true }, min_net_profit: { value: 25000, is_default: true }, min_roi_pct: { value: 15, is_default: false } },
  criteria_results: [
    { criterion: 'min_net_profit', target: 25000, status: 'pass', reason: 'Net profit meets the $25,000 target.' },
    { criterion: 'min_roi_pct', target: 15, status: 'pass', reason: 'ROI meets the 15% target.' },
    { criterion: 'mao_pct', target: 70, status: 'fail', reason: 'The purchase price is above the max allowable offer.' },
  ],
  costs: { purchase: 200000, closing: 6000, rehab_base: 45000, contingency: 4500, rehab_total: 49500, holding: 9000, points: 3200, interest: 9600, financing_total: 12800, selling: 26400, all_in: 277300 },
  net_profit: 26300, roi_pct: 22.42, annualized_roi_pct: 44.84, max_allowable_offer: 181500, total_cash_needed: 117300, hold_months: 6,
  verdict: { status: 'near', reasons: ['The purchase price is above the max allowable offer.'] },
  warnings: [{ code: 'FLIP_HOLDING_COSTS_ZERO', message: 'Monthly holding costs are 0.' }],
}
const UNKNOWN = {
  ...WORKED, complete: false, missing_fields: ['hold_months'], missing_fields_by_step: { property: [], financing: [], value_add: [], flip: ['hold_months'] },
  costs: { ...WORKED.costs, holding: null, all_in: null }, net_profit: null, roi_pct: null, annualized_roi_pct: null, total_cash_needed: null, hold_months: null,
  verdict: { status: 'incomplete', reasons: ['Missing or invalid inputs: hold_months'] }, warnings: [],
}

const flipDetail = (over: { inputs?: Record<string, unknown>; results?: Record<string, unknown> } = {}): EvaluationDetail => ({
  id: 'e1', name: 'Elm', current_step: 'flip', revision: 1, strategy: 'flip',
  inputs: { financing: { purchase_mode: 'financed' }, flip: {}, flip_criteria: {}, value_add: {}, ...over.inputs },
  results: over.results ?? {},
})

async function mountStep(component: object, d: EvaluationDetail) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:x(.*)*', component: { template: '<i />' } }, { path: '/d/:id/:step', name: 'deal-step', component: { template: '<i />' } }] })
  useEvaluationStore().load(d)
  const w = mount(component, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return w
}

beforeEach(() => {
  setActivePinia(createPinia())
  update.mockReset().mockImplementation(async (_id, body) => ({ ...flipDetail(), revision: body.expected_revision + 1 }))
})

describe('Flip plan step (REQ-908)', () => {
  it('shows hold, holding and selling fields plus the three criteria, with defaults labeled', async () => {
    const w = await mountStep(FlipPlanStep, flipDetail())
    for (const id of ['hold_months', 'monthly_holding_costs', 'selling_costs_pct']) expect(w.find(`#f-flip-${id}`).exists()).toBe(true)
    for (const id of ['mao_pct', 'min_net_profit', 'min_roi_pct']) expect(w.find(`#f-flip_criteria-${id}`).exists()).toBe(true)
    const crit = w.get('[data-testid=flip-criteria]').text()
    expect(crit).toContain('Default (assumption, REQ-905): 70% of ARV minus rehab (not yet confirmed)')
    expect(crit).toContain('Default (assumption, REQ-905): $25,000')
    expect(crit).toContain('Default (assumption, REQ-905): 15%')
  })

  it('a financed purchase shows the loan fields for the chosen mode; cash hides them', async () => {
    const w = await mountStep(FlipPlanStep, flipDetail({ inputs: { flip: { loan_mode: 'LTV %' } } }))
    expect(w.find('#f-flip-loan_mode').exists()).toBe(true)
    expect(w.find('#f-flip-loan_ltv_pct').exists()).toBe(true)
    expect(w.find('#f-flip-loan_amount').exists()).toBe(false)
    expect(w.find('#f-flip-loan_rate_pct').exists()).toBe(true)
    expect(w.find('#f-flip-points_pct').exists()).toBe(true)
    await w.get('#f-flip-loan_mode').setValue('Loan amount $')
    await w.get('#f-flip-loan_mode').trigger('change')
    expect(w.find('#f-flip-loan_amount').exists()).toBe(true)
    expect(w.find('#f-flip-loan_ltv_pct').exists()).toBe(false)

    const cash = await mountStep(FlipPlanStep, flipDetail({ inputs: { financing: { purchase_mode: 'cash' }, flip: { loan_mode: 'LTV %' } } }))
    expect(cash.find('#f-flip-loan_mode').exists()).toBe(false)
    expect(cash.find('#f-flip-points_pct').exists()).toBe(false)
    expect(cash.get('[data-testid=loan-cash]').text()).toContain('no loan, points or interest')
    expect(cash.find('#f-flip-hold_months').exists()).toBe(true)
  })

  it('with no loan mode chosen it asks for the mode instead of guessing LTV', async () => {
    const w = await mountStep(FlipPlanStep, flipDetail())
    expect(w.find('#f-flip-loan_ltv_pct').exists()).toBe(false)
    expect(w.find('#f-flip-loan_amount').exists()).toBe(false)
    expect(w.find('[data-testid=loan-mode-hint]').exists()).toBe(true)
  })

  it('saves a typed value to the flip group on blur and sends a criterion 0 as a real value', async () => {
    const w = await mountStep(FlipPlanStep, flipDetail())
    await w.get('#f-flip-hold_months').setValue('6')
    await w.get('#f-flip-hold_months').trigger('blur')
    await flushPromises()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { flip: { hold_months: 6 } } }))
    await w.get('#f-flip_criteria-min_net_profit').setValue('0')
    await w.get('#f-flip_criteria-min_net_profit').trigger('blur')
    await flushPromises()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { flip_criteria: { min_net_profit: 0 } } }))
  })

  it('blocks an out-of-range hold locally and shows a server error against the right field', async () => {
    const w = await mountStep(FlipPlanStep, flipDetail())
    await w.get('#f-flip-hold_months').setValue('61')
    await w.get('#f-flip-hold_months').trigger('blur')
    expect(w.get('#f-flip-hold_months-err').text()).toContain('1 to 60')
    expect(w.get('#f-flip-hold_months').attributes('aria-describedby')).toContain('f-flip-hold_months-err')

    update.mockRejectedValueOnce(new ApiError(422, 'VALIDATION_ERROR', 'invalid', [{ field: 'body → inputs → flip → points_pct', message: 'Input should be less than or equal to 100', type: 'x' }]))
    await w.get('#f-flip-points_pct').setValue('5')
    await w.get('#f-flip-points_pct').trigger('blur')
    await flushPromises()
    expect(w.get('#f-flip-points_pct-err').text()).toContain('less than or equal to 100')
    expect(w.find('#f-flip-loan_rate_pct-err').exists()).toBe(false)
  })

  it('the suggested default is a button reachable by keyboard and confirms the value', async () => {
    const w = await mountStep(FlipPlanStep, flipDetail())
    const btn = w.get('[data-testid=use-suggested-min_roi_pct]')
    expect(btn.element.tagName).toBe('BUTTON')
    expect(btn.attributes('type')).toBe('button')
    await btn.trigger('click')
    await useEvaluationStore().flush()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { flip_criteria: { min_roi_pct: 15 } } }))
  })
})

describe('Flip financing and value-add (REQ-908)', () => {
  it('Financing shows only purchase mode and closing costs, and links to the Flip plan', async () => {
    const w = await mountStep(FinancingStep, flipDetail())
    expect(w.find('[name=purchase_mode]').exists()).toBe(true)
    expect(w.find('#f-financing-closing_costs_pct').exists()).toBe(true)
    for (const id of ['mode', 'ltv_pct', 'down_payment', 'interest_rate_pct', 'term_years']) expect(w.find(`#f-financing-${id}`).exists()).toBe(false)
    expect(w.text()).not.toContain('Conventional mortgage')
    expect(w.get('[data-testid=flip-financing-note] a').text()).toBe('Flip plan step')
  })

  it('Financing is unchanged for LTR', async () => {
    const d = { ...flipDetail(), strategy: 'ltr' }
    const w = await mountStep(FinancingStep, d)
    expect(w.find('#f-financing-ltv_pct').exists()).toBe(true)
    expect(w.text()).toContain('Conventional mortgage')
  })

  it('Value-add for Flip keeps rehab, contingency and ARV and hides refinance and value-add results', async () => {
    const w = await mountStep(ValueAddStep, flipDetail())
    for (const id of ['rehab_rate_per_sqft', 'contingency_pct', 'arv']) expect(w.find(`#f-value_add-${id}`).exists()).toBe(true)
    expect(w.find('#f-value_add-refinance_ltv_pct').exists()).toBe(false)
    expect(w.find('[data-testid=va-all_in_cost]').exists()).toBe(false)
    expect(w.find('[data-testid=optional-note]').exists()).toBe(false)
    expect(w.get('[data-testid=flip-rehab-note]').text()).toContain('Required for Flip')
  })
})

describe('Flip analysis (REQ-909)', () => {
  it('shows the six tiles, the breakdown and the verdict from the server figures', async () => {
    const w = await mountStep(FlipAnalysisStep, flipDetail({ results: WORKED }))
    const v = (id: string) => w.get(`[data-testid=value-${id}]`).text()
    expect(v('flip_net_profit')).toBe('$26,300.00')
    expect(v('flip_roi')).toBe('22.42%')
    expect(v('flip_annualized_roi')).toBe('44.84%')
    expect(v('flip_max_allowable_offer')).toBe('$181,500.00')
    expect(v('flip_total_cash_needed')).toBe('$117,300.00')
    expect(v('flip_hold_months')).toBe('6 months')
    expect(w.findAll('[data-testid^=metric-]')).toHaveLength(6)
    expect(w.get('[data-testid=cost-all_in]').text()).toBe('$277,300.00')
    expect(w.get('[data-testid=cost-financing_total]').text()).toBe('$12,800.00')
    expect(w.get('[data-testid=verdict-status]').text()).toContain('Near criteria')
    expect(w.get('[data-testid=flip-warnings]').text()).toContain('Monthly holding costs are 0')
    expect(w.get('[data-testid=flip-criteria-results]').text()).toContain('Default (assumption, REQ-905)')
    expect(w.get('[data-testid=disclaimer]').text()).toContain('estimates for decision support')
  })

  it('a formula popover shows the spec formula text', async () => {
    const w = await mountStep(FlipAnalysisStep, flipDetail({ results: WORKED }))
    await w.get('[data-testid=math-button-flip_annualized_roi]').trigger('click')
    expect(w.get('[data-testid=math-flip_annualized_roi]').text()).toContain('ROI times 12 divided by hold months')
  })

  it('unknown inputs read Unknown and name the missing field; no refinance or projection blocks', async () => {
    const w = await mountStep(FlipAnalysisStep, flipDetail({ results: UNKNOWN }))
    for (const id of ['flip_net_profit', 'flip_roi', 'flip_annualized_roi', 'flip_total_cash_needed', 'flip_hold_months'])
      expect(w.get(`[data-testid=value-${id}]`).text()).toBe('Unknown')
    expect(w.get('[data-testid=value-flip_max_allowable_offer]').text()).toBe('$181,500.00')
    expect(w.get('[data-testid=cost-holding]').text()).toBe('Unknown')
    expect(w.get('[data-testid=metric-flip_net_profit]').text()).toContain('Hold period')
    expect(w.find('[data-testid=incomplete]').exists()).toBe(true)
    expect(w.text()).not.toMatch(/Refinance|Depreciation|Profit First|Projection/)
  })
})

describe('Flip decision readiness (REQ-909)', () => {
  const ready = (over: Partial<DecisionReadiness>): DecisionReadiness => ({
    revision: 1, status: 'incomplete', reasons: [], missing_fields: [], missing_fields_by_step: {}, warnings: [], decisions: {}, latest_decision: null, ...over,
  })
  async function mountDecision(r: DecisionReadiness) {
    readinessMock.mockResolvedValue(r)
    useEvaluationStore().load(flipDetail())
    const w = mount(DecisionStep, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
    await flushPromises()
    return w
  }

  it('lists the Flip missing fields under the Flip step labels and blocks Pursue', async () => {
    const w = await mountDecision(ready({ missing_fields: ['hold_months', 'arv'], missing_fields_by_step: { value_add: ['arv'], flip: ['hold_months'] } }))
    const t = w.get('#missing-h').element.parentElement!.textContent!
    expect(t).toContain('Rehab and ARV')
    expect(t).toContain('After-repair value (ARV)')
    expect(t).toContain('Flip plan')
    expect(t).toContain('Hold period')
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBe('true')
    expect(w.get('[data-testid=decide-investigate_further]').attributes('aria-disabled')).toBeUndefined()
  })

  it('allows Pursue when complete and the Flip warning is acknowledged', async () => {
    const w = await mountDecision(ready({ status: 'near', warnings: [{ code: 'FLIP_REHAB_ZERO', message: 'Rehab cost is 0.', fields: [] }] }))
    expect(w.text()).toContain('Rehab cost is 0')
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBe('true')
    await w.get('input[name=FLIP_REHAB_ZERO]').setValue(true)
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBeUndefined()
  })
})
