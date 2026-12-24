import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import type { EvaluationDetail } from '@/api/client'
import { DEPRECIATION_FIELDS, REFINANCE_FIELDS, validateText } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'
import DepreciationSection from '../steps/DepreciationSection.vue'
import RefinanceSection from '../steps/RefinanceSection.vue'

const refi = (o: Record<string, unknown> = {}) => ({
  status: 'available', reasons: [], new_loan_amount: 225000, original_loan_payoff: 148000, closing_costs: 4000,
  cash_pulled_out: 73000, capital_remaining: 20000, capital_remaining_status: 'known', states: {}, cash_floored: false,
  cash_floored_explanation: null, ...o,
})
const REFI_NULL = { new_loan_amount: null, original_loan_payoff: null, closing_costs: null, cash_pulled_out: null, capital_remaining: null }
const dep = (o: Record<string, unknown> = {}) => ({
  status: 'available', reasons: [], improvement_basis: 160000, year_1_standard: 5818.18, year_1_bonus: 0, total_year_1: 5818.18,
  remaining_basis: 154181.82, annual_after_year_1: 5818.18, label: 'Planning estimate only; not tax advice.', ...o,
})
const DEP_NULL = { improvement_basis: null, year_1_standard: null, year_1_bonus: null, total_year_1: null, remaining_basis: null, annual_after_year_1: null }
const stubs = { RouterLink: { template: '<a><slot /></a>' } }

async function mountWith(C: typeof RefinanceSection, results: Record<string, unknown>, inputs: Record<string, unknown> = {}) {
  const store = useEvaluationStore()
  store.load({ id: 'e1', name: 'Oak', current_step: 'analysis', revision: 1, inputs, results } as EvaluationDetail)
  const w = mount(C, { global: { plugins: [PrimeVue], stubs } })
  await flushPromises()
  return w
}
const t = (w: Awaited<ReturnType<typeof mountWith>>, id: string) => w.get(`[data-testid="${id}"]`).text()

beforeEach(() => setActivePinia(createPinia()))

describe('RefinanceSection', () => {
  it('shows figures, ARV and LTV used, and the rate note', async () => {
    const w = await mountWith(RefinanceSection, { refinance: refi() }, { value_add: { arv: 300000, refinance_ltv_pct: 75 } })
    expect(t(w, 'refi-new-loan')).toBe('$225,000.00')
    expect(t(w, 'refi-payoff')).toBe('$148,000.00')
    expect(t(w, 'refi-closing')).toBe('$4,000.00')
    expect(t(w, 'refi-cash')).toBe('$73,000.00')
    expect(t(w, 'refi-remaining')).toBe('$20,000.00')
    expect(t(w, 'refi-arv')).toBe('$300,000.00')
    expect(t(w, 'refi-ltv')).toBe('75.00%')
    expect(w.text()).toContain('does not change the results')
    expect(w.find('[data-testid="refi-floored"]').exists()).toBe(false)
  })

  it('unavailable lists reasons, never renders 0, and hints at the Value-add step', async () => {
    const w = await mountWith(RefinanceSection, { refinance: refi({ ...REFI_NULL, status: 'unavailable', reasons: ['stabilization_months is required for original loan payoff'] }) })
    expect(t(w, 'refi-status')).toContain('unavailable')
    expect(t(w, 'refi-reasons')).toContain('stabilization_months')
    for (const id of ['refi-new-loan', 'refi-payoff', 'refi-closing', 'refi-cash', 'refi-remaining', 'refi-arv', 'refi-ltv']) expect(t(w, id)).toBe('Unavailable')
    expect(w.get('dl').text()).not.toMatch(/\$0|\b0%/)
    expect(t(w, 'refinance')).toContain('Value-add step')
  })

  it('invalid shows reasons and no figures', async () => {
    const w = await mountWith(RefinanceSection, { refinance: refi({ ...REFI_NULL, status: 'invalid', reasons: ['bad ltv'] }) })
    expect(t(w, 'refi-status')).toContain('invalid')
    expect(t(w, 'refi-reasons')).toContain('bad ltv')
    expect(w.find('dl').exists()).toBe(false)
  })

  it('floored cash shows the explanation; zero cash is a value', async () => {
    const w = await mountWith(RefinanceSection, { refinance: refi({ cash_pulled_out: 0, cash_floored: true, cash_floored_explanation: 'shown as 0 instead of a negative amount' }) })
    expect(t(w, 'refi-floored')).toContain('instead of a negative')
    expect(t(w, 'refi-cash')).toBe('$0.00')
  })

  it('says No capital remaining at zero or below', async () => {
    for (const n of [0, -5000]) {
      setActivePinia(createPinia())
      const w = await mountWith(RefinanceSection, { refinance: refi({ capital_remaining: n }) })
      expect(t(w, 'refi-remaining')).toBe('No capital remaining')
    }
  })

  it('cash purchase payoff is explicit, not Unavailable', async () => {
    const w = await mountWith(RefinanceSection, { refinance: refi({ original_loan_payoff: 0, purchase_mode: 'cash' }) })
    expect(t(w, 'refi-payoff')).toBe('No loan to pay off')
  })

  it('financed zero payoff reads Paid off; unknown mode shows the amount', async () => {
    const w = await mountWith(RefinanceSection, { refinance: refi({ original_loan_payoff: 0, purchase_mode: 'financed' }) })
    expect(t(w, 'refi-payoff')).toBe('Paid off')
    const u = await mountWith(RefinanceSection, { refinance: refi({ original_loan_payoff: 0, purchase_mode: null }) })
    expect(t(u, 'refi-payoff')).toBe('$0.00')
  })

  it('renders nothing without the block', async () => {
    const w = await mountWith(RefinanceSection, {})
    expect(w.find('[data-testid="refinance"]').exists()).toBe(false)
  })

  it('field bounds follow the spec', () => {
    const f = (k: string) => REFINANCE_FIELDS.find((x) => x.key === k)!
    expect(validateText(f('stabilization_months'), '121')).not.toBeNull()
    expect(validateText(f('stabilization_months'), '1.5')).not.toBeNull()
    expect(validateText(f('stabilization_months'), '0')).toBeNull()
    expect(validateText(f('refinance_interest_rate_pct'), '101')).not.toBeNull()
    expect(validateText(f('closing_costs'), '-1')).not.toBeNull()
    expect(validateText(f('closing_costs'), '0')).toBeNull()
  })
})

