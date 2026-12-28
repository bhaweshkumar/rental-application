import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, getDecisionReadiness, type DecisionReadiness, type EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import DecisionStep from '../steps/DecisionStep.vue'
import MultifamilyAnalysisStep from '../steps/MultifamilyAnalysisStep.vue'
import UnitMixStep from '../steps/UnitMixStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
  getDecisionReadiness: vi.fn<typeof import('@/api/client').getDecisionReadiness>(),
}))
import { updateEvaluation } from '@/api/client'
const update = vi.mocked(updateEvaluation)
const readinessMock = vi.mocked(getDecisionReadiness)

// Server results for the spec worked example (captured from backend/tests/test_evaluation_multifamily_api.py).
const WORKED = {
  engine_version: '2026.12.11', complete: true, missing_fields: [], missing_fields_by_step: { property: [], financing: [], multifamily: [] },
  criteria: { monthly_cash_flow_target: { value: 300, is_default: true }, dscr_target: { value: 1.2, is_default: true } },
  criteria_results: [
    { criterion: 'monthly_cash_flow_target', target: 300, status: 'pass', reason: 'Monthly cash flow meets the $300 target.' },
    { criterion: 'dscr_target', target: 1.2, status: 'pass', reason: 'Cash purchase: there is no debt service, so DSCR does not apply.' },
  ],
  unit_count: 4, gross_potential_rent: 60000, vacancy_loss: 3000, other_income: 2400, effective_gross_income: 59400, operating_expenses: 23760,
  expense_ratio_pct: 40, noi: 35640, annual_debt_service: 0, annual_cash_flow: 35640, monthly_cash_flow: 2970, total_cash_needed: 510000,
  cash_on_cash_pct: 6.99, cap_rate_pct: 7.13, dscr: null, grm: 8.33, price_per_unit: 125000, noi_per_unit: 8910, avg_rent_per_unit: 1250,
  break_even_occupancy_pct: 38.08,
  by_unit_type: [
    { label: '1BR', count: 2, monthly_rent: 1100, annual_gross: 26400, vacancy_pct: 5, vacancy_loss: 1320, effective_rent: 25080 },
    { label: null, count: 2, monthly_rent: 1400, annual_gross: 33600, vacancy_pct: 5, vacancy_loss: 1680, effective_rent: 31920 },
  ],
  verdict: { status: 'meets_criteria', reasons: ['Monthly cash flow and DSCR meet the criteria.'] },
  warnings: [{ code: 'MF_VACANCY_HIGH', message: 'Vacancy is above 30 percent.' }],
}
const UNKNOWN = {
  ...WORKED, complete: false, missing_fields: ['units[0].monthly_rent', 'vacancy_pct'], missing_fields_by_step: { property: [], financing: [], multifamily: ['units[0].monthly_rent', 'vacancy_pct'] },
  unit_count: 4, gross_potential_rent: null, vacancy_loss: null, effective_gross_income: null, operating_expenses: null, expense_ratio_pct: null, noi: null,
  annual_cash_flow: null, monthly_cash_flow: null, cash_on_cash_pct: null, cap_rate_pct: null, grm: null, noi_per_unit: null, avg_rent_per_unit: null,
  break_even_occupancy_pct: null, verdict: { status: 'incomplete', reasons: ['Missing'] }, warnings: [],
}

const detail = (over: { inputs?: Record<string, unknown>; results?: Record<string, unknown> } = {}): EvaluationDetail => ({
  id: 'e1', name: 'Elm', current_step: 'multifamily', revision: 1, strategy: 'multifamily',
  inputs: { multifamily: {}, multifamily_criteria: {}, financing: { purchase_mode: 'cash' }, ...over.inputs },
  results: over.results ?? {},
})

async function mountStep(component: object, d: EvaluationDetail) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:x(.*)*', component: { template: '<i />' } }, { path: '/d/:id/:step', name: 'deal-step', component: { template: '<i />' } }] })
  useEvaluationStore().load(d)
  const w = mount(component, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return w
}
type W = Awaited<ReturnType<typeof mountStep>>
const type = async (w: W, sel: string, v: string) => {
  await w.get(sel).setValue(v)
  await w.get(sel).trigger('blur')
  await flushPromises()
}
const UNITS = [{ label: '1BR', count: 2, monthly_rent: 1100, vacancy_pct: null }, { label: '2BR', count: 2, monthly_rent: 1400, vacancy_pct: null }]

beforeEach(() => {
  setActivePinia(createPinia())
  update.mockReset().mockImplementation(async (_id, body) => ({ ...detail(), revision: body.expected_revision + 1 }))
})

