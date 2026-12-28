import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, getDecisionReadiness, type DecisionReadiness, type EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import DecisionStep from '../steps/DecisionStep.vue'
import StrAnalysisStep from '../steps/StrAnalysisStep.vue'
import StrPlanStep from '../steps/StrPlanStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
  getDecisionReadiness: vi.fn<typeof import('@/api/client').getDecisionReadiness>(),
}))
import { updateEvaluation } from '@/api/client'
const update = vi.mocked(updateEvaluation)
const readinessMock = vi.mocked(getDecisionReadiness)

// Server results for the spec worked example (captured from backend/tests/test_evaluation_str_api.py).
const WORKED = {
  engine_version: '2026.12.12', complete: true, missing_fields: [], missing_fields_by_step: { property: [], financing: [], str: [] },
  criteria: { monthly_cash_flow_target: { value: 300, is_default: true }, dscr_target: { value: 1.2, is_default: true } },
  criteria_results: [
    { criterion: 'monthly_cash_flow_target', target: 300, status: 'pass', reason: 'Monthly cash flow meets the $300 target.' },
    { criterion: 'dscr_target', target: 1.2, status: 'pass', reason: 'Cash purchase: there is no debt service, so DSCR does not apply.' },
  ],
  revenue: 47450, costs: { platform_fees: 1423.5, management: 9490, str_tax: 3796, cleaning: 6326.67, supplies: 1800, utilities: 3600, insurance: 2400, property_taxes: 4200, hoa: 0, software: 480, other_fixed: 0, fixed_total: 12480, operating_expenses: 33516.17 },
  noi: 13933.83, annual_debt_service: 0, annual_cash_flow: 13933.83, monthly_cash_flow: 1161.15, total_cash_needed: 334000,
  cash_on_cash_pct: 4.17, cap_rate_pct: 4.64, dscr: null, break_even_occupancy_pct: 30.71, nights_booked: 237.25, turnovers: 79.0833,
  verdict: { status: 'meets_criteria', reasons: ['Monthly cash flow and DSCR meet the criteria.'] },
  warnings: [{ code: 'STR_COSTS_ZERO', message: 'Platform fee, management, cleaning, supplies or utilities are 0.' }],
}
const UNKNOWN = {
  ...WORKED, complete: false, missing_fields: ['adr', 'occupancy_pct'], missing_fields_by_step: { property: [], financing: [], str: ['adr', 'occupancy_pct'] },
  revenue: null, noi: null, annual_cash_flow: null, monthly_cash_flow: null, cash_on_cash_pct: null, cap_rate_pct: null, break_even_occupancy_pct: null,
  costs: { ...WORKED.costs, platform_fees: null, operating_expenses: null },
  verdict: { status: 'incomplete', reasons: ['Missing or invalid inputs: adr, occupancy_pct'] }, warnings: [],
}

const detail = (over: { inputs?: Record<string, unknown>; results?: Record<string, unknown>; strategy?: string } = {}): EvaluationDetail => ({
  id: 'e1', name: 'Elm', current_step: 'str', revision: 1, strategy: over.strategy ?? 'str',
  inputs: { str: {}, str_criteria: {}, financing: { purchase_mode: 'cash' }, ...over.inputs },
  results: over.results ?? {},
})

async function mountStep(component: object, d: EvaluationDetail) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:x(.*)*', component: { template: '<i />' } }, { path: '/d/:id/:step', name: 'deal-step', component: { template: '<i />' } }] })
  useEvaluationStore().load(d)
  const w = mount(component, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return w
}
const type = async (w: Awaited<ReturnType<typeof mountStep>>, sel: string, v: string) => {
  await w.get(sel).setValue(v)
  await w.get(sel).trigger('blur')
  await flushPromises()
}

beforeEach(() => {
  setActivePinia(createPinia())
  update.mockReset().mockImplementation(async (_id, body) => ({ ...detail(), revision: body.expected_revision + 1 }))
})