describe('DepreciationSection', () => {
  it('shows figures, label, and no cost segregation fields by default', async () => {
    const w = await mountWith(DepreciationSection, { depreciation: dep() })
    expect(t(w, 'dep-basis')).toBe('$160,000.00')
    expect(t(w, 'dep-y1-total')).toBe('$5,818.18')
    expect(t(w, 'dep-y1-bonus')).toBe('$0.00')
    expect(w.text()).toContain('not tax advice')
    expect((w.get('[data-testid="dep-enable"]').element as HTMLInputElement).checked).toBe(false)
    expect(w.text()).not.toContain('5-year share')
  })

  it('unavailable lists reasons and never renders 0', async () => {
    const w = await mountWith(DepreciationSection, { depreciation: dep({ ...DEP_NULL, status: 'unavailable', reasons: ['land_value_pct is required'] }) })
    expect(t(w, 'dep-reasons')).toContain('land_value_pct')
    for (const id of ['dep-basis', 'dep-y1-standard', 'dep-y1-bonus', 'dep-y1-total', 'dep-remaining', 'dep-annual']) expect(t(w, id)).toBe('Unavailable')
    expect(w.get('dl').text()).not.toMatch(/\$0/)
  })

  it('invalid shows reasons and no figures', async () => {
    const w = await mountWith(DepreciationSection, { depreciation: dep({ ...DEP_NULL, status: 'invalid', reasons: ['shares exceed 100'] }) })
    expect(t(w, 'dep-status')).toContain('invalid')
    expect(w.find('dl').exists()).toBe(false)
  })

  it('cost seg enabled shows suggestions that are not saved until used', async () => {
    const w = await mountWith(DepreciationSection, { depreciation: dep({ ...DEP_NULL, status: 'unavailable', reasons: ['cost segregation percentages are required'] }) }, { depreciation: { land_value_pct: 20, enable_cost_segregation: true } })
    expect(w.text()).toContain('Suggested: 15%')
    expect(w.text()).toContain('Suggested: 10%')
    const store = useEvaluationStore()
    expect((store.draft as { depreciation: Record<string, unknown> }).depreciation.cost_seg_5_year_pct).toBeUndefined()
    await w.get('[data-testid="use-suggested-cost_seg_5_year_pct"]').trigger('click')
    expect((store.draft as { depreciation: Record<string, unknown> }).depreciation.cost_seg_5_year_pct).toBe(15)
    expect(w.text()).toContain('Confirmed')
  })

  it('toggle saves enable_cost_segregation', async () => {
    const w = await mountWith(DepreciationSection, { depreciation: dep() })
    await w.get('[data-testid="dep-enable"]').setValue(true)
    const store = useEvaluationStore()
    expect((store.draft as { depreciation: Record<string, unknown> }).depreciation.enable_cost_segregation).toBe(true)
  })

  it('renders nothing without the block; bounds and suggestions follow the spec', async () => {
    const w = await mountWith(DepreciationSection, {})
    expect(w.find('[data-testid="depreciation"]').exists()).toBe(false)
    expect(DEPRECIATION_FIELDS.map((x) => x.suggested)).toEqual([undefined, 15, 10])
    expect(validateText(DEPRECIATION_FIELDS[0]!, '101')).not.toBeNull()
    expect(validateText(DEPRECIATION_FIELDS[0]!, '0')).toBeNull()
  })
})

describe('copy', () => {
  it('never uses forbidden wording', async () => {
    const wr = await mountWith(RefinanceSection, { refinance: refi({ cash_floored: true, cash_floored_explanation: 'x' }) })
    setActivePinia(createPinia())
    const wd = await mountWith(DepreciationSection, { depreciation: dep() }, { depreciation: { enable_cost_segregation: true } })
    for (const w of [wr, wd]) expect(w.text()).not.toMatch(/infinite|tax-free|guaranteed|tax saving/i)
  })
})
