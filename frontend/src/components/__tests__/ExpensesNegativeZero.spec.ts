import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import { useEvaluationStore } from '@/stores/evaluation'
import ExpensesStep from '../steps/ExpensesStep.vue'

// Intended display change (REQ-601): the shared formatter shows $0.00 where the old local
// Intl formatter showed -$0.00 for a value that rounds to zero.
describe('ExpensesStep suggestion that rounds to zero', () => {
  it('shows $0.00, not -$0.00', async () => {
    setActivePinia(createPinia())
    useEvaluationStore().load({ id: 'e1', name: 'Oak', current_step: 'expenses', revision: 1, inputs: { expenses: { mode: 'monthly_total', total_amount: null, totals: { annual_total: -0.01 } } }, results: {} })
    const w = mount(ExpensesStep, { global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(w.text()).toContain('Suggested from annual total: $0.00 per month')
    expect(w.text()).not.toContain('-$0.00')
  })
})
