import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import { ApiError, type EvaluationDetail, type LookupResult, type PropertyFactsData, type ProviderState } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import PropertyStep from '../steps/PropertyStep.vue'
import IncomeStep from '../steps/IncomeStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
  getProviderState: vi.fn<typeof import('@/api/client').getProviderState>(),
  lookupProvider: vi.fn<typeof import('@/api/client').lookupProvider>(),
}))
import * as api from '@/api/client'
const m = vi.mocked(api)

const ON: ProviderState = { configured: true, key_hint: '0000', consent: true, consent_updated_at: 'x' }
const AT = '2026-12-24T10:00:00+00:00'
const meta = { source: 'RentCast', retrieved_at: AT }
const PROP: PropertyFactsData = { formatted_address: 'a', property_type: 'Single Family', bedrooms: 3, bathrooms: 2, square_feet: 1800, year_built: 1990, lot_size: 5000, latest_annual_property_tax: 3600, tax_year: 2025, asset_type_suggestion: 'Single-Family', ...meta }
const full = (over: Partial<PropertyFactsData> = {}): LookupResult => ({
  property: { status: 'available', data: { ...PROP, ...over } },
  rent: { status: 'available', data: { estimate: 2500, range_low: 2300, range_high: 2700, comparable_count: 4, ...meta } },
  value: { status: 'available', data: { estimate: 310000, range_low: 290000, range_high: 330000, comparable_count: 5, ...meta } },
})
const detail = (inputs: Record<string, unknown> = {}, over: Partial<EvaluationDetail> = {}, missing: string[] = []): EvaluationDetail => ({
  id: 'e1', name: 'Oak', current_step: 'property', revision: 1,
  inputs: { property: { address: '1 Oak Street', asset_type: 'Single-Family', sq_ft: 1000, year_built: 2000, unit_count: null }, income: { monthly_rent: null }, expenses: { mode: 'itemized', annual_property_taxes: null }, value_add: { arv: null }, provider_sources: {}, ...inputs },
  results: { missing_fields_by_step: { property: missing } }, ...over,
})

