import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, getDecisionReadiness, type DecisionReadiness, type EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import DecisionStep from '../steps/DecisionStep.vue'
import PropertyStep from '../steps/PropertyStep.vue'
import ValueAddStep from '../steps/ValueAddStep.vue'
import WholesaleAnalysisStep from '../steps/WholesaleAnalysisStep.vue'
import WholesalePlanStep from '../steps/WholesalePlanStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
  getDecisionReadiness: vi.fn<typeof import('@/api/client').getDecisionReadiness>(),
}))
import { updateEvaluation } from '@/api/client'
const update = vi.mocked(updateEvaluation)
const readinessMock = vi.mocked(getDecisionReadiness)

// Server results for the spec worked example (captured from backend/tests/test_evaluation_wholesale_api.py).
const WORKED = {
  engine_version: '2026.12.12', complete: true, missing_fields: [], missing_fields_by_step: { property: [], wholesale: [] },
  criteria: { investor_target_pct: { value: 70, is_default: true }, min_net_profit: { value: 10000, is_default: true } },
  criteria_results: [
    { criterion: 'min_net_profit', target: 10000, status: 'pass', reason: 'Net wholesale profit meets the $10,000 minimum.' },
    { criterion: 'spread_covers_fee', target: 12000, status: 'pass', reason: 'The spread covers the assignment fee.' },
  ],
  costs: { assignment_fee: 12000, marketing: 500, closing: 1000, total: 1500 },
  end_buyer_max_price: 170000, max_contract_price: 158000, end_buyer_price: 162000, spread: 20000, fee_achievable: true,
  net_wholesale_profit: 10500, end_buyer_profit_estimate: 98000,
  verdict: { status: 'meets_criteria', reasons: ['Net wholesale profit and the spread meet the criteria.'] },
  warnings: [{ code: 'WHOLESALE_COSTS_ZERO', message: 'Marketing or closing costs are 0.' }],
}
const UNKNOWN = {
  ...WORKED, complete: false, missing_fields: ['arv'], missing_fields_by_step: { property: [], wholesale: ['arv'] },
  end_buyer_max_price: null, max_contract_price: null, spread: null, fee_achievable: null, end_buyer_profit_estimate: null,
  verdict: { status: 'incomplete', reasons: ['Missing or invalid inputs: arv'] }, warnings: [],
}

const detail = (over: { inputs?: Record<string, unknown>; results?: Record<string, unknown>; strategy?: string } = {}): EvaluationDetail => ({
  id: 'e1', name: 'Elm', current_step: 'wholesale', revision: 1, strategy: over.strategy ?? 'wholesale',
  inputs: { wholesale: {}, wholesale_criteria: {}, value_add: {}, ...over.inputs },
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
  update.mockReset().mockImplementation(async (_id, body) => ({ ...detail(), revision: body.expected_revision + 1 }))
})

