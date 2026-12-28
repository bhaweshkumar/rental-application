import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import type { EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import ExpensesStep from '../steps/ExpensesStep.vue'
import FinancingStep from '../steps/FinancingStep.vue'
import IncomeStep from '../steps/IncomeStep.vue'
import PropertyStep from '../steps/PropertyStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
}))
import { updateEvaluation } from '@/api/client'
const update = vi.mocked(updateEvaluation)

const detail = (inputs: Record<string, unknown> = {}): EvaluationDetail => ({
  id: 'e1', name: 'Oak', current_step: 'financing', revision: 1, inputs, results: {},
})

let server: Record<string, unknown> = {}
async function mountStep(comp: object, inputs: Record<string, unknown> = {}) {
  const store = useEvaluationStore()
  server = structuredClone(inputs)
  store.load(detail(inputs))
  const w = mount(comp, { global: { plugins: [PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return { w, store }
}
const sent = () => update.mock.calls.map((c) => c[1].inputs).filter((i) => Object.keys(i).length)
const type = async (w: ReturnType<typeof mount>, id: string, v: string) => {
  const el = w.get(`#${id}`)
  await el.setValue(v)
  await el.trigger('blur')
  await flushPromises()
}

beforeEach(() => {
  setActivePinia(createPinia())
  update.mockReset().mockImplementation(async (_id, body) => {
    for (const [k, v] of Object.entries(body.inputs as Record<string, unknown>)) {
      server[k] = typeof v === 'object' && v !== null ? { ...(server[k] as object), ...v } : v
    }
    return { ...detail(structuredClone(server)), revision: body.expected_revision + 1 }
  })
})

describe('FinancingStep', () => {
  it('has no preselected purchase mode on a new evaluation', async () => {
    const { w } = await mountStep(FinancingStep)
    const radios = w.findAll('input[type=radio]')
    expect(radios.map((r) => (r.element as HTMLInputElement).value)).toEqual(['cash', 'financed'])
    expect(radios.every((r) => !(r.element as HTMLInputElement).checked)).toBe(true)
    expect(w.find('#f-financing-interest_rate_pct').exists()).toBe(false)
  })

  it('cash hides loan fields, keeps closing costs, and keeps entered loan values', async () => {
    const { w, store } = await mountStep(FinancingStep, { financing: { purchase_mode: 'financed', mode: 'LTV %', ltv_pct: 75, interest_rate_pct: 6, term_years: 20, closing_costs_pct: 2 } })
    expect(w.find('#f-financing-ltv_pct').exists()).toBe(true)
    await w.get('input[value=cash]').setValue()
    await flushPromises()
    for (const k of ['mode', 'ltv_pct', 'down_payment', 'interest_rate_pct', 'term_years']) expect(w.find(`#f-financing-${k}`).exists()).toBe(false)
    expect(w.find('#f-financing-closing_costs_pct').exists()).toBe(true)
    expect(store.draft.financing).toMatchObject({ purchase_mode: 'cash', ltv_pct: 75, interest_rate_pct: 6, term_years: 20 })
    await store.flush()
    expect(sent().at(-1)).toEqual({ financing: { purchase_mode: 'cash' } })
  })

  it('real server echo (null for unsent fields) shows suggestions and sends nothing; saved echo reads Confirmed', async () => {
    const nulls = { purchase_mode: 'financed', interest_rate_pct: null, term_years: null, closing_costs_pct: null }
    const { w, store } = await mountStep(FinancingStep, { financing: nulls })
    expect(w.text()).toContain('Suggested: 7.5% (not yet confirmed)')
    expect(w.find('[data-testid=use-suggested-interest_rate_pct]').exists()).toBe(true)
    expect(w.text()).not.toContain('Confirmed')
    await store.flush()
    expect(sent()).toEqual([])
    store.load(detail({ financing: { ...nulls, interest_rate_pct: 7.5 } }))
    await flushPromises()
    expect(w.find('[data-testid=use-suggested-interest_rate_pct]').exists()).toBe(false)
    expect(w.text()).toContain('Confirmed')
  })

  it('shows suggestions and sends nothing until edited or accepted', async () => {
    const { w, store } = await mountStep(FinancingStep, { financing: { purchase_mode: 'financed' } })
    expect(w.text()).toContain('Suggested: 7.5% (not yet confirmed)')
    expect(w.text()).toContain('Suggested: 30 years (not yet confirmed)')
    expect(w.text()).toContain('Suggested: 3% (not yet confirmed)')
    expect((w.get('#f-financing-interest_rate_pct').element as HTMLInputElement).value).toBe('')
    await store.flush()
    expect(sent()).toEqual([])
    await w.get('[data-testid=use-suggested-term_years]').trigger('click')
    await flushPromises(); await store.flush()
    expect(sent().at(-1)).toEqual({ financing: { term_years: 30 } })
    expect(w.text()).not.toContain('Suggested: 30 years')
    expect(w.text()).toContain('Confirmed')
  })

  it('sends an explicit 0 for rate and closing costs', async () => {
    const { w } = await mountStep(FinancingStep, { financing: { purchase_mode: 'financed' } })
    await type(w, 'f-financing-interest_rate_pct', '0')
    await type(w, 'f-financing-closing_costs_pct', '0')
    const all = sent()
    expect(all.some((i) => (i.financing as Record<string, unknown>).interest_rate_pct === 0)).toBe(true)
    expect(all.some((i) => (i.financing as Record<string, unknown>).closing_costs_pct === 0)).toBe(true)
  })
})

describe('ExpensesStep', () => {
  it('switching method keeps itemized values and shows only the active method', async () => {
    const { w, store } = await mountStep(ExpensesStep, { expenses: { mode: 'itemized', annual_insurance: 1200 } })
    expect(w.find('#f-expenses-annual_insurance').exists()).toBe(true)
    await w.get('input[value=monthly_total]').setValue()
    await flushPromises()
    expect(w.find('#f-expenses-annual_insurance').exists()).toBe(false)
    expect(w.find('label[for=f-expenses-total_amount]').text()).toContain('Monthly total')
    expect(store.draft.expenses).toMatchObject({ mode: 'monthly_total', annual_insurance: 1200 })
    await type(w, 'f-expenses-total_amount', '900')
    await w.get('input[value=itemized]').setValue()
    await flushPromises(); await store.flush()
    expect((w.get('#f-expenses-annual_insurance').element as HTMLInputElement).value).toBe('1200')
    expect(sent().at(-1)).toEqual({ expenses: { mode: 'itemized' } })
  })

  it('monthly -> itemized -> annual: empty field, suggestion from the other slot, nothing sent; same after reload', async () => {
    const seeded = { expenses: { mode: 'itemized', total_amount: null, totals: { monthly_total: 900 } } }
    const { w, store } = await mountStep(ExpensesStep, seeded)
    await w.get('input[value=annual_total]').setValue()
    await flushPromises(); await store.flush()
    // Server answer for the mode switch: annual slot unset, monthly slot untouched.
    store.load(detail({ expenses: { mode: 'annual_total', total_amount: null, totals: { monthly_total: 900 } } }))
    await flushPromises()
    expect((w.get('#f-expenses-total_amount').element as HTMLInputElement).value).toBe('')
    expect(w.text()).toContain('Suggested from monthly total: $10,800.00 per year (not yet confirmed)')
    await store.flush()
    expect(sent()).toEqual([{ expenses: { mode: 'annual_total' } }]) // only the mode; no amount
    update.mockClear()
    const reloaded = await mountStep(ExpensesStep, { expenses: { mode: 'annual_total', total_amount: null, totals: { monthly_total: 900 } } })
    expect(reloaded.w.text()).toContain('Suggested from monthly total: $10,800.00 per year')
    await reloaded.store.flush()
    expect(sent()).toEqual([])
    await reloaded.w.get('[data-testid=use-suggested-total_amount]').trigger('click')
    await flushPromises(); await reloaded.store.flush()
    expect(sent().at(-1)).toEqual({ expenses: { total_amount: 10800 } })
  })

  it('annual total is labeled per year', async () => {
    const { w } = await mountStep(ExpensesStep, { expenses: { mode: 'annual_total' } })
    expect(w.find('label[for=f-expenses-total_amount]').text()).toContain('Annual total')
    expect(w.text()).toContain('per year')
  })
})

describe('PropertyStep unit count', () => {
  it('blank is not sent and shows no error; a value is sent', async () => {
    const { w } = await mountStep(PropertyStep)
    await type(w, 'f-property-unit_count', '')
    expect(sent()).toEqual([])
    expect(w.find('.field-error').exists()).toBe(false)
    await type(w, 'f-property-unit_count', '4')
    expect(sent().at(-1)).toEqual({ property: { unit_count: 4 } })
  })

  it('rejects 0 and fractions without sending', async () => {
    const { w } = await mountStep(PropertyStep)
    await type(w, 'f-property-unit_count', '0')
    expect(w.text()).toContain('1 to 10,000')
    await type(w, 'f-property-unit_count', '2.5')
    expect(sent()).toEqual([])
  })
})

describe('IncomeStep notes', () => {
  it('states blank other income is $0 and vacancy covers rent plus other income', async () => {
    const { w } = await mountStep(IncomeStep)
    expect(w.text()).toContain('Assumed $0 until entered')
    expect(w.text()).toContain('Vacancy applies to rent plus other income.')
  })
})

describe('market phase select', () => {
  it('PUTs property.market_phase; vacancy echo follows a phase change unless overridden', async () => {
    const defaults: Record<string, number> = { Recovery: 5, Recession: 9 }
    update.mockImplementation(async (_id, body) => {
      const inc = server.income as { vacancy_is_override?: boolean; vacancy_pct?: number } | undefined
      server.property = { ...(server.property as object), ...(body.inputs.property as object) }
      if (body.inputs.income) server.income = { ...inc, ...(body.inputs.income as object) }
      const cur = server.income as { vacancy_is_override?: boolean; vacancy_pct?: number } | undefined
      if (!cur?.vacancy_is_override) server.income = { ...cur, vacancy_pct: defaults[(server.property as { market_phase: string }).market_phase] }
      return { ...detail(structuredClone(server)), revision: body.expected_revision + 1 }
    })
    const prop = await mountStep(PropertyStep, { income: { vacancy_pct: 5 } })
    await prop.w.get('#f-property-market_phase').setValue('Recession')
    await flushPromises()
    await prop.store.flush()
    expect(sent().at(-1)).toEqual({ property: { market_phase: 'Recession' } })
    const inc = mount(IncomeStep, { global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect((inc.get('#f-income-vacancy_pct').element as HTMLInputElement).value).toBe('9')
    await type(inc, 'f-income-vacancy_pct', '6')
    await prop.store.flush()
    expect(sent().at(-1)).toEqual({ income: { vacancy_pct: 6, vacancy_is_override: true } })
    await prop.w.get('#f-property-market_phase').setValue('Recovery')
    await flushPromises()
    await prop.store.flush()
    expect((inc.get('#f-income-vacancy_pct').element as HTMLInputElement).value).toBe('6')
  })
})

describe('FinancingStep extras (Phase 28, REQ-2906)', () => {
  const FINANCED = { financing: { purchase_mode: 'financed' } }
  it('shows blank extras by default and hides loan extras for cash', async () => {
    const { w } = await mountStep(FinancingStep, FINANCED)
    expect((w.get('#f-financing-pmi_rate_pct').element as HTMLInputElement).value).toBe('')
    expect(w.find('#f-financing-capex_reserve_pct').exists()).toBe(true)
    const cash = await mountStep(FinancingStep, { financing: { purchase_mode: 'cash' } })
    expect(cash.w.find('#f-financing-pmi_rate_pct').exists()).toBe(false)
    expect(cash.w.find('#f-financing-capex_reserve_pct').exists()).toBe(true)
  })

  it('saves a typed 0 as 0 and a cleared field as null', async () => {
    const { w } = await mountStep(FinancingStep, FINANCED)
    await type(w, 'f-financing-pmi_rate_pct', '0')
    expect(sent().at(-1)).toEqual({ financing: { pmi_rate_pct: 0 } })
    await type(w, 'f-financing-pmi_rate_pct', '')
    expect(sent().at(-1)).toEqual({ financing: { pmi_rate_pct: null } })
  })

  it('rejects an out-of-range PMI rate before sending', async () => {
    const { w } = await mountStep(FinancingStep, FINANCED)
    await type(w, 'f-financing-pmi_rate_pct', '9')
    expect(sent()).toEqual([])
  })
})
