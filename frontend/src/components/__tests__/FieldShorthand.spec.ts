import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import { useEvaluationStore } from '@/stores/evaluation'
import FinancingStep from '../steps/FinancingStep.vue'
import IncomeStep from '../steps/IncomeStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
}))
import { updateEvaluation } from '@/api/client'

async function typed(comp: object, id: string, v: string) {
  setActivePinia(createPinia())
  vi.mocked(updateEvaluation).mockReset()
  const store = useEvaluationStore()
  store.load({ id: 'e1', name: 'Oak', current_step: 'income', revision: 1, inputs: { financing: { purchase_mode: 'financed' } }, results: {} })
  const w = mount(comp, { global: { plugins: [PrimeVue] }, attachTo: document.body })
  await flushPromises()
  const el = w.get(`#${id}`)
  await el.setValue(v)
  await el.trigger('blur')
  await flushPromises()
  return { w, store, input: el.element as HTMLInputElement }
}

describe('shorthand entry in fields (REQ-603)', () => {
  it('currency field: 1.1m is stored as exactly 1100000 and shown plain', async () => {
    const { store, input } = await typed(IncomeStep, 'f-income-monthly_rent', '1.1m')
    expect(input.value).toBe('1100000')
    expect(store.draft.income).toMatchObject({ monthly_rent: 1100000 })
  })
  it('currency field: 1k1 keeps the validation error', async () => {
    const { w, store } = await typed(IncomeStep, 'f-income-monthly_rent', '1k1')
    expect(w.get('.field-error').text()).toContain('Enter a number')
    expect((store.draft.income as { monthly_rent?: number } | undefined)?.monthly_rent ?? null).toBeNull()
  })
  it('percent field rejects 5k', async () => {
    const { w, input } = await typed(FinancingStep, 'f-financing-interest_rate_pct', '5k')
    expect(input.value).toBe('5k')
    expect(w.find('.field-error').exists()).toBe(true)
  })
})
