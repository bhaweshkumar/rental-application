import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import AnalysisStep from '../steps/AnalysisStep.vue'
import PropertyStep from '../steps/PropertyStep.vue'
import ValueAddStep from '../steps/ValueAddStep.vue'

const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/e/:id/:step', name: 'evaluation', component: { template: '<i/>' } }, { path: '/s', name: 'analysis-snapshot', component: { template: '<i/>' } }] })
async function mountIt(C: object, inputs: Record<string, unknown>, results: Record<string, unknown>) {
  const store = useEvaluationStore()
  store.load({ id: 'e1', name: 'Oak', current_step: 'value_add', revision: 1, inputs, results } as EvaluationDetail)
  const w = mount(C, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return w
}
const mk = (o: Record<string, unknown> = {}) => ({ market_phase: 'Stable', state: 'TX', risk_label: 'Low Risk', risk_as_of: '2026-12-20', risk_source: 'Project-provided assumption; no external source supplied.', vacancy_pct: 5, vacancy_is_override: false, ...o })
beforeEach(() => setActivePinia(createPinia()))

describe('ValueAddChart', () => {
  const va = { all_in_cost: 150000, equity_capture: 50000 }
  it('renders with exact API values in the text equivalent', async () => {
    const w = await mountIt(ValueAddStep, { value_add: { arv: 200000 } }, { value_add: va })
    expect(w.find('[data-testid=va-chart]').exists()).toBe(true)
    expect(w.get('[data-testid=chart-all-in]').text()).toBe('$150,000.00')
    expect(w.get('[data-testid=chart-arv]').text()).toBe('$200,000.00')
    expect(w.get('[data-testid=chart-equity]').text()).toBe('$50,000.00')
    expect(w.get('[role=img]').attributes('aria-label')).toContain('ARV $200,000.00')
  })
  it('explicit zero ARV renders', async () => {
    const w = await mountIt(ValueAddStep, { value_add: { arv: 0 } }, { value_add: { all_in_cost: 150000, equity_capture: -150000 } })
    expect(w.get('[data-testid=chart-arv]').text()).toBe('$0.00')
  })
  it('absent when ARV or all-in cost is unknown', async () => {
    expect((await mountIt(ValueAddStep, { value_add: {} }, { value_add: va })).find('[data-testid=va-chart]').exists()).toBe(false)
    expect((await mountIt(ValueAddStep, { value_add: { arv: 1 } }, { value_add: { all_in_cost: null } })).find('[data-testid=va-chart]').exists()).toBe(false)
  })
})

describe('chart sync gate', () => {
  const inputs = { value_add: { arv: 300000 } }
  const results = { value_add: { all_in_cost: 150000, equity_capture: 50000 } }
  const chart = (w: { find: (s: string) => { exists: () => boolean } }) => w.find('[data-testid=va-chart]').exists()
  it.each(['failed', 'conflict', 'saving', 'dirty'] as const)('hidden when %s', async (st) => {
    const w = await mountIt(ValueAddStep, inputs, results)
    useEvaluationStore().status = st
    await flushPromises()
    expect(chart(w)).toBe(false)
    expect(w.find('[data-testid=va-chart-table]').exists()).toBe(false)
  })
  it.each(['idle', 'saved'] as const)('shown when %s, zero ARV too', async (st) => {
    const w = await mountIt(ValueAddStep, { value_add: { arv: 0 } }, { value_add: { all_in_cost: 1, equity_capture: -1 } })
    useEvaluationStore().status = st
    await flushPromises()
    expect(chart(w)).toBe(true)
  })
  it('negative equity: note, no captured legend, no negative widths', async () => {
    const w = await mountIt(ValueAddStep, { value_add: { arv: 100000 } }, { value_add: { all_in_cost: 150000, equity_capture: -50000 } })
    expect(w.find('[data-testid=no-equity]').exists()).toBe(true)
    expect(w.get('[data-testid=va-chart]').text()).not.toContain('Captured')
    expect(w.get('[data-testid=va-chart]').html()).not.toMatch(/width: -/)
  })
})

describe('risk label', () => {
  it.each([
    ['Texas', mk(), 'Low Risk'],
    ['California', mk({ state: 'CA', risk_label: 'High Risk' }), 'High Risk'],
    ['other state', mk({ state: 'OH', risk_label: 'Unknown' }), 'Unknown'],
    ['no state', mk({ state: null, risk_label: 'Unknown' }), 'Unknown'],
  ])('%s on Property step', async (_n, market, label) => {
    const w = await mountIt(PropertyStep, {}, { market })
    const t = w.get('[data-testid=risk-label]').text()
    expect(t).toContain(label)
    expect(t).toContain('as of 2026-12-20')
    expect(t).toContain('Project-provided assumption')
    expect(t).toContain('not a legal fact, lender decision, or guarantee')
  })
  it('hidden without market results', async () => {
    expect((await mountIt(PropertyStep, {}, {})).find('[data-testid=risk-label]').exists()).toBe(false)
  })
})

describe('Analysis market block', () => {
  it('default vs override wording', async () => {
    let w = await mountIt(AnalysisStep, {}, { market: mk() })
    expect(w.get('[data-testid=market-block]').text()).toContain('Low Risk')
    expect(w.get('[data-testid=market-vacancy]').text()).toContain('Default for Stable')
    w = await mountIt(AnalysisStep, {}, { market: mk({ vacancy_pct: 12, vacancy_is_override: true }) })
    expect(w.get('[data-testid=market-vacancy]').text()).toContain('Your override')
  })
})