describe('STR plan step (REQ-1208)', () => {
  it('shows every STR input and both criteria, with defaults labeled', async () => {
    const w = await mountStep(StrPlanStep, detail())
    for (const k of ['adr', 'occupancy_pct', 'avg_stay_nights', 'cleaning_cost_per_turn', 'platform_fee_pct', 'management_pct', 'str_tax_pct', 'monthly_supplies', 'monthly_utilities', 'monthly_insurance', 'monthly_property_taxes', 'monthly_hoa', 'monthly_software', 'monthly_other_fixed', 'furnishing_cost'])
      expect([k, w.find(`#f-str-${k}`).exists()]).toEqual([k, true])
    for (const k of ['monthly_cash_flow_target', 'dscr_target']) expect(w.find(`#f-str_criteria-${k}`).exists()).toBe(true)
    const crit = w.get('[data-testid=str-criteria]').text()
    expect(crit).toContain('Default (assumption, REQ-1205): $300 per month (not yet confirmed)')
    expect(crit).toContain('Default (assumption, REQ-1205): 1.20 (financed purchases only)')
    expect(w.text()).toContain('Revenue')
    expect(w.text()).toContain('Monthly operating costs')
    expect(w.text()).toContain('Setup')
  })

  it('shows unknown empty and saves a typed value, including an explicit 0, to its group', async () => {
    const w = await mountStep(StrPlanStep, detail())
    expect((w.get('#f-str-adr').element as HTMLInputElement).value).toBe('')
    await type(w, '#f-str-adr', '200')
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { str: { adr: 200 } } }))
    await type(w, '#f-str-monthly_hoa', '0')
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { str: { monthly_hoa: 0 } } }))
    await type(w, '#f-str_criteria-dscr_target', '0')
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { str_criteria: { dscr_target: 0 } } }))
  })

  it('shows a server error against the right field only', async () => {
    const w = await mountStep(StrPlanStep, detail())
    update.mockRejectedValueOnce(new ApiError(422, 'VALIDATION_ERROR', 'invalid', [{ field: 'body → inputs → str → management_pct', message: 'Input should be less than or equal to 100', type: 'x' }]))
    await type(w, '#f-str-management_pct', '20')
    expect(w.get('#f-str-management_pct-err').text()).toContain('less than or equal to 100')
    expect(w.find('#f-str-platform_fee_pct-err').exists()).toBe(false)
  })

  it('blocks an out-of-range value locally and links the error to the field', async () => {
    const w = await mountStep(StrPlanStep, detail())
    await type(w, '#f-str-occupancy_pct', '101')
    expect(w.get('#f-str-occupancy_pct').attributes('aria-describedby')).toContain('f-str-occupancy_pct-err')
    expect(update).not.toHaveBeenCalled()
  })

  it('the 12-month table is a real table with labeled, keyboard-reachable cells, and starts collapsed', async () => {
    const w = await mountStep(StrPlanStep, detail())
    const toggle = w.get('[data-testid=str-months-toggle]')
    expect(toggle.element.tagName).toBe('BUTTON')
    expect(toggle.attributes('aria-expanded')).toBe('false')
    expect(w.get('[data-testid=str-months]').isVisible()).toBe(false)
    await toggle.trigger('click')
    expect(toggle.attributes('aria-expanded')).toBe('true')
    expect(w.get('[data-testid=str-months]').isVisible()).toBe(true)
    expect(w.findAll('#str-months tbody tr')).toHaveLength(12)
    expect(w.findAll('#str-months tbody th[scope=row]').map((h) => h.text())[0]).toBe('January')
    expect(w.get('#f-str-occupancy_by_month-6').attributes('aria-label')).toBe('July Occupancy (percent)')
    expect(w.findAll('#str-months input').every((i) => i.attributes('tabindex') === undefined)).toBe(true)
    expect(w.find('#str-months caption').exists()).toBe(true)
  })

  it('a blank month shows the flat value as placeholder; a typed month saves the whole list with nulls', async () => {
    const w = await mountStep(StrPlanStep, detail({ inputs: { str: { adr: 200, occupancy_pct: 65 } } }))
    expect(w.get('#f-str-occupancy_by_month-0').attributes('placeholder')).toBe('65')
    expect(w.get('#f-str-adr_by_month-3').attributes('placeholder')).toBe('200')
    await type(w, '#f-str-occupancy_by_month-6', '95')
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { str: { occupancy_by_month: [null, null, null, null, null, null, 95, null, null, null, null, null] } } }))
  })

  it('opens when months are stored and clears the list when every month is blanked', async () => {
    const months = [null, null, 50, ...Array(9).fill(null)]
    const w = await mountStep(StrPlanStep, detail({ inputs: { str: { occupancy_by_month: months } } }))
    expect(w.get('[data-testid=str-months]').isVisible()).toBe(true)
    expect((w.get('#f-str-occupancy_by_month-2').element as HTMLInputElement).value).toBe('50')
    await type(w, '#f-str-occupancy_by_month-2', '')
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { str: { occupancy_by_month: null } } }))
  })

  it('a server error on a month cell appears on that cell only', async () => {
    const w = await mountStep(StrPlanStep, detail())
    update.mockRejectedValueOnce(new ApiError(422, 'VALIDATION_ERROR', 'invalid', [{ field: 'body → inputs → str → adr_by_month → 4', message: 'Input should be greater than or equal to 0', type: 'x' }]))
    await type(w, '#f-str-adr_by_month-4', '10')
    expect(w.get('#f-str-adr_by_month-4-err').text()).toContain('greater than or equal to 0')
    expect(w.get('#f-str-adr_by_month-4').attributes('aria-invalid')).toBe('true')
    expect(w.find('#f-str-adr_by_month-5-err').exists()).toBe(false)
    expect(w.find('#f-str-occupancy_by_month-4-err').exists()).toBe(false)
  })

  it('a month out of range is blocked locally with an error on that cell', async () => {
    const w = await mountStep(StrPlanStep, detail())
    await type(w, '#f-str-occupancy_by_month-1', '120')
    expect(w.get('#f-str-occupancy_by_month-1-err').text()).toContain('0 to 100')
    expect(update).not.toHaveBeenCalled()
  })

  it('the suggested default is a keyboard-reachable button that confirms the value', async () => {
    const w = await mountStep(StrPlanStep, detail())
    const btn = w.get('[data-testid=use-suggested-monthly_cash_flow_target]')
    expect(btn.element.tagName).toBe('BUTTON')
    await btn.trigger('click')
    await useEvaluationStore().flush()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { str_criteria: { monthly_cash_flow_target: 300 } } }))
  })
})

