import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { EvaluationSummary, PipelineStatus } from '@/api/client'
import DealsView from '../DealsView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  convertDealToProperty: vi.fn<typeof import('@/api/client').convertDealToProperty>(),
}))
import { ApiError, convertDealToProperty, listEvaluations } from '@/api/client'

const item = (id: string, status: PipelineStatus): EvaluationSummary => ({ id, name: `N-${id}`, address: null, current_step: 'income', complete: false, updated_at: null, revision: 1, archived: false, status })
const list = (items: EvaluationSummary[]) => ({ items, counts: { total: items.length, incomplete: items.length } }) as never

async function render(items: EvaluationSummary[]) {
  vi.mocked(listEvaluations).mockResolvedValue(list(items))
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({ history: createMemoryHistory(), routes: ['/', '/app/deals/compare', '/app/deals/import', '/app/deals/settings', '/app/deals/new', '/app/deals/:id/:step', '/app/listings/:propertyId'].map((path) => ({ path, name: path === '/app/listings/:propertyId' ? 'property-detail' : undefined, component: Stub })) })
  await router.push('/')
  const w = mount(DealsView, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return { w, router }
}
const convertBtn = (w: Awaited<ReturnType<typeof render>>['w'], id: string) => w.find(`[data-testid=convert-${id}]`)
beforeEach(() => vi.resetAllMocks())

describe('Convert a closed deal to a property (REQ-3103)', () => {
  it('shows Convert only on closed deals', async () => {
    const { w } = await render([item('a', 'closed'), item('b', 'analysis'), item('c', 'under_contract')])
    expect(convertBtn(w, 'a').exists()).toBe(true)
    expect(convertBtn(w, 'b').exists()).toBe(false)
    expect(convertBtn(w, 'c').exists()).toBe(false)
    expect(w.find('[data-testid=section-closed] .table-wrap').exists()).toBe(true) // scroll clip so the table never widens the page
    const wrap = w.find('[data-testid=section-closed] .table-wrap')
    expect(wrap.attributes()).toMatchObject({ tabindex: '0', role: 'region', 'aria-label': 'Closed evaluations scroll area' }) // keyboard-scrollable, distinct name per section
    expect(convertBtn(w, 'a').attributes('aria-label')).toBe('Convert to property: N-a') // accessible name starts with the visible label (WCAG 2.5.3)
  })

  it('converts and opens the new property', async () => {
    vi.mocked(convertDealToProperty).mockResolvedValue({ id: 'p9', units: [] } as never)
    const { w, router } = await render([item('a', 'closed')])
    await convertBtn(w, 'a').trigger('click')
    await flushPromises()
    expect(convertDealToProperty).toHaveBeenCalledWith('a')
    expect(router.currentRoute.value.fullPath).toBe('/app/listings/p9')
  })

  it('opens the existing property when the deal was already converted', async () => {
    vi.mocked(convertDealToProperty).mockRejectedValue(new ApiError(409, 'ALREADY_CONVERTED', 'x', [{ code: 'ALREADY_CONVERTED', property_id: 'p7' } as never]))
    const { w, router } = await render([item('a', 'closed')])
    await convertBtn(w, 'a').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/app/listings/p7')
  })

  it('shows an error and stays put when conversion fails', async () => {
    vi.mocked(convertDealToProperty).mockRejectedValue(new ApiError(422, 'TOO_MANY_UNITS', 'Too many units'))
    const { w, router } = await render([item('a', 'closed')])
    await convertBtn(w, 'a').trigger('click')
    await flushPromises()
    expect(w.get('[role=alert]').text()).toContain('Too many units')
    expect(router.currentRoute.value.fullPath).toBe('/')
  })
})
