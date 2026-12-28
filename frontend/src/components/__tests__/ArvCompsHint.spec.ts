import { beforeEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { useEvaluationStore } from '@/stores/evaluation'
import { FIELDS } from '@/stepFields'
import ArvCompsHint from '../ArvCompsHint.vue'

const accepted = { arv: 412000, low: 398000, high: 425000, confidence: 'medium', comp_count: 4, accepted_at: 'x' }

function mountHint(arv: number | null, comps_accepted: unknown = accepted) {
  const store = useEvaluationStore()
  store.load({ id: 'e1', name: 'Oak', current_step: 'value_add', revision: 1, inputs: { value_add: { arv }, comps_accepted }, results: {} } as never)
  return mount(ArvCompsHint)
}

describe('ArvCompsHint', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('REQ-1805 always links to the comps route of the evaluation', () => {
    const w = mountHint(null, null)
    expect(w.get('[data-testid="arv-comps-link"]').text()).toBe('Estimate ARV from comps')
    expect(w.get('[data-testid="arv-comps-link"]').attributes('href')).toBe('/app/deals/e1/comps')
    expect(w.find('[data-testid="arv-comps-label"]').exists()).toBe(false)
  })

  it('REQ-1805 shows the label only while ARV equals the accepted value', () => {
    expect(mountHint(412000).get('[data-testid="arv-comps-label"]').text()).toBe('From 4 manual comps (range $398,000 to $425,000)')
    setActivePinia(createPinia())
    expect(mountHint(412001).find('[data-testid="arv-comps-label"]').exists()).toBe(false)
  })

  it('REQ-1805 the Rehab and ARV and Wholesale ARV fields carry the link hook', () => {
    expect(FIELDS.value_add.find((f) => f.key === 'arv')?.arvCompsLink).toBe(true)
    expect(FIELDS.wholesale.find((f) => f.key === 'arv')?.arvCompsLink).toBe(true)
  })
})