async function mountStep(d = detail(), state: ProviderState | Error = ON) {
  if (state instanceof Error) m.getProviderState.mockRejectedValue(state)
  else m.getProviderState.mockResolvedValue(state)
  const store = useEvaluationStore()
  store.load(d)
  const w = mount(PropertyStep, { global: { plugins: [PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return { w, store }
}
async function run(w: ReturnType<typeof mount>) {
  await w.get('[data-testid=lookup-run]').trigger('click')
  await flushPromises()
}
const sent = () => m.updateEvaluation.mock.calls.map((c) => c[1].inputs).filter((i) => Object.keys(i).length)

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
  m.lookupProvider.mockResolvedValue(full())
  m.updateEvaluation.mockImplementation(async (_id, body) => {
    const t = useEvaluationStore()
    const inputs = JSON.parse(JSON.stringify(t.draft))
    return { ...detail(), inputs, revision: body.expected_revision + 1 }
  })
})

describe('ProviderSuggestions visibility and calls', () => {
  it.each([
    ['no key', { ...ON, configured: false }],
    ['no consent', { ...ON, consent: false }],
    ['hosted', new ApiError(403, 'PROVIDER_LOCAL_ONLY', 'x')],
  ])('hidden with %s', async (_n, state) => {
    const { w } = await mountStep(detail(), state as ProviderState | Error)
    expect(w.find('[data-testid=lookup-run]').exists()).toBe(false)
  })

  it('hidden without a saved address and on archived evaluations', async () => {
    expect((await mountStep(detail({ property: { address: '' } }))).w.find('[data-testid=lookup-run]').exists()).toBe(false)
    setActivePinia(createPinia())
    expect((await mountStep(detail({}, { archived: true }))).w.find('[data-testid=lookup-run]').exists()).toBe(false)
  })

  it('makes no provider lookup until the click, and shows the notice', async () => {
    const { w } = await mountStep()
    expect(m.lookupProvider).not.toHaveBeenCalled()
    expect(w.text()).toContain('sends the saved address to RentCast and uses up to 3 requests')
    await run(w)
    expect(m.lookupProvider).toHaveBeenCalledExactlyOnceWith('1 Oak Street')
  })
})

describe('ProviderSuggestions apply', () => {
  it('empty field: Use this; apply sends the value with its provenance through the normal save', async () => {
    const { w } = await mountStep()
    await run(w)
    const btn = w.get('[data-testid=apply-monthly_rent]')
    expect(btn.text()).toBe('Use this')
    expect(m.updateEvaluation).not.toHaveBeenCalled()
    await btn.trigger('click')
    await flushPromises()
    expect(sent()).toEqual([{ income: { monthly_rent: 2500 }, provider_sources: { monthly_rent: { provider: 'RentCast', retrieved_at: AT, value: 2500, range_low: 2300, range_high: 2700 } } }])
    expect(m.updateEvaluation.mock.calls[0]![1].expected_revision).toBe(1)
  })

  it('saved value: shows both and offers Replace; unsaved default offers Use this', async () => {
    const { w } = await mountStep(detail({ income: { monthly_rent: 2000 } }, {}, ['sq_ft']))
    await run(w)
    expect(w.get('[data-testid=sug-monthly_rent]').text()).toContain('Saved value: $2,000')
    expect(w.get('[data-testid=apply-monthly_rent]').text()).toBe('Replace')
    expect(w.get('[data-testid=sug-year_built]').text()).toContain('Saved value: 2000')
    expect(w.get('[data-testid=apply-year_built]').text()).toBe('Replace')
    expect(w.get('[data-testid=sug-sq_ft]').text()).not.toContain('Saved value')
    expect(w.get('[data-testid=apply-sq_ft]').text()).toBe('Use this')
  })

  it('ARV button wording and as-is explanation', async () => {
    const { w } = await mountStep()
    await run(w)
    expect(w.get('[data-testid=apply-arv]').text()).toBe('Use as ARV (as-is value, not after repair)')
    await w.get('[data-testid=apply-arv]').trigger('click')
    await flushPromises()
    expect(sent()[0]).toMatchObject({ value_add: { arv: 310000 }, provider_sources: { arv: { value: 310000, range_low: 290000 } } })
  })

  it('multi-unit rent is reference only with an explanation', async () => {
    m.lookupProvider.mockResolvedValue(full({ property_type: 'Multi-Family', asset_type_suggestion: null }))
    const { w } = await mountStep(detail({ property: { address: '1 Oak Street', asset_type: '4-Unit', unit_count: 4 } }))
    await run(w)
    expect(w.find('[data-testid=apply-monthly_rent]').exists()).toBe(false)
    expect(w.get('[data-testid=sug-monthly_rent]').text()).toContain('per-unit estimate')
  })

  it('unit count 1 or a suggested single-unit type allows rent', async () => {
    const { w } = await mountStep(detail({ property: { address: '1 Oak Street', asset_type: '2-Unit', unit_count: 1 } }))
    await run(w)
    expect(w.find('[data-testid=apply-monthly_rent]').exists()).toBe(true)
  })

  it('tax needs itemized mode and carries the zero-fill note', async () => {
    const { w } = await mountStep()
    await run(w)
    expect(w.get('[data-testid=sug-annual_property_taxes]').text()).toContain('sets any itemized expense you have not entered to 0')
    setActivePinia(createPinia())
    const other = await mountStep(detail({ expenses: { mode: 'monthly_total', annual_property_taxes: null } }))
    await run(other.w)
    expect(other.w.find('[data-testid=apply-annual_property_taxes]').exists()).toBe(false)
    expect(other.w.get('[data-testid=sug-annual_property_taxes]').text()).toContain('itemized')
  })

  it('unavailable sections show Unavailable, never 0, and no button', async () => {
    m.lookupProvider.mockResolvedValue({
      property: { status: 'unavailable', code: 'not_found', message: 'The provider has no result for this address.' },
      rent: { status: 'available', data: { estimate: null, range_low: null, range_high: null, comparable_count: null, ...meta } },
      value: { status: 'unavailable', code: 'timeout', message: 'The provider did not answer in time.' },
    })
    const { w } = await mountStep()
    await run(w)
    expect(w.text()).toContain('The provider has no result for this address.')
    for (const k of ['sq_ft', 'year_built', 'asset_type', 'monthly_rent', 'annual_property_taxes', 'arv']) {
      expect(w.get(`[data-testid=sug-${k}]`).text()).toContain('Unavailable')
      expect(w.find(`[data-testid=apply-${k}]`).exists()).toBe(false)
    }
    expect(w.get('[data-testid=suggestions]').text()).not.toMatch(/\$0\b/)
  })

  it('a revision conflict behaves as for a typed edit', async () => {
    m.updateEvaluation.mockRejectedValue(new ApiError(409, 'REVISION_CONFLICT', 'c', [{ current_revision: 3 }]))
    const { w, store } = await mountStep()
    await run(w)
    await w.get('[data-testid=apply-sq_ft]').trigger('click')
    await flushPromises()
    expect(store.status).toBe('conflict')
  })
})

describe('source labels', () => {
  const src = { monthly_rent: { provider: 'RentCast', retrieved_at: AT, value: 2500, range_low: 2300, range_high: 2700 } }
  it('shows beside the field with range, then disappears after an edit', async () => {
    const store = useEvaluationStore()
    store.load(detail({ income: { monthly_rent: 2500 }, provider_sources: src }))
    const w = mount(IncomeStep, { global: { plugins: [PrimeVue] } })
    expect(w.get('[data-testid=source-monthly_rent]').text()).toBe('Source: RentCast, 2026-12-24, range $2,300 to $2,700')
    store.setInput('income', 'monthly_rent', 2600)
    await flushPromises()
    expect(w.find('[data-testid=source-monthly_rent]').exists()).toBe(false)
  })

  it('archived evaluations still show labels', async () => {
    const store = useEvaluationStore()
    store.load(detail({ income: { monthly_rent: 2500 }, provider_sources: src }, { archived: true }))
    const w = mount(IncomeStep, { global: { plugins: [PrimeVue] } })
    expect(w.find('[data-testid=source-monthly_rent]').exists()).toBe(true)
  })
})

describe('edit after apply (fix wave 1)', () => {
  const entry = { provider: 'RentCast', retrieved_at: AT, value: 2500 }
  it('edit before save drops the stale provenance from the payload', async () => {
    const store = useEvaluationStore()
    store.load(detail())
    store.patchInputs({ income: { monthly_rent: 2500 }, provider_sources: { monthly_rent: entry } })
    store.setInput('income', 'monthly_rent', 2600)
    await store.flush()
    expect(sent()).toEqual([{ income: { monthly_rent: 2600 } }])
    expect(store.status).toBe('saved')
  })
  it('edit while the apply save is in flight: a failed save retries without the stale provenance', async () => {
    const store = useEvaluationStore()
    store.load(detail())
    m.updateEvaluation.mockReset().mockRejectedValueOnce(new ApiError(0, 'NETWORK', 'x')).mockImplementation(async (_i, b) => ({ ...detail(), revision: b.expected_revision + 1 }))
    store.patchInputs({ income: { monthly_rent: 2500 }, provider_sources: { monthly_rent: entry } })
    const p = store.flush()
    store.setInput('income', 'monthly_rent', 2600)
    await p
    await store.retry()
    expect(m.updateEvaluation.mock.calls.at(-1)![1].inputs).toEqual({ income: { monthly_rent: 2600 } })
    expect(store.status).toBe('saved')
  })
})

describe('fix wave details', () => {
  it('equal value offers Record source; buttons carry an aria-label with the field', async () => {
    const { w } = await mountStep(detail({ property: { address: '1 Oak Street', asset_type: 'Single-Family', sq_ft: 1800, year_built: 2000 } }))
    await run(w)
    expect(w.get('[data-testid=apply-asset_type]').text()).toBe('Record source')
    expect(w.get('[data-testid=apply-sq_ft]').text()).toBe('Record source')
    expect(w.get('[data-testid=apply-year_built]').attributes('aria-label')).toBe('Replace Year built')
    expect(w.get('[data-testid=apply-arv]').attributes('aria-label')).toContain('Use as ARV (as-is value, not after repair)')
  })

  it('unit_count 1 with a multi-family provider type allows rent with a per-unit note', async () => {
    m.lookupProvider.mockResolvedValue(full({ property_type: 'Multi-Family', asset_type_suggestion: null }))
    const { w } = await mountStep(detail({ property: { address: '1 Oak Street', asset_type: '2-Unit', unit_count: 1 } }))
    await run(w)
    expect(w.find('[data-testid=apply-monthly_rent]').exists()).toBe(true)
    expect(w.get('[data-testid=sug-monthly_rent]').text()).toContain('multi-family property; this rent estimate is per unit')
  })

  it('a conflict clears suggestions; overwrite resends provenance only while the field equals the applied value', async () => {
    const conflict = new ApiError(409, 'REVISION_CONFLICT', 'c', [{ current_revision: 3 }])
    m.updateEvaluation.mockRejectedValueOnce(conflict)
    const { w, store } = await mountStep()
    await run(w)
    await w.get('[data-testid=apply-monthly_rent]').trigger('click')
    await flushPromises()
    expect(store.status).toBe('conflict')
    expect(w.find('[data-testid=suggestions]').exists()).toBe(false)
    await store.overwrite()
    expect(m.updateEvaluation.mock.calls.at(-1)![1].inputs).toMatchObject({ provider_sources: { monthly_rent: { value: 2500 } } })

    setActivePinia(createPinia())
    m.updateEvaluation.mockReset().mockRejectedValueOnce(conflict).mockImplementation(async (_i, b) => ({ ...detail(), revision: b.expected_revision + 1 }))
    const second = await mountStep()
    await run(second.w)
    await second.w.get('[data-testid=apply-monthly_rent]').trigger('click')
    await flushPromises()
    second.store.setInput('income', 'monthly_rent', 2600)
    await second.store.overwrite()
    expect(m.updateEvaluation.mock.calls.at(-1)![1].inputs).toEqual({ income: { monthly_rent: 2600 } })
  })

  it('a server provenance mismatch gives a plain message and retry saves the value without it', async () => {
    m.updateEvaluation.mockRejectedValueOnce(new ApiError(422, 'PROVIDER_SOURCE_MISMATCH', 'x', [{ code: 'PROVIDER_SOURCE_MISMATCH', field: 'monthly_rent' }]))
    const store = useEvaluationStore()
    store.load(detail())
    store.patchInputs({ income: { monthly_rent: 2500 }, provider_sources: { monthly_rent: { provider: 'RentCast', retrieved_at: AT, value: 2500 } } })
    await store.flush()
    expect(store.statusText).toContain('source note was dropped')
    await store.retry()
    expect(m.updateEvaluation.mock.calls.at(-1)![1].inputs).toEqual({ income: { monthly_rent: 2500 } })
  })
})
