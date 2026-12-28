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
}))
import { listEvaluations } from '@/api/client'

const item = (id: string): EvaluationSummary => ({ id, name: `N-${id}`, address: null, current_step: 'income', complete: false, updated_at: null, revision: 1, archived: false, status: 'analysis' as PipelineStatus })
const list = (items: EvaluationSummary[]) => ({ items, counts: { total: items.length, incomplete: items.length } }) as never

async function render() {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({ history: createMemoryHistory(), routes: ['/', '/app/deals/compare', '/app/deals/import', '/app/deals/settings', '/app/deals/new', '/app/deals/:id/:step'].map((path) => ({ path, component: Stub })) })
  await router.push('/')
  const w = mount(DealsView, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => vi.mocked(listEvaluations).mockReset())

describe('Deals screen anatomy (Phase 30b, REQ-3005)', () => {
  it('has one h1, a lede, link-buttons for the sub-pages and full-size toolbar buttons', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list([item('a')]))
    const w = await render()
    expect(w.findAll('h1')).toHaveLength(1)
    expect(w.find('.page-lede').exists()).toBe(true)
    for (const name of ['Compare evaluations', 'Import from CRM', 'Deal settings']) {
      const a = w.findAll('a').find((x) => x.text() === name)
      expect(a?.classes() ?? [`missing ${name}`]).toContain('p-button')
    }
    expect(w.text()).not.toContain(' | ')
    expect(w.find('.top-actions [data-testid="archived-toggle"]').exists()).toBe(true)
    expect(w.findAll('a').find((x) => x.text() === 'Compare evaluations')?.classes()).toContain('p-button-secondary')
    expect(w.get('[data-testid="archived-toggle"]').classes()).not.toContain('p-button-sm')
  })

  it('puts search and filters in a DataToolbar and styles every select', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list([item('a')]))
    const w = await render()
    expect(w.find('.data-toolbar [data-testid="deals-search"]').exists()).toBe(true)
    expect(w.get('[data-testid="deals-strategy-filter"]').classes()).toContain('ui-select')
    expect(w.get('[data-testid="status-a"]').classes()).toContain('ui-select')
  })

  it('shows EmptyState for no evaluations and for an empty pipeline section', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list([item('a')]))
    const w = await render()
    expect(w.get('[data-testid="section-under_contract"]').find('.empty-state').exists()).toBe(true)
    vi.mocked(listEvaluations).mockResolvedValue(list([]))
    const none = await render()
    expect(none.find('.empty-state').text()).toContain('No evaluations yet')
    expect(none.find('.empty-state a').text()).toBe('Evaluate a property')
  })
})
