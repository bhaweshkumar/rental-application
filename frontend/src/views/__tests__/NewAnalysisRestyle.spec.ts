import { readFileSync } from 'node:fs'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'
import { describe, expect, it, vi } from 'vitest'

import EvaluateNewView from '../EvaluateNewView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listStrategies: vi.fn<typeof import('@/api/client').listStrategies>(async () => [{ name: 'ltr', label: 'Long-term rental', enabled: true }]),
}))

describe('New analysis anatomy (Phase 30b)', () => {
  it('has a lede, a form card, full-width fields and a link-button to Quick verdict', async () => {
    setActivePinia(createPinia())
    const Stub = { template: '<p>x</p>' }
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: Stub }, { path: '/app/deals/quick', component: Stub }] })
    await router.push('/')
    const w = mount(EvaluateNewView, { global: { plugins: [router, PrimeVue] } })
    await flushPromises()
    expect(w.findAll('h1')).toHaveLength(1)
    expect(w.find('.page-lede').exists()).toBe(true)
    expect(w.find('form.form-card').exists()).toBe(true)
    expect(w.findAll('.field')).toHaveLength(2)
    expect(w.get('[data-testid="quick-link"]').classes()).toContain('p-button')
    const css = readFileSync(`${process.cwd()}/src/components/StrategyPicker.vue`, 'utf8')
    expect(css).toContain('var(--control-height)')
  })
})
