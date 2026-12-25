import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import type { EvaluationDetail } from '@/api/client'
import { PROFIT_FIRST_FIELDS } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'
import ProfitFirstSection from '../steps/ProfitFirstSection.vue'

const taps = (o: Record<string, { value: number; source: string }> = {}) => ({
  profit_tap_pct: { value: 5, source: 'default' }, owners_pay_tap_pct: { value: 15, source: 'default' },
  tax_tap_pct: { value: 10, source: 'default' }, opex_tap_pct: { value: 70, source: 'default' }, ...o,
})
const NULLS = { annual_gross_revenue: null, true_opex: null, opex_limit: null, allocations: null, monthly_sweep: null, sweep_schedule: null }
const cents = (monthly_cents: number, tenth_cents: number, twenty_fifth_cents: number) => ({ monthly_cents, tenth_cents, twenty_fifth_cents })
const pf = (o: Record<string, unknown> = {}) => ({
  status: 'available', reasons: [], taps: taps(), tap_sum: 100, annual_gross_revenue: 29400, true_opex: 9000,
  opex_limit: 20580, opex_status: 'within_limit',
  allocations: { profit: 1470, owners_pay: 4410, tax: 2940, opex: 20580 },
  monthly_sweep: { profit: 122.5, owners_pay: 367.5, tax: 245, opex: 1715 },
  sweep_schedule: { days: [10, 25], amounts: { profit: cents(12250, 6125, 6125), owners_pay: cents(36750, 18375, 18375), tax: cents(24500, 12250, 12250), opex: cents(171500, 85750, 85750) } },
  ...o,
})
const stubs = { RouterLink: { template: '<a><slot /></a>' } }

async function mountWith(results: Record<string, unknown>, inputs: Record<string, unknown> = {}) {
  const store = useEvaluationStore()
  store.load({ id: 'e1', name: 'Oak', current_step: 'analysis', revision: 1, inputs, results } as EvaluationDetail)
  const w = mount(ProfitFirstSection, { global: { plugins: [PrimeVue], stubs } })
  await flushPromises()
  return w
}
const t = (w: Awaited<ReturnType<typeof mountWith>>, id: string) => w.get(`[data-testid="${id}"]`).text()
const describedBy = (w: Awaited<ReturnType<typeof mountWith>>, key: string) => {
  const ids = w.get(`#f-profit_first-${key}`).attributes('aria-describedby')!.split(' ')
  return ids.map((i) => w.get(`#${i}`).text()).join(' ')
}
const FORBIDDEN = /guaranteed|infinite|tax-free/i

beforeEach(() => setActivePinia(createPinia()))

describe('ProfitFirstSection', () => {
  it('available: allocations, sweep schedule, default labels and disclaimer', async () => {
    const w = await mountWith({ profit_first: pf() })
    expect(t(w, 'pf-gross')).toBe('$29,400.00')
    expect(t(w, 'pf-limit')).toBe('$20,580.00')
    expect(t(w, 'pf-opex-status')).toBe('Within the modeled limit')
    expect(t(w, 'pf-annual-profit')).toBe('$1,470.00')
    expect(t(w, 'pf-tenth-profit')).toBe('$61.25')
    expect(t(w, 'pf-schedule')).toContain('10th and 25th')
    expect(w.get('#f-profit_first-profit_tap_pct').attributes('aria-describedby')).toBeTruthy()
    expect(describedBy(w, 'profit_tap_pct')).toContain('default')
    expect(t(w, 'pf-sum')).toBe('Total: 100%')
    expect(w.text()).toContain('Planning estimates, not investment, tax or banking advice')
    expect(w.text()).not.toMatch(FORBIDDEN)
  })

  it('shows the saved source label', async () => {
    const w = await mountWith({ profit_first: pf({ taps: taps({ profit_tap_pct: { value: 10, source: 'saved' } }) }) })
    expect(describedBy(w, 'profit_tap_pct')).toContain('your saved value')
  })

  it('shows Operationally Bloated when OpEx is above the limit', async () => {
    const w = await mountWith({ profit_first: pf({ opex_status: 'operationally_bloated' }) })
    expect(t(w, 'pf-opex-status')).toBe('Operationally Bloated')
  })

  it('invalid: live sum message, reasons, no allocations, never auto-corrected', async () => {
    const w = await mountWith(
      { profit_first: pf({ ...NULLS, status: 'invalid', tap_sum: 99, reasons: ['profit_tap_pct, owners_pay_tap_pct, tax_tap_pct, opex_tap_pct must total exactly 100%'], opex_status: 'unavailable' }) },
      { profit_first: { opex_tap_pct: 69 } },
    )
    expect(t(w, 'pf-sum')).toBe('Total must equal 100%, currently 99%')
    expect(t(w, 'pf-status')).toContain('invalid')
    expect(t(w, 'pf-reasons')).toContain('must total exactly 100%')
    expect(w.find('[data-testid="pf-table"]').exists()).toBe(false)
    expect(w.find('dl').exists()).toBe(false)
    expect(w.get('[data-testid="pf-sum"]').attributes('role')).toBe('status')
    expect(w.findAll('[role="alert"]')).toHaveLength(1)
  })

  it('unavailable: reasons, Unavailable never 0', async () => {
    const w = await mountWith({ profit_first: pf({ ...NULLS, status: 'unavailable', reasons: ['gross rent is unknown'], opex_status: 'unavailable' }) })
    expect(t(w, 'pf-status')).toContain('unavailable')
    expect(t(w, 'pf-reasons')).toContain('gross rent is unknown')
    expect(w.find('dl').exists()).toBe(false)
    expect(w.text()).not.toMatch(/\$0|\b0%/)
    expect(w.find('[data-testid="pf-table"]').exists()).toBe(false)
  })

  it('is absent when the block is absent', async () => {
    const w = await mountWith({})
    expect(w.find('[data-testid="profit-first"]').exists()).toBe(false)
  })

  it('field definitions: integer TAPs 0 to 100 with default suggestions', () => {
    expect(PROFIT_FIRST_FIELDS.map((f) => f.suggested)).toEqual([5, 15, 10, 70])
    for (const f of PROFIT_FIRST_FIELDS) expect([f.integer, f.min, f.max?.(), f.clearable]).toEqual([true, 0, 100, true])
  })
})
