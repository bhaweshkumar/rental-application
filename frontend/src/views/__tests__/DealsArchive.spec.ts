import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, type EvaluationSummary } from '@/api/client'
import DealsView from '../DealsView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  archiveEvaluation: vi.fn<typeof import('@/api/client').archiveEvaluation>(),
  unarchiveEvaluation: vi.fn<typeof import('@/api/client').unarchiveEvaluation>(),
}))
import { archiveEvaluation, listEvaluations, unarchiveEvaluation } from '@/api/client'

const item = (id: string, archived = false): EvaluationSummary => ({
  id, name: `N-${id}`, address: null, current_step: 'income', complete: false, updated_at: null, revision: 1, archived,
})
const list = (...items: EvaluationSummary[]) => ({ items, counts: { total: items.length, incomplete: items.length } })

async function render() {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: Stub }, { path: '/app/deals/new', component: Stub }, { path: '/app/deals/:id/:step', component: Stub }] })
  await router.push('/')
  const w = mount(DealsView, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => {
  vi.mocked(listEvaluations).mockReset()
  vi.mocked(archiveEvaluation).mockReset()
  vi.mocked(unarchiveEvaluation).mockReset()
})

describe('DealsView archive', () => {
  it('defaults to the active list and archive calls the route, reloads, and announces', async () => {
    vi.mocked(listEvaluations).mockResolvedValueOnce(list(item('a'), item('b'))).mockResolvedValueOnce(list(item('b')))
    vi.mocked(archiveEvaluation).mockResolvedValue({} as never)
    const w = await render()
    expect(listEvaluations).toHaveBeenLastCalledWith(false)
    await w.get('[data-testid="archive-a"]').trigger('click')
    await flushPromises()
    expect(archiveEvaluation).toHaveBeenCalledWith('a')
    expect(w.findAll('tbody tr').map((l) => l.text())).toEqual([expect.stringContaining('N-b')])
    expect(w.get('[data-testid="archive-announcement"]').text()).toBe('N-a archived.')
  })

  it('archived toggle requests archived=true; items are labeled, read-only, and unarchive works', async () => {
    vi.mocked(listEvaluations).mockResolvedValueOnce(list(item('a'))).mockResolvedValueOnce(list(item('z', true))).mockResolvedValueOnce(list())
    vi.mocked(unarchiveEvaluation).mockResolvedValue({} as never)
    const w = await render()
    await w.get('[data-testid="archived-toggle"]').trigger('click')
    await flushPromises()
    expect(listEvaluations).toHaveBeenLastCalledWith(true)
    expect(w.text()).toContain('Archived')
    expect(w.findAll('a').map((a) => a.attributes('href'))).toEqual(['/app/deals/compare', '/app/deals/import', '/app/deals/settings', '/app/deals/z/history'])
    expect(w.text()).not.toContain('Resume')
    await w.get('[data-testid="unarchive-z"]').trigger('click')
    await flushPromises()
    expect(unarchiveEvaluation).toHaveBeenCalledWith('z')
    expect(listEvaluations).toHaveBeenLastCalledWith(true) // stays on the archived view
    expect(w.get('[data-testid="archive-announcement"]').text()).toContain('restored')
    expect(w.text()).toContain('No archived evaluations.')
  })

  it('shows an error when archiving fails', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a')))
    vi.mocked(archiveEvaluation).mockRejectedValue(new ApiError(404, 'NOT_FOUND', 'Evaluation not found'))
    const w = await render()
    await w.get('[data-testid="archive-a"]').trigger('click')
    await flushPromises()
    expect(w.get('[role=alert]').text()).toContain('Evaluation not found')
    expect(w.text()).toContain('N-a')
  })
})