describe('STR analysis (REQ-1209)', () => {
  it('shows six tiles, the verdict and the breakdown from the server figures; DSCR is not applicable for cash', async () => {
    const w = await mountStep(StrAnalysisStep, detail({ results: WORKED }))
    const v = (id: string) => w.get(`[data-testid=value-${id}]`).text()
    expect(v('str_monthly_cash_flow')).toBe('$1,161.15')
    expect(v('str_revenue')).toBe('$47,450.00')
    expect(v('str_break_even')).toBe('30.71%')
    expect(v('str_cash_on_cash')).toBe('4.17%')
    expect(v('str_cap_rate')).toBe('4.64%')
    expect(v('str_dscr')).toBe('Not applicable')
    expect(w.findAll('[data-testid^=metric-]')).toHaveLength(6)
    expect(w.get('[data-testid=cost-operating_expenses]').text()).toBe('$33,516.17')
    expect(w.get('[data-testid=cost-total_cash_needed]').text()).toBe('$334,000.00')
    expect(w.get('[data-testid=verdict-status]').text()).toContain('Meets criteria')
    expect(w.get('[data-testid=verdict-status] .chip').classes()).toContain('chip-success')
    expect(w.get('[data-testid=str-warnings]').text()).toContain('Platform fee, management, cleaning, supplies or utilities are 0')
    expect(w.get('[data-testid=str-criteria-results]').text()).toContain('Default (assumption, REQ-1205)')
    expect(w.get('[data-testid=disclaimer]').text()).toContain('estimates for decision support')
    expect(w.text()).not.toMatch(/Refinance|Depreciation|Profit First|Projection/)
  })

  it('a financed purchase shows the DSCR ratio', async () => {
    const w = await mountStep(StrAnalysisStep, detail({ inputs: { financing: { purchase_mode: 'financed' } }, results: { ...WORKED, dscr: 1.16 } }))
    expect(w.get('[data-testid=value-str_dscr]').text()).toBe('1.16x')
  })

  it('a formula popover shows the spec formula text', async () => {
    const w = await mountStep(StrAnalysisStep, detail({ results: WORKED }))
    await w.get('[data-testid=math-button-str_break_even]').trigger('click')
    expect(w.get('[data-testid=math-str_break_even]').text()).toContain('divided by 365')
  })

  it('a missing input reads Unknown for the dependent tiles and names the missing field', async () => {
    const w = await mountStep(StrAnalysisStep, detail({ results: UNKNOWN }))
    for (const id of ['str_monthly_cash_flow', 'str_revenue', 'str_break_even', 'str_cash_on_cash', 'str_cap_rate']) expect(w.get(`[data-testid=value-${id}]`).text()).toBe('Unknown')
    expect(w.get('[data-testid=cost-revenue]').text()).toBe('Unknown')
    expect(w.get('[data-testid=metric-str_revenue]').text()).toContain('Average daily rate (ADR)')
    expect(w.find('[data-testid=incomplete]').exists()).toBe(true)
  })

  it.each([['meets_criteria', 'chip-success'], ['misses_criteria', 'chip-danger'], ['incomplete', 'chip-warning']])('%s uses %s', async (status, cls) => {
    const w = await mountStep(StrAnalysisStep, detail({ results: { ...WORKED, verdict: { status, reasons: [] } } }))
    expect(w.get('[data-testid=verdict-status] .chip').classes()).toContain(cls)
  })
})

