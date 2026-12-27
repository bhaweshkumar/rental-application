import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter, type RouteRecordRaw } from 'vue-router'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getEvaluation: vi.fn<typeof import('@/api/client').getEvaluation>(),
  getLeadNotifications: vi.fn<() => Promise<{ unread: number }>>().mockResolvedValue({ unread: 0 }),
}))
import { getEvaluation } from '@/api/client'
import App from '@/App.vue'
import { resetDealLabel } from '@/composables/useDealLabel'
import { routes } from '@/router'

const Stub = { template: '<p>v</p>' }
async function mountAt(path: string) {
  const router = createRouter({ history: createMemoryHistory(), routes: routes.map((r) => ('component' in r ? { ...r, component: Stub } : r)) as RouteRecordRaw[] })
  await router.push(path)
  setActivePinia(createPinia())
  const w = mount(App, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return { w, router }
}
const detail = (name: string) => ({ name, strategy: 'ltr' }) as never
const crumb = (w: Awaited<ReturnType<typeof mountAt>>['w']) => w.findAll('nav[aria-label="Breadcrumb"] li')[2]!.text()

beforeEach(() => {
  resetDealLabel()
  vi.mocked(getEvaluation).mockReset()
})

describe('deal label on deep links', () => {
  it('shows the fetched name in header and crumb on history', async () => {
    vi.mocked(getEvaluation).mockResolvedValue(detail('Maple St'))
    const { w } = await mountAt('/app/deals/e1/history')
    expect(w.get('[data-testid="page-title"]').text()).toBe('Maple St')
    expect(crumb(w)).toBe('Maple St')
  })

  it('keeps "Deal" when the fetch fails', async () => {
    vi.mocked(getEvaluation).mockRejectedValue(new Error('x'))
    const { w } = await mountAt('/app/deals/e1/activity')
    expect(w.get('[data-testid="page-title"]').text()).toBe('Deal')
    expect(crumb(w)).toBe('Deal')
  })

  it('does not show the previous deal name after a route change', async () => {
    vi.mocked(getEvaluation).mockResolvedValueOnce(detail('Maple St')).mockReturnValueOnce(new Promise(() => {}))
    const { w, router } = await mountAt('/app/deals/e1/history')
    await router.push('/app/deals/e2/history')
    await flushPromises()
    expect(w.get('[data-testid="page-title"]').text()).toBe('Deal')
    expect(crumb(w)).toBe('Deal')
  })
})
