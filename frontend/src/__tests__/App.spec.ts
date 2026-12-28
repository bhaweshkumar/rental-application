import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter, type RouteRecordRaw } from 'vue-router'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getLeadNotifications: vi.fn<typeof import('@/api/client').getLeadNotifications>().mockResolvedValue({ unread: 0 }),
  getEvaluation: vi.fn<typeof import('@/api/client').getEvaluation>(),
}))
import { getEvaluation } from '@/api/client'
import { resetDealLabel } from '@/composables/useDealLabel'
import { routes } from '@/router'
import { useEvaluationStore } from '@/stores/evaluation'
import App from '../App.vue'

async function open(path: string) {
  const router = createRouter({ history: createMemoryHistory(), routes: routes.map((r) => ('component' in r ? { ...r, component: { template: '<p>view</p>' } } : r)) as RouteRecordRaw[] })
  await router.push(path)
  await router.isReady()
  const pinia = createPinia()
  setActivePinia(pinia)
  const store = useEvaluationStore()
  const w = mount(App, { global: { plugins: [router, pinia, PrimeVue] } })
  await flushPromises()
  return { w, store }
}

describe('App deal label (REQ-2305)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    resetDealLabel()
    vi.mocked(getEvaluation).mockResolvedValue({ id: 'e1', name: 'Maple St duplex', strategy: 'ltr', current_step: 'income', revision: 1, inputs: {}, results: {} } as never)
  })

  it.each(['sensitivity', 'comps'])('%s fetches the name, shows it in the crumb, and has no PageHeader', async (page) => {
    const { w, store } = await open(`/app/deals/e1/${page}`)
    expect(getEvaluation).toHaveBeenCalledWith('e1')
    expect(w.findAll('nav[aria-label="Breadcrumb"] li')[2]!.text()).toBe('Maple St duplex')
    expect(w.findAll('nav[aria-label="Breadcrumb"] a')[2]!.attributes('href')).toBe('/app/deals/e1/property')
    expect(w.find('.page-header-slot').exists()).toBe(false)
    expect(store.id).toBeNull()
  })

  it('Quick verdict makes no request and has no deal crumb', async () => {
    const { w } = await open('/app/deals/quick')
    expect(getEvaluation).not.toHaveBeenCalled()
    expect(w.findAll('nav[aria-label="Breadcrumb"] li').map((li) => li.text())).toEqual(['Home', 'Deals', 'Quick verdict'])
  })
})