describe('Wholesale plan step (REQ-1008)', () => {
  it('shows ARV, repairs, fee, marketing and closing plus both criteria, with defaults labeled', async () => {
    const w = await mountStep(WholesalePlanStep, detail())
    expect(w.find('#f-value_add-arv').exists()).toBe(true)
    for (const id of ['repair_estimate', 'assignment_fee', 'marketing_cost', 'closing_costs']) expect(w.find(`#f-wholesale-${id}`).exists()).toBe(true)
    for (const id of ['investor_target_pct', 'min_net_profit']) expect(w.find(`#f-wholesale_criteria-${id}`).exists()).toBe(true)
    const crit = w.get('[data-testid=wholesale-criteria]').text()
    expect(crit).toContain('Default (assumption, REQ-1005): 70% of ARV minus repairs (not yet confirmed)')
    expect(crit).toContain('Default (assumption, REQ-1005): $10,000')
  })

  it('shows unknown values empty and saves a typed value, including an explicit 0, to its group', async () => {
    const w = await mountStep(WholesalePlanStep, detail())
    expect((w.get('#f-wholesale-assignment_fee').element as HTMLInputElement).value).toBe('')
    await w.get('#f-wholesale-assignment_fee').setValue('12000')
    await w.get('#f-wholesale-assignment_fee').trigger('blur')
    await flushPromises()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { wholesale: { assignment_fee: 12000 } } }))
    await w.get('#f-wholesale_criteria-min_net_profit').setValue('0')
    await w.get('#f-wholesale_criteria-min_net_profit').trigger('blur')
    await flushPromises()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { wholesale_criteria: { min_net_profit: 0 } } }))
  })

  it('ARV is the shared value_add.arv: it shows the Flip value and writes back to the same group', async () => {
    const w = await mountStep(WholesalePlanStep, detail({ inputs: { value_add: { arv: 330000 } } }))
    expect((w.get('#f-value_add-arv').element as HTMLInputElement).value).toBe('330000')
    await w.get('#f-value_add-arv').setValue('300000')
    await w.get('#f-value_add-arv').trigger('blur')
    await flushPromises()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { value_add: { arv: 300000 } } }))
    // the Flip Rehab and ARV step reads the same stored value
    const flip = await mountStep(ValueAddStep, detail({ strategy: 'flip', inputs: { value_add: { arv: 300000 } } }))
    expect((flip.get('#f-value_add-arv').element as HTMLInputElement).value).toBe('300000')
  })

  it('shows a server error against the right field only', async () => {
    const w = await mountStep(WholesalePlanStep, detail())
    update.mockRejectedValueOnce(new ApiError(422, 'VALIDATION_ERROR', 'invalid', [{ field: 'body → inputs → wholesale → marketing_cost', message: 'Input should be greater than or equal to 0', type: 'x' }]))
    await w.get('#f-wholesale-marketing_cost').setValue('5')
    await w.get('#f-wholesale-marketing_cost').trigger('blur')
    await flushPromises()
    expect(w.get('#f-wholesale-marketing_cost-err').text()).toContain('greater than or equal to 0')
    expect(w.find('#f-wholesale-closing_costs-err').exists()).toBe(false)
  })

  it('blocks a criterion out of range locally and links the error to the field', async () => {
    const w = await mountStep(WholesalePlanStep, detail())
    await w.get('#f-wholesale_criteria-investor_target_pct').setValue('101')
    await w.get('#f-wholesale_criteria-investor_target_pct').trigger('blur')
    expect(w.find('#f-wholesale_criteria-investor_target_pct-err').exists()).toBe(true)
    expect(w.get('#f-wholesale_criteria-investor_target_pct').attributes('aria-describedby')).toContain('f-wholesale_criteria-investor_target_pct-err')
  })

  it('the suggested default is a keyboard-reachable button that confirms the value', async () => {
    const w = await mountStep(WholesalePlanStep, detail())
    const btn = w.get('[data-testid=use-suggested-min_net_profit]')
    expect(btn.element.tagName).toBe('BUTTON')
    expect(btn.attributes('type')).toBe('button')
    await btn.trigger('click')
    await useEvaluationStore().flush()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { wholesale_criteria: { min_net_profit: 10000 } } }))
  })
})

describe('Wholesale analysis (REQ-1009)', () => {
  it('shows five tiles, the verdict and the breakdown from the server figures', async () => {
    const w = await mountStep(WholesaleAnalysisStep, detail({ results: WORKED }))
    const v = (id: string) => w.get(`[data-testid=value-${id}]`).text()
    expect(v('wh_assignment_fee')).toBe('$12,000.00')
    expect(v('wh_end_buyer_mao')).toBe('$170,000.00')
    expect(v('wh_spread')).toBe('$20,000.00')
    expect(v('wh_net_profit')).toBe('$10,500.00')
    expect(v('wh_end_buyer_profit')).toBe('$98,000.00')
    expect(w.findAll('[data-testid^=metric-]')).toHaveLength(5)
    expect(w.get('[data-testid=cost-total]').text()).toBe('$1,500.00')
    expect(w.get('[data-testid=cost-max_contract_price]').text()).toBe('$158,000.00')
    expect(w.get('[data-testid=cost-end_buyer_price]').text()).toBe('$162,000.00')
    expect(w.get('[data-testid=verdict-status]').text()).toContain('Meets criteria')
    expect(w.get('[data-testid=verdict-status] .chip').classes()).toContain('chip-success')
    expect(w.get('[data-testid=wholesale-warnings]').text()).toContain('Marketing or closing costs are 0')
    expect(w.get('[data-testid=wholesale-criteria-results]').text()).toContain('Default (assumption, REQ-1005)')
    expect(w.get('[data-testid=disclaimer]').text()).toContain('estimates for decision support')
    expect(w.text()).not.toMatch(/Refinance|Depreciation|Profit First|Projection|Financing/)
  })

  it('a formula popover shows the spec formula text', async () => {
    const w = await mountStep(WholesaleAnalysisStep, detail({ results: WORKED }))
    await w.get('[data-testid=math-button-wh_net_profit]').trigger('click')
    expect(w.get('[data-testid=math-wh_net_profit]').text()).toContain('Assignment fee minus marketing cost minus closing costs')
  })

  it('a missing input reads Unknown for the dependent tiles and names the missing field', async () => {
    const w = await mountStep(WholesaleAnalysisStep, detail({ results: UNKNOWN }))
    for (const id of ['wh_end_buyer_mao', 'wh_spread', 'wh_end_buyer_profit']) expect(w.get(`[data-testid=value-${id}]`).text()).toBe('Unknown')
    expect(w.get('[data-testid=value-wh_net_profit]').text()).toBe('$10,500.00')
    expect(w.get('[data-testid=cost-max_contract_price]').text()).toBe('Unknown')
    expect(w.get('[data-testid=metric-wh_end_buyer_mao]').text()).toContain('After-repair value (ARV)')
    expect(w.find('[data-testid=incomplete]').exists()).toBe(true)
  })
})

