import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, type EvaluationSummary, type PipelineStatus } from '@/api/client'
import PropertiesView from '../PropertiesView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  setEvaluationStatus: vi.fn<typeof import('@/api/client').setEvaluationStatus>(),
}))
import { listEvaluations, setEvaluationStatus } from '@/api/client'

const item = (id: string, status: PipelineStatus, archived = false): EvaluationSummary => ({
  id, name: `N-${id}`, address: null, current_step: 'income', complete: false, updated_at: null, revision: 1, archived, status,
})
const list = (...items: EvaluationSummary[]) => ({
  items,
  counts: {
    total: items.length,
    incomplete: items.length,
    by_status: { analysis: 0, under_contract: 0, closed: 0, rejected: 0, ...Object.fromEntries(
      ['analysis', 'under_contract', 'closed', 'rejected'].map((s) => [s, items.filter((i) => i.status === s).length]),
    ) } as Record<PipelineStatus, number>,
  },
})

async function render() {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: Stub }, { path: '/compare', component: Stub }, { path: '/evaluate/new', component: Stub }, { path: '/evaluations/:id/:step', component: Stub }] })
  await router.push('/')
  const w = mount(PropertiesView, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => {
  vi.mocked(listEvaluations).mockReset()
  vi.mocked(setEvaluationStatus).mockReset()
})

describe('PropertiesView pipeline', () => {
  it('groups into four ordered sections with counts and empty text', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a', 'closed'), item('b', 'analysis'), item('c', 'analysis')))
    const w = await render()
    expect(w.findAll('h3').map((h) => h.text())).toEqual(['Analysis (2)', 'Under Contract (0)', 'Closed (1)', 'Rejected (0)'])
    expect(w.get('[data-testid="section-under_contract"]').text()).toContain('No evaluations in Under Contract.')
    expect(w.get('[data-testid="section-closed"]').text()).toContain('N-a')
    expect(w.get('[data-testid="section-analysis"]').findAll('li')).toHaveLength(2)
  })

  it('changing status calls the route, reloads, and announces old and new labels', async () => {
    vi.mocked(listEvaluations).mockResolvedValueOnce(list(item('a', 'analysis'))).mockResolvedValueOnce(list(item('a', 'closed')))
    vi.mocked(setEvaluationStatus).mockResolvedValue({} as never)
    const w = await render()
    const sel = w.get('[data-testid="status-a"]')
    expect(sel.attributes('aria-label')).toBe('Status of N-a')
    await sel.setValue('closed')
    await flushPromises()
    expect(setEvaluationStatus).toHaveBeenCalledWith('a', 'closed', expect.any(String))
    expect(w.get('[data-testid="section-closed"]').text()).toContain('N-a')
    expect(w.get('[data-testid="archive-announcement"]').text()).toBe('N-a moved from Analysis to Closed.')
  })

  it('failure shows an error and restores the selector', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a', 'analysis')))
    vi.mocked(setEvaluationStatus).mockRejectedValue(new ApiError(409, 'EVALUATION_ARCHIVED', 'Archived'))
    const w = await render()
    const sel = w.get('[data-testid="status-a"]')
    await sel.setValue('rejected')
    await flushPromises()
    expect(w.get('[role=alert]').text()).toContain('Archived')
    expect((sel.element as HTMLSelectElement).value).toBe('analysis')
  })

  it('archived view shows status as read-only text', async () => {
    vi.mocked(listEvaluations).mockResolvedValueOnce(list()).mockResolvedValueOnce(list(item('z', 'under_contract', true)))
    const w = await render()
    await w.get('[data-testid="archived-toggle"]').trigger('click')
    await flushPromises()
    expect(w.find('[data-testid="status-z"]').exists()).toBe(false)
    expect(w.text()).toContain('Status: Under Contract')
  })
})
