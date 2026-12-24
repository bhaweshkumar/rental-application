import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { EvaluationDetail } from '@/api/client'
import { OPTIONAL_STEPS, STEPS } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'
import ValueAddStep from '../steps/ValueAddStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
}))
import { updateEvaluation } from '@/api/client'
const update = vi.mocked(updateEvaluation)

const detail = (inputs: Record<string, unknown> = {}, results: Record<string, unknown> = {}): EvaluationDetail => ({
  id: 'e1', name: 'Oak', current_step: 'value_add', revision: 1, inputs, results,
})
const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/evaluations/:id/:step', name: 'evaluation', component: { template: '<i/>' } }] })

async function mountStep(inputs: Record<string, unknown> = {}, results: Record<string, unknown> = {}) {
  const store = useEvaluationStore()
  store.load(detail(inputs, results))
  const w = mount(ValueAddStep, { global: { plugins: [PrimeVue, router] }, attachTo: document.body })
  await flushPromises()
  return { w, store }
}
const sent = () => update.mock.calls.map((c) => c[1].inputs).filter((i) => Object.keys(i).length)

beforeEach(() => {
  setActivePinia(createPinia())
  update.mockReset().mockImplementation(async (_id, body) => {
    const t = useEvaluationStore()
    return { ...detail(JSON.parse(JSON.stringify(t.draft))), revision: body.expected_revision + 1 }
  })
})