describe('Wholesale decision readiness (REQ-1009)', () => {
  const ready = (over: Partial<DecisionReadiness>): DecisionReadiness => ({
    revision: 1, status: 'incomplete', reasons: [], missing_fields: [], missing_fields_by_step: {}, warnings: [], decisions: {}, latest_decision: null, ...over,
  })
  async function mountDecision(r: DecisionReadiness) {
    readinessMock.mockResolvedValue(r)
    useEvaluationStore().load(detail())
    const w = mount(DecisionStep, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
    await flushPromises()
    return w
  }

  it('lists the Wholesale missing fields under Wholesale step labels and blocks Pursue', async () => {
    const w = await mountDecision(ready({ missing_fields: ['assignment_fee', 'purchase_price'], missing_fields_by_step: { property: ['purchase_price'], wholesale: ['assignment_fee'] } }))
    const t = w.get('#missing-h').element.parentElement!.textContent!
    expect(t).toContain('Wholesale plan')
    expect(t).toContain('Assignment fee')
    expect(t).toContain('Property')
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBe('true')
    expect(w.get('[data-testid=decide-investigate_further]').attributes('aria-disabled')).toBeUndefined()
  })

  it('allows Pursue once the Wholesale warning is acknowledged', async () => {
    const w = await mountDecision(ready({ status: 'meets_criteria', warnings: [{ code: 'WHOLESALE_REPAIRS_ZERO', message: 'Repair estimate is 0.', fields: [] }] }))
    expect(w.text()).toContain('Repair estimate is 0')
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBe('true')
    await w.get('input[name=WHOLESALE_REPAIRS_ZERO]').setValue(true)
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBeUndefined()
  })
})

describe('Wholesale verdict tone and Property step', () => {
  it.each([['meets_criteria', 'chip-success'], ['misses_criteria', 'chip-danger'], ['incomplete', 'chip-warning']])('%s uses %s', async (status, cls) => {
    const w = await mountStep(WholesaleAnalysisStep, detail({ results: { ...WORKED, verdict: { status, reasons: [] } } }))
    expect(w.get('[data-testid=verdict-status] .chip').classes()).toContain(cls)
  })

  it('Property step shows Contract price and no rent-ready repairs for Wholesale only', async () => {
    const w = await mountStep(PropertyStep, detail())
    expect(w.find('#f-top-purchase_price').exists()).toBe(true)
    expect(w.get('label[for=f-top-purchase_price]').text()).toContain('Contract price')
    expect(w.find('#f-top-rent_ready_repairs').exists()).toBe(false)
    for (const strategy of ['ltr', 'flip']) {
      const o = await mountStep(PropertyStep, detail({ strategy }))
      expect(o.get('label[for=f-top-purchase_price]').text()).toContain('Purchase price')
      expect(o.find('#f-top-rent_ready_repairs').exists()).toBe(true)
    }
  })
})
