import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import type { EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import PropertyStep from '../steps/PropertyStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getProviderState: vi.fn<typeof import('@/api/client').getProviderState>().mockRejectedValue(new Error('off')),
}))

const detail = (lead?: Record<string, unknown>): EvaluationDetail => ({
  id: 'e1', name: 'Oak', current_step: 'property', revision: 1,
  inputs: { property: { address: '1 Oak Street', asset_type: 'Single-Family', sq_ft: null, year_built: null, unit_count: null }, provider_sources: {}, ...(lead ? { lead } : {}) },
  results: { missing_fields_by_step: { property: [] } },
})

async function mountStep(d: EvaluationDetail) {
  setActivePinia(createPinia())
  useEvaluationStore().load(d)
  const w = mount(PropertyStep, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => vi.clearAllMocks())

describe('Lead details block (REQ-539)', () => {
  it('shows contact and notes read-only', async () => {
    const w = await mountStep(detail({ source: 'webhook', received_at: '2026-12-24T10:00:00Z', contact_name: 'Dummy Seller', contact_phone: '555-0100', notes: 'call after 5' }))
    const block = w.get('[data-testid=lead-details]')
    expect(block.text()).toContain('Dummy Seller')
    expect(block.text()).toContain('555-0100')
    expect(block.text()).toContain('call after 5')
    expect(block.find('input, textarea').exists()).toBe(false)
    expect(block.attributes('aria-labelledby')).toBe('lead-h')
  })

  it('is absent without a lead', async () => {
    const w = await mountStep(detail())
    expect(w.find('[data-testid=lead-details]').exists()).toBe(false)
  })
})