describe('Unit mix step (REQ-1908)', () => {
  it('shows the sections, a real table and labeled criteria defaults', async () => {
    const w = await mountStep(UnitMixStep, detail({ inputs: { multifamily: { units: UNITS } } }))
    expect(w.findAll('tbody tr')).toHaveLength(2)
    expect(w.find('caption').exists()).toBe(true)
    expect(w.get('#mf-units-1-count').attributes('aria-label')).toBe('Unit type 2 Number of units')
    for (const t of ['Unit mix', 'Other income and vacancy', 'Operating expenses', 'Criteria']) expect(w.text()).toContain(t)
    const crit = w.get('[data-testid=mf-criteria]').text()
    expect(crit).toContain('Default (assumption, REQ-1905): $300 per month (not yet confirmed)')
    expect(crit).toContain('Default (assumption, REQ-1905): 1.20 (financed purchases only)')
  })

  it('adds a row locally, saves it once count and rent are valid, and focuses by keyboard-reachable buttons', async () => {
    const w = await mountStep(UnitMixStep, detail())
    expect(w.findAll('tbody tr')).toHaveLength(0)
    await w.get('[data-testid=mf-add-row]').trigger('click')
    expect(w.findAll('tbody tr')).toHaveLength(1)
    await type(w, '#mf-units-0-count', '3')
    expect(update).not.toHaveBeenCalled() // rent still blank: stays local
    await type(w, '#mf-units-0-monthly_rent', '900')
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { multifamily: { units: [{ label: null, count: 3, monthly_rent: 900, vacancy_pct: null }] } } }))
    expect(w.get('[data-testid=mf-add-row]').element.tagName).toBe('BUTTON')
  })

  it('removes a row with a row-scoped name and saves the shorter list; the last removal clears units', async () => {
    update.mockImplementation(async (_id, body) => detail({ inputs: { multifamily: (body.inputs as { multifamily: object }).multifamily } })) // echo what was saved
    const w = await mountStep(UnitMixStep, detail({ inputs: { multifamily: { units: UNITS } } }))
    const rm = w.get('button[aria-label="Remove unit type 1"]')
    await rm.trigger('click')
    await useEvaluationStore().flush()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { multifamily: { units: [{ label: '2BR', count: 2, monthly_rent: 1400, vacancy_pct: null }] } } }))
    await w.get('button[aria-label="Remove unit type 1"]').trigger('click')
    await useEvaluationStore().flush()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { multifamily: { units: null } } }))
  })

  it('shows the flat vacancy as the placeholder of a blank row vacancy, and an explicit 0 is saved', async () => {
    const w = await mountStep(UnitMixStep, detail({ inputs: { multifamily: { units: UNITS, vacancy_pct: 5 } } }))
    expect(w.get('#mf-units-0-vacancy_pct').attributes('placeholder')).toBe('5')
    await type(w, '#mf-units-0-vacancy_pct', '0')
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { multifamily: { units: [{ label: '1BR', count: 2, monthly_rent: 1100, vacancy_pct: 0 }, UNITS[1]] } } }))
  })

  it('blocks an invalid cell locally with an error linked to that cell', async () => {
    const w = await mountStep(UnitMixStep, detail({ inputs: { multifamily: { units: UNITS } } }))
    await type(w, '#mf-units-0-count', '1.5')
    expect(w.get('#mf-units-0-count-err').text()).toContain('whole number')
    expect(w.get('#mf-units-0-count').attributes('aria-describedby')).toContain('mf-units-0-count-err')
    await type(w, '#mf-units-1-vacancy_pct', '101')
    expect(w.get('#mf-units-1-vacancy_pct-err').text()).toContain('0 to 100')
    expect(update).not.toHaveBeenCalled()
  })

  it('shows a server error on the right cell only (units[1].count)', async () => {
    const w = await mountStep(UnitMixStep, detail({ inputs: { multifamily: { units: UNITS } } }))
    update.mockRejectedValueOnce(new ApiError(422, 'VALIDATION_ERROR', 'invalid', [{ field: 'body → inputs → multifamily → units → 1 → count', message: 'Input should be less than or equal to 500', type: 'x' }]))
    await type(w, '#mf-units-1-count', '9')
    expect(w.get('#mf-units-1-count-err').text()).toContain('less than or equal to 500')
    expect(w.get('#mf-units-1-count').attributes('aria-invalid')).toBe('true')
    expect(w.find('#mf-units-0-count-err').exists()).toBe(false)
    expect(w.find('#mf-units-1-monthly_rent-err').exists()).toBe(false)
  })

  it('the footer door count is the server value, not a browser sum', async () => {
    const w = await mountStep(UnitMixStep, detail({ inputs: { multifamily: { units: UNITS } }, results: { unit_count: 99 } }))
    expect(w.get('[data-testid=mf-door-count]').text()).toBe('99')
    const none = await mountStep(UnitMixStep, detail({ inputs: { multifamily: { units: UNITS } } }))
    expect(none.get('[data-testid=mf-door-count]').text()).toBe('Unknown')
  })

  it('the expense method toggle shows one input at a time and saves the method', async () => {
    const w = await mountStep(UnitMixStep, detail())
    expect(w.find('#f-multifamily-expense_ratio_pct').exists()).toBe(false)
    expect(w.find('#f-multifamily-monthly_operating_expenses').exists()).toBe(false)
    await w.get('input[name=mf-method][value=total]').setValue(true)
    await useEvaluationStore().flush()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { multifamily: { expense_method: 'total' } } }))
    useEvaluationStore().load(detail({ inputs: { multifamily: { expense_method: 'ratio' } } }))
    await flushPromises()
    expect(w.find('#f-multifamily-expense_ratio_pct').exists()).toBe(true)
    expect(w.find('#f-multifamily-monthly_operating_expenses').exists()).toBe(false)
  })

  it('every control is a native, keyboard-reachable element', async () => {
    const w = await mountStep(UnitMixStep, detail({ inputs: { multifamily: { units: UNITS } } }))
    expect(w.findAll('table input, table button').every((e) => e.attributes('tabindex') === undefined)).toBe(true)
    expect(w.findAll('table button').map((b) => b.text())).toEqual(['Remove', 'Remove'])
  })
})

