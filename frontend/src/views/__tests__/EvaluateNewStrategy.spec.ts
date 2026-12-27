import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import EvaluateNewView from '../EvaluateNewView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listStrategies: vi.fn<typeof import('@/api/client').listStrategies>(),
  createEvaluation: vi.fn<typeof import('@/api/client').createEvaluation>(),
}))
import { createEvaluation, listStrategies } from '@/api/client'

async function render() {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/app/deals/new', component: Stub }, { path: '/app/deals/:id/:step', component: Stub }],
  })
  await router.push('/app/deals/new')
  const wrapper = mount(EvaluateNewView, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return wrapper
}

describe('EvaluateNewView strategy picker', () => {
  beforeEach(() => vi.resetAllMocks())

  it('renders four cards from the API with only ltr selectable, and creates an ltr evaluation', async () => {
    vi.mocked(listStrategies).mockResolvedValue([
      { name: 'ltr', label: 'Long-term rental', enabled: true },
      { name: 'flip', label: 'Flip', enabled: false },
      { name: 'wholesale', label: 'Wholesale', enabled: false },
      { name: 'str', label: 'Short-term rental', enabled: false },
    ])
    vi.mocked(createEvaluation).mockResolvedValue({ id: 'n1' } as never)
    const wrapper = await render()
    const cards = wrapper.findAll('[role=radio]')
    expect(cards.map((c) => c.attributes('aria-disabled'))).toEqual([undefined, 'true', 'true', 'true'])
    await wrapper.get('#eval-name').setValue('A')
    await wrapper.get('#eval-address').setValue('1 Main')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(createEvaluation).toHaveBeenCalledWith({ name: 'A', address: '1 Main' })
  })

  it('makes the Short-term rental card selectable and creates an str evaluation (REQ-1201)', async () => {
    vi.mocked(listStrategies).mockResolvedValue([
      { name: 'ltr', label: 'Long-term rental', enabled: true },
      { name: 'flip', label: 'Flip', enabled: true },
      { name: 'wholesale', label: 'Wholesale', enabled: true },
      { name: 'str', label: 'Short-term rental', enabled: true },
    ])
    vi.mocked(createEvaluation).mockResolvedValue({ id: 'n1' } as never)
    const wrapper = await render()
    const cards = wrapper.findAll('[role=radio]')
    expect(cards.map((c) => c.attributes('aria-disabled'))).toEqual([undefined, undefined, undefined, undefined])
    await cards[3]!.trigger('click')
    await wrapper.get('#eval-name').setValue('A')
    await wrapper.get('#eval-address').setValue('1 Main')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(createEvaluation).toHaveBeenCalledWith({ name: 'A', address: '1 Main', strategy: 'str' })
  })

  it.each([
    ['fails', () => vi.mocked(listStrategies).mockRejectedValue(new Error('x'))],
    ['is empty', () => vi.mocked(listStrategies).mockResolvedValue([])],
  ])('shows a notice and still creates a long-term rental when the strategy list %s', async (_n, arrange) => {
    arrange()
    vi.mocked(createEvaluation).mockResolvedValue({ id: 'n1' } as never)
    const wrapper = await render()
    expect(wrapper.find('[role=radiogroup]').exists()).toBe(false)
    expect(wrapper.get('[data-testid=strategy-notice]').text()).toBe('Strategy list unavailable. Creating a long-term rental.')
    await wrapper.get('#eval-name').setValue('A')
    await wrapper.get('#eval-address').setValue('1 Main')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(createEvaluation).toHaveBeenCalledWith({ name: 'A', address: '1 Main' })
  })
})