describe('ValueAddStep', () => {
  it('step order: value_add sits between financing and analysis and is optional', () => {
    expect(STEPS).toEqual(['property', 'income', 'expenses', 'financing', 'value_add', 'analysis', 'decision'])
    expect(OPTIONAL_STEPS).toEqual(['value_add'])
  })

  it('shows the optional note and level choices', async () => {
    const { w } = await mountStep()
    expect(w.get('[data-testid=optional-note]').text()).toContain('Optional step')
    expect(w.findAll('input[type=radio]').map((r) => (r.element as HTMLInputElement).value)).toEqual(['None', 'Light', 'Medium', 'Heavy'])
  })

  it('suggestion is not saved until confirmed; confirm sends only that field', async () => {
    const { w, store } = await mountStep({ value_add: { rehab_level: 'Medium', rehab_rate_per_sqft: null, contingency_pct: null } })
    expect(w.text()).toContain('Suggested for Medium: $37.5 per sq ft (not yet confirmed)')
    expect(w.text()).toContain('Suggested: 15%')
    await store.flush()
    expect(sent()).toEqual([])
    await w.get('[data-testid=use-suggested-rehab_rate_per_sqft]').trigger('click')
    await store.flush()
    expect(sent()).toEqual([{ value_add: { rehab_rate_per_sqft: 37.5 } }])
  })

  it('choosing a level saves only the level; typing a custom rate overrides; clearing sends null', async () => {
    const { w, store } = await mountStep({ value_add: { rehab_rate_per_sqft: 30 } })
    await w.get('input[value=Heavy]').setValue()
    await store.flush()
    expect(sent()).toEqual([{ value_add: { rehab_level: 'Heavy' } }])
    const el = w.get('#f-value_add-arv')
    await el.setValue('250000')
    await el.trigger('blur')
    await flushPromises()
    expect(sent().at(-1)).toEqual({ value_add: { arv: 250000 } })
    await el.setValue('')
    await el.trigger('blur')
    await flushPromises()
    expect(sent().at(-1)).toEqual({ value_add: { arv: null } })
  })

  it('unavailable outputs read Unavailable with human missing labels and a Property link for sq_ft', async () => {
    const { w } = await mountStep({}, { value_add: { status: 'unavailable', base_rehab: null, missing: ['sq_ft', 'arv', 'refinance_ltv_pct'], warnings: [] } })
    expect(w.get('[data-testid=va-base_rehab]').text()).toBe('Unavailable')
    const miss = w.get('[data-testid=va-missing]')
    expect(miss.text()).toContain('Square feet')
    expect(miss.text()).toContain('After-repair value (ARV)')
    expect(miss.text()).toContain('Refinance loan-to-value (LTV)')
    expect(miss.get('a').attributes('href')).toBe('/evaluations/e1/property')
    expect(miss.get('[data-testid=sqft-default-note]').text()).toBe('The square footage shown on the Property step is a default until you enter it there.')
    expect(w.text()).toContain('Base rehab = sq ft x rehab rate per sq ft')
  })

  it('typing 0 sends an explicit 0 for ARV and rate; the explicit-zero ARV warning and $0 chart value show', async () => {
    const warn = 'ARV is explicitly zero; equity capture and cash out reflect a zero value.'
    update.mockImplementation(async (_id, body) => ({
      ...detail(JSON.parse(JSON.stringify(useEvaluationStore().draft)), { value_add: { all_in_cost: 150000, equity_capture: -150000, warnings: [warn], missing: [] } }),
      revision: body.expected_revision + 1,
    }))
    const { w } = await mountStep()
    for (const [id, key] of [['f-value_add-rehab_rate_per_sqft', 'rehab_rate_per_sqft'], ['f-value_add-arv', 'arv']] as const) {
      const el = w.get(`#${id}`)
      await el.setValue('0')
      await el.trigger('blur')
      await flushPromises()
      expect(sent().at(-1)).toEqual({ value_add: { [key]: 0 } })
    }
    expect(w.get('[data-testid=va-warnings]').text()).toContain(warn)
    expect(w.get('[data-testid=chart-arv]').text()).toBe('$0.00')
  })

  it('shows values in USD (zero is a value) and warnings as a list', async () => {
    const { w } = await mountStep({}, { value_add: { status: 'partial', base_rehab: 0, total_rehab: 1000, missing: [], warnings: ['ARV is explicitly zero; x', 'Rent-ready repairs and rehab overlap'] } })
    expect(w.get('[data-testid=va-base_rehab]').text()).toBe('$0.00')
    expect(w.get('[data-testid=va-total_rehab]').text()).toBe('$1,000.00')
    expect(w.get('[data-testid=va-cash_out]').text()).toBe('Unavailable')
    expect(w.text()).toContain('before payoff and closing costs')
    expect(w.get('[data-testid=va-refi-pointer]').text()).toContain('Refinance section')
    expect(w.findAll('[data-testid=va-warnings] li')).toHaveLength(2)
  })

  describe('rate vs level preset note', () => {
    const note = (w: Awaited<ReturnType<typeof mountStep>>['w']) => w.find('[data-testid=rate-mismatch]')
    it('appears after level changes from Light/20 to Heavy; button sends only the rate', async () => {
      const { w, store } = await mountStep({ value_add: { rehab_level: 'Light', rehab_rate_per_sqft: 20 } })
      expect(note(w).exists()).toBe(false)
      await w.get('input[value=Heavy]').setValue()
      await store.flush()
      expect(note(w).text()).toContain('Entered rate $20 per sq ft differs from the Heavy preset ($65)')
      expect(note(w).text()).toContain('The rate you entered is what the calculation uses.')
      update.mockClear()
      await w.get('[data-testid=use-preset-rate]').trigger('click')
      await store.flush()
      expect(sent()).toEqual([{ value_add: { rehab_rate_per_sqft: 65 } }])
      expect(note(w).exists()).toBe(false)
    })
    it('no note when rate equals the level preset (Light/20, Medium/37.5); Medium with 20 shows it', async () => {
      expect((await mountStep({ value_add: { rehab_level: 'Light', rehab_rate_per_sqft: 20 } })).w.find('[data-testid=rate-mismatch]').exists()).toBe(false)
      expect((await mountStep({ value_add: { rehab_level: 'Medium', rehab_rate_per_sqft: 37.5 } })).w.find('[data-testid=rate-mismatch]').exists()).toBe(false)
      expect((await mountStep({ value_add: { rehab_level: 'Medium', rehab_rate_per_sqft: 20 } })).w.find('[data-testid=rate-mismatch]').exists()).toBe(true)
    })
    it('no note when level or rate unknown', async () => {
      expect((await mountStep({ value_add: { rehab_rate_per_sqft: 20 } })).w.find('[data-testid=rate-mismatch]').exists()).toBe(false)
      expect((await mountStep({ value_add: { rehab_level: 'Heavy', rehab_rate_per_sqft: null } })).w.find('[data-testid=rate-mismatch]').exists()).toBe(false)
    })
    it('custom rate shows informational note only; nothing is sent', async () => {
      const { w, store } = await mountStep({ value_add: { rehab_level: 'Light', rehab_rate_per_sqft: 22 } })
      expect(note(w).exists()).toBe(true)
      await store.flush()
      expect(sent()).toEqual([])
    })
  })
})
