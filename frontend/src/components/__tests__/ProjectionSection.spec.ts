import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import type { EvaluationDetail } from '@/api/client'
import { PROJECTION_FIELDS, validateText } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'
import ProjectionSection from '../steps/ProjectionSection.vue'

const DEFAULTS = { holding_period_years: 5, rent_growth_pct: 3, expense_growth_pct: 2, discount_rate_pct: 5, exit_cap_rate_pct: 5 }
const assumptions = (saved: string[] = []) =>
  Object.fromEntries(Object.entries(DEFAULTS).map(([k, value]) => [k, { value, source: saved.includes(k) ? 'saved' : 'default' }]))
const row = (year: number) => ({ year, gross_potential_rent: 30000, vacancy_loss: 1800, effective_gross_income: 28200, operating_expenses: 8100, noi: 20100, debt_service: 11975.44, cash_flow_before_tax: 8124.56, present_value: 7737.68 })
const block = (o: Record<string, unknown> = {}) => ({
  status: 'available', reasons: [], assumptions: assumptions(), years: [row(1), row(2)],
  initial_cash_required: 57500, terminal_sale_value: 400000, outstanding_loan_principal: 140000, terminal_proceeds: 260000,
  net_present_value: 12345.67, irr_pct: 9.5, selling_costs_included: false, ...o,
})
const NULLS = { years: [], terminal_sale_value: null, outstanding_loan_principal: null, terminal_proceeds: null, net_present_value: null, irr_pct: null }

async function mountWith(results: Record<string, unknown>, inputs: Record<string, unknown> = {}) {
  const store = useEvaluationStore()
  store.load({ id: 'e1', name: 'Oak', current_step: 'analysis', revision: 1, inputs, results } as EvaluationDetail)
  const w = mount(ProjectionSection, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return w
}
const t = (w: Awaited<ReturnType<typeof mountWith>>, id: string) => w.get(`[data-testid="${id}"]`).text()

beforeEach(() => setActivePinia(createPinia()))

describe('ProjectionSection', () => {
  it('labels cash as No loan and a matured financed loan as Paid off', async () => {
    let w = await mountWith({ projection: block({ purchase_mode: 'cash', outstanding_loan_principal: 0 }) })
    expect(t(w, 'proj-payoff')).toBe('No loan')
    setActivePinia(createPinia())
    w = await mountWith({ projection: block({ purchase_mode: 'financed', outstanding_loan_principal: 0 }) })
    expect(t(w, 'proj-payoff')).toBe('Paid off')
  })

  it('shows table, figures, and estimate copy when available', async () => {
    const w = await mountWith({ projection: block() })
    expect(w.findAll('tbody tr')).toHaveLength(2)
    expect(w.text()).toContain('$11,975.44')
    expect(t(w, 'proj-npv')).toBe('$12,345.67')
    expect(t(w, 'proj-irr')).toBe('9.50%')
    expect(t(w, 'proj-terminal')).toBe('$400,000.00')
    expect(t(w, 'proj-payoff')).toBe('$140,000.00')
    expect(w.text()).toMatch(/Estimates only.*No selling costs/)
  })

  it('cash purchase shows no loan payoff', async () => {
    const w = await mountWith({ projection: block({ purchase_mode: 'cash', outstanding_loan_principal: 0, years: [{ ...row(1), debt_service: 0 }] }) })
    expect(t(w, 'proj-payoff')).toBe('No loan')
    expect(w.get('tbody').text()).toContain('None')
  })

  it('unavailable lists reasons and never renders 0', async () => {
    const w = await mountWith({ projection: block({ ...NULLS, status: 'unavailable', reasons: ['gross rent is unknown'] }) })
    expect(t(w, 'proj-reasons')).toContain('gross rent is unknown')
    for (const id of ['proj-npv', 'proj-irr', 'proj-terminal', 'proj-payoff', 'proj-proceeds']) expect(t(w, id)).toBe('Unavailable')
    expect(w.find('table').exists()).toBe(false)
    expect(w.get('dl').text()).not.toMatch(/\$0|0\.00%|\b0%/)
  })

  it('available block with null irr or present value shows Unavailable, not 0', async () => {
    const w = await mountWith({ projection: block({ irr_pct: null, years: [{ ...row(1), present_value: null }] }) })
    expect(t(w, 'proj-irr')).toBe('Unavailable')
    expect(w.get('tbody').text()).toContain('Unavailable')
  })

  it('invalid shows reasons and no figures', async () => {
    const w = await mountWith({ projection: block({ ...NULLS, status: 'invalid', reasons: ['exit cap rate must be greater than 0'] }) })
    expect(t(w, 'proj-status')).toContain('invalid')
    expect(t(w, 'proj-reasons')).toContain('exit cap rate must be greater than 0')
    expect(w.find('dl').exists()).toBe(false)
  })

  it('labels default vs saved assumptions', async () => {
    const w = await mountWith({ projection: block({ assumptions: assumptions(['holding_period_years']) }) }, { projection: { holding_period_years: 5 } })
    expect(t(w, 'proj-source-holding_period_years')).toContain('your saved value')
    expect(t(w, 'proj-source-exit_cap_rate_pct')).toContain('default assumption')
    expect(t(w, 'proj-source-exit_cap_rate_pct')).toContain('5%')
  })

  it('renders nothing when projection is absent (older results)', async () => {
    const w = await mountWith({})
    expect(w.find('[data-testid="projection"]').exists()).toBe(false)
  })

  it('field bounds follow the spec', () => {
    const f = (k: string) => PROJECTION_FIELDS.find((x) => x.key === k)!
    expect(validateText(f('holding_period_years'), '11')).not.toBeNull()
    expect(validateText(f('holding_period_years'), '2.5')).not.toBeNull()
    expect(validateText(f('holding_period_years'), '10')).toBeNull()
    expect(validateText(f('rent_growth_pct'), '-1')).not.toBeNull()
    expect(validateText(f('discount_rate_pct'), '101')).not.toBeNull()
    expect(validateText(f('exit_cap_rate_pct'), '0')).not.toBeNull()
    expect(validateText(f('exit_cap_rate_pct'), '100')).toBeNull()
    expect(PROJECTION_FIELDS.map((x) => x.suggested)).toEqual([5, 3, 2, 5, 5])
  })
})
