import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'
import { describe, expect, it, vi } from 'vitest'

import DealSettingsView from '../DealSettingsView.vue'
import ImportView from '../ImportView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getCriteriaDefaults: vi.fn<typeof import('@/api/client').getCriteriaDefaults>(async () => ({ monthly_cash_flow_target: null, dscr_target: null, built_in: { monthly_cash_flow_target: 300, dscr_target: 1.2 }, updated_at: null })),
}))

const router = () => createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<i />' } }] })

describe('Deal settings and Import anatomy (Phase 30b)', () => {
  it('Deal settings uses PrimeVue controls and a lede', async () => {
    const w = mount(DealSettingsView, { global: { plugins: [router(), PrimeVue] } })
    await flushPromises()
    expect(w.find('.page-lede').exists()).toBe(true)
    expect(w.findAll('a').find((a) => a.text() === 'Back to Deals')?.classes()).toContain('p-button')
    expect(w.get('#ds-dscr_target').classes()).toContain('p-inputtext')
    expect(w.get('[data-testid="save-defaults"]').classes()).toContain('p-button')
    expect(w.get('[data-testid="reset-dscr_target"]').classes()).toContain('p-button')
  })

  it('Import has a lede and the importer is a card', () => {
    const w = mount(ImportView, { global: { plugins: [router(), PrimeVue] } })
    expect(w.find('.page-lede').exists()).toBe(true)
    expect(w.get('[data-testid="crm-import"]').classes()).toContain('import-card')
  })
})
