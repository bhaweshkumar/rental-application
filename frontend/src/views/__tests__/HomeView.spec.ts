import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  getLocalMetrics: vi.fn<typeof import('@/api/client').getLocalMetrics>(),
}))
import { getLocalMetrics, listEvaluations } from '@/api/client'
import HomeView from '../HomeView.vue'

describe('HomeView links', () => {
  it('encodes the deal id in resume and recent links', async () => {
    const id = 'a/b c?x'
    vi.mocked(getLocalMetrics).mockResolvedValue({})
    vi.mocked(listEvaluations).mockResolvedValue({ items: [
      { id, name: 'Odd', address: '', current_step: 'income', complete: false, updated_at: null, revision: 1 },
    ], counts: { total: 1, incomplete: 1 } })
    setActivePinia(createPinia())
    const Stub = { template: '<p>x</p>' }
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: Stub }] })
    await router.push('/')
    const w = mount(HomeView, { global: { plugins: [router, PrimeVue] } })
    await flushPromises()
    const hrefs = w.findAll('a').map((a) => a.attributes('href'))
    expect(hrefs).toContain('/app/deals/a%2Fb%20c%3Fx/income')
    expect(w.find('.table-wrap').attributes()).toMatchObject({ tabindex: '0', role: 'region', 'aria-label': 'Local metrics scroll area' })
    expect(w.find('.table-wrap').exists()).toBe(true) // metrics table scrolls inside its own clip
  })
})
