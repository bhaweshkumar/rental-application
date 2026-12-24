import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, type EvaluationSummary } from '@/api/client'
import HomeView from '../HomeView.vue'
import PropertiesView from '../PropertiesView.vue'
import EvaluateNewView from '../EvaluateNewView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  createEvaluation: vi.fn<typeof import('@/api/client').createEvaluation>(),
  duplicateEvaluation: vi.fn<typeof import('@/api/client').duplicateEvaluation>(),
  getLocalMetrics: vi.fn<typeof import('@/api/client').getLocalMetrics>(),
}))
import { createEvaluation, duplicateEvaluation, getLocalMetrics, listEvaluations } from '@/api/client'

const item = (id: string, complete: boolean, step = 'income'): EvaluationSummary => ({
  id, name: `N-${id}`, address: `Addr ${id}`, current_step: step, complete, updated_at: null, revision: 1,
})

async function render(view: object, path = '/') {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: Stub },
      { path: '/evaluate/new', component: Stub },
      { path: '/properties', component: Stub },
      { path: '/evaluations/:id/:step', component: Stub },
    ],
  })
  await router.push(path)
  const wrapper = mount(view, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return { wrapper, router }
}

beforeEach(() => {
  vi.mocked(listEvaluations).mockReset()
  vi.mocked(createEvaluation).mockReset()
  vi.mocked(duplicateEvaluation).mockReset()
  vi.mocked(getLocalMetrics).mockReset().mockResolvedValue({})
})

describe('HomeView', () => {
  it('empty state: no resume, primary action visible, counts zero', async () => {
    vi.mocked(listEvaluations).mockResolvedValue({ items: [], counts: { total: 0, incomplete: 0 } })
    const { wrapper } = await render(HomeView)
    expect(wrapper.text()).toContain('Evaluate a property')
    expect(wrapper.text()).toContain('No evaluations yet')
    expect(wrapper.text()).not.toContain('Resume evaluation')
    expect(wrapper.get('[data-testid=count-total]').text()).toBe('0')
  })

  it('shows counts, resume to latest incomplete at its current step, max 5 recent', async () => {
    const items = [item('1', true), item('2', false, 'expenses'), ...['3', '4', '5', '6', '7'].map((i) => item(i, true))]
    vi.mocked(listEvaluations).mockResolvedValue({ items, counts: { total: 7, incomplete: 1 } })
    const { wrapper } = await render(HomeView)
    expect(wrapper.get('[data-testid=count-incomplete]').text()).toBe('1')
    expect(wrapper.get('[data-testid=count-complete]').text()).toBe('6')
    expect(wrapper.findAll('section li')).toHaveLength(5)
    expect(wrapper.findAll('a').find((a) => a.text() === 'Resume evaluation')!.attributes('href')).toBe('/evaluations/2/expenses')
  })

  it('no resume link when all complete', async () => {
    vi.mocked(listEvaluations).mockResolvedValue({ items: [item('1', true)], counts: { total: 1, incomplete: 0 } })
    const { wrapper } = await render(HomeView)
    expect(wrapper.text()).not.toContain('Resume evaluation')
  })

  it('error state with Retry', async () => {
    vi.mocked(listEvaluations).mockRejectedValueOnce(new ApiError(0, 'NETWORK', 'Could not reach the server.'))
    const { wrapper } = await render(HomeView)
    expect(wrapper.get('[role=alert]').text()).toContain('Could not reach the server.')
    vi.mocked(listEvaluations).mockResolvedValue({ items: [], counts: { total: 0, incomplete: 0 } })
    await wrapper.findAll('button').find((b) => b.text() === 'Retry')!.trigger('click')
    await flushPromises()
    expect(wrapper.find('[role=alert]').exists()).toBe(false)
    expect(wrapper.text()).toContain('No evaluations yet')
  })
})

describe('PropertiesView', () => {
  it('lists with resume links and duplicates via the API then refreshes', async () => {
    vi.mocked(listEvaluations).mockResolvedValue({ items: [item('1', false, 'financing')], counts: { total: 1, incomplete: 1 } })
    const { wrapper } = await render(PropertiesView, '/properties')
    expect(wrapper.get('a[aria-label="Resume N-1"]').attributes('href')).toBe('/evaluations/1/financing')
    expect(wrapper.text()).toContain('Incomplete')
    vi.mocked(duplicateEvaluation).mockResolvedValue({ id: '2' } as never)
    vi.mocked(listEvaluations).mockResolvedValue({
      items: [item('2', false), item('1', false, 'financing')], counts: { total: 2, incomplete: 2 },
    })
    await wrapper.get('button[aria-label="Duplicate N-1"]').trigger('click')
    await flushPromises()
    expect(duplicateEvaluation).toHaveBeenCalledWith('1')
    expect(wrapper.findAll('li')).toHaveLength(2)
  })

  it('shows duplicate failure', async () => {
    vi.mocked(listEvaluations).mockResolvedValue({ items: [item('1', true)], counts: { total: 1, incomplete: 0 } })
    const { wrapper } = await render(PropertiesView, '/properties')
    vi.mocked(duplicateEvaluation).mockRejectedValue(new ApiError(404, 'NOT_FOUND', 'Evaluation not found'))
    await wrapper.get('button[aria-label="Duplicate N-1"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[role=alert]').text()).toContain('Evaluation not found')
  })
})

describe('EvaluateNewView', () => {
  it('blocks empty submit with linked field errors', async () => {
    const { wrapper } = await render(EvaluateNewView, '/evaluate/new')
    await wrapper.get('form').trigger('submit')
    expect(createEvaluation).not.toHaveBeenCalled()
    expect(wrapper.get('#eval-name').attributes('aria-describedby')).toBe('eval-name-err')
    expect(wrapper.get('#eval-address').attributes('aria-describedby')).toBe('eval-address-err')
    expect(wrapper.get('#eval-name-err').text()).toContain('name')
  })

  it('creates then routes to step 1', async () => {
    vi.mocked(createEvaluation).mockResolvedValue({ id: 'new1' } as never)
    const { wrapper, router } = await render(EvaluateNewView, '/evaluate/new')
    await wrapper.get('#eval-name').setValue(' Duplex ')
    await wrapper.get('#eval-address').setValue('1 Main St')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(createEvaluation).toHaveBeenCalledWith({ name: 'Duplex', address: '1 Main St' })
    expect(router.currentRoute.value.path).toBe('/evaluations/new1/property')
  })

  it('shows server error and stays on the form', async () => {
    vi.mocked(createEvaluation).mockRejectedValue(new ApiError(0, 'NETWORK', 'Could not reach the server.'))
    const { wrapper, router } = await render(EvaluateNewView, '/evaluate/new')
    await wrapper.get('#eval-name').setValue('a')
    await wrapper.get('#eval-address').setValue('b')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.get('[role=alert]').text()).toContain('Could not reach')
    expect(router.currentRoute.value.path).toBe('/evaluate/new')
  })
})