describe('STR decision readiness (REQ-1209)', () => {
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

  it('lists the STR missing fields under STR step labels and blocks Pursue', async () => {
    const w = await mountDecision(ready({ missing_fields: ['adr', 'purchase_price'], missing_fields_by_step: { property: ['purchase_price'], financing: [], str: ['adr'] } }))
    const t = w.get('#missing-h').element.parentElement!.textContent!
    expect(t).toContain('STR plan')
    expect(t).toContain('Average daily rate (ADR)')
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBe('true')
    expect(w.get('[data-testid=decide-investigate_further]').attributes('aria-disabled')).toBeUndefined()
  })

  it('allows Pursue once the STR warning is acknowledged', async () => {
    const w = await mountDecision(ready({ status: 'meets_criteria', warnings: [{ code: 'STR_REVENUE_ZERO', message: 'x', fields: [] }] }))
    expect(w.text()).toContain('Average daily rate or occupancy is 0')
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBe('true')
    await w.get('input[name=STR_REVENUE_ZERO]').setValue(true)
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBeUndefined()
  })
})

describe('loan_amount label (financed STR, not hard-money)', () => {
  const miss = { ...UNKNOWN, missing_fields: ['loan_amount'], missing_fields_by_step: { property: [], financing: ['loan_amount'], str: [] } }

  it('reads "Loan amount" in the Analysis missing links', async () => {
    const w = await mountStep(StrAnalysisStep, detail({ inputs: { financing: { purchase_mode: 'financed' } }, results: miss }))
    expect(w.get('[data-testid=metric-str_monthly_cash_flow]').text()).toContain('Loan amount (Financing)')
    expect(w.text()).not.toContain('Hard-money')
  })

  it('reads "Loan amount" on Decision', async () => {
    readinessMock.mockResolvedValue({ revision: 1, status: 'incomplete', reasons: [], missing_fields: ['loan_amount'], missing_fields_by_step: { financing: ['loan_amount'] }, warnings: [], decisions: {}, latest_decision: null } as DecisionReadiness)
    useEvaluationStore().load(detail())
    const w = mount(DecisionStep, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
    await flushPromises()
    const t = w.get('#missing-h').element.parentElement!.textContent!
    expect(t).toContain('Loan amount')
    expect(t).not.toContain('Hard-money')
  })
})