describe('Multifamily analysis (REQ-1909)', () => {
  it('shows ten tiles from the server figures, the by-type table and the breakdown; DSCR is not applicable for cash', async () => {
    const w = await mountStep(MultifamilyAnalysisStep, detail({ results: WORKED }))
    const v = (id: string) => w.get(`[data-testid=value-${id}]`).text()
    expect(v('mf_monthly_cash_flow')).toBe('$2,970.00')
    expect(v('mf_noi')).toBe('$35,640.00')
    expect(v('mf_cap_rate')).toBe('7.13%')
    expect(v('mf_cash_on_cash')).toBe('6.99%')
    expect(v('mf_dscr')).toBe('Not applicable')
    expect(v('mf_break_even')).toBe('38.08%')
    expect(v('mf_price_per_unit')).toBe('$125,000.00')
    expect(v('mf_noi_per_unit')).toBe('$8,910.00')
    expect(v('mf_grm')).toBe('8.33x')
    expect(v('mf_expense_ratio')).toBe('40.00%')
    expect(w.findAll('[data-testid^=metric-]')).toHaveLength(10)
    const rows = w.findAll('[data-testid=multifamily-by-type] tbody tr')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.text()).toContain('1BR')
    expect(rows[1]!.text()).toContain('Unit type 2')
    expect(w.get('[data-testid=cost-effective_gross_income]').text()).toBe('$59,400.00')
    expect(w.get('[data-testid=verdict-status]').text()).toContain('Meets criteria')
    expect(w.get('[data-testid=multifamily-warnings]').text()).toContain('Vacancy is above 30%')
    expect(w.get('[data-testid=multifamily-criteria-results]').text()).toContain('Default (assumption, REQ-1905)')
    expect(w.get('[data-testid=disclaimer]').text()).toContain('estimates for decision support')
    expect(w.text()).not.toMatch(/Refinance|Depreciation|Profit First|Projection/)
  })

  it('a financed purchase shows the DSCR ratio and a formula popover shows the formula', async () => {
    const w = await mountStep(MultifamilyAnalysisStep, detail({ inputs: { financing: { purchase_mode: 'financed' } }, results: { ...WORKED, dscr: 1.78 } }))
    expect(w.get('[data-testid=value-mf_dscr]').text()).toBe('1.78x')
    await w.get('[data-testid=math-button-mf_break_even]').trigger('click')
    expect(w.get('[data-testid=math-mf_break_even]').text()).toContain('gross potential rent plus other income')
  })

  it('a missing input reads Unknown for the dependent tiles and names the row field', async () => {
    const w = await mountStep(MultifamilyAnalysisStep, detail({ results: UNKNOWN }))
    for (const id of ['mf_monthly_cash_flow', 'mf_noi', 'mf_cap_rate', 'mf_cash_on_cash', 'mf_break_even', 'mf_grm', 'mf_noi_per_unit']) expect(w.get(`[data-testid=value-${id}]`).text()).toBe('Unknown')
    expect(w.get('[data-testid=metric-mf_noi]').text()).toContain('Unit type 1 rent (Unit mix)')
    expect(w.get('[data-testid=cost-noi]').text()).toBe('Unknown')
    expect(w.find('[data-testid=incomplete]').exists()).toBe(true)
  })
})

describe('Multifamily decision readiness (REQ-1909)', () => {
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

  it('lists missing fields under the Unit mix label and blocks Pursue', async () => {
    const w = await mountDecision(ready({ missing_fields: ['units'], missing_fields_by_step: { property: [], financing: [], multifamily: ['units'] } }))
    const t = w.get('#missing-h').element.parentElement!.textContent!
    expect(t).toContain('Unit mix')
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBe('true')
    expect(w.get('[data-testid=decide-investigate_further]').attributes('aria-disabled')).toBeUndefined()
  })

  it('allows Pursue once the Multifamily warning is acknowledged', async () => {
    const w = await mountDecision(ready({ status: 'meets_criteria', warnings: [{ code: 'MF_VACANCY_ZERO', message: 'x', fields: [] }] }))
    expect(w.text()).toContain('Vacancy is 0%')
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBe('true')
    await w.get('input[name=MF_VACANCY_ZERO]').setValue(true)
    expect(w.get('[data-testid=decide-pursue]').attributes('aria-disabled')).toBeUndefined()
  })
})
