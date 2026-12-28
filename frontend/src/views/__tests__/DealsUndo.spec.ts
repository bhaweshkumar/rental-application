import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, h } from 'vue'

import { ApiError, type EvaluationSummary } from '@/api/client'
import UndoToast from '@/components/UndoToast.vue'
import { useUndoToast } from '@/composables/useUndoToast'
import DealsView from '../DealsView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  archiveEvaluation: vi.fn<typeof import('@/api/client').archiveEvaluation>(),
  unarchiveEvaluation: vi.fn<typeof import('@/api/client').unarchiveEvaluation>(),
  setEvaluationStatus: vi.fn<typeof import('@/api/client').setEvaluationStatus>(),
}))
import { archiveEvaluation, listEvaluations, setEvaluationStatus, unarchiveEvaluation } from '@/api/client'

const item = (id: string, status: EvaluationSummary['status'] = 'analysis'): EvaluationSummary => ({
  id, name: `N-${id}`, address: null, current_step: 'income', complete: false, updated_at: null, revision: 1, archived: false, status,
})
const list = (...items: EvaluationSummary[]) => ({ items, counts: { total: items.length, incomplete: items.length } })

async function render() {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: Stub }, { path: '/app/deals/new', component: Stub }, { path: '/app/deals/:id/:step', component: Stub }] })
  await router.push('/')
  const Host = defineComponent({ render: () => h('div', [h(DealsView), h(UndoToast)]) })
  const w = mount(Host, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => {
  for (const f of [listEvaluations, archiveEvaluation, unarchiveEvaluation, setEvaluationStatus]) vi.mocked(f).mockReset()
})
afterEach(() => useUndoToast().dismiss())

describe('DealsView undo toast', () => {
  it('archive shows a toast; Undo unarchives and shows its own result', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a')))
    vi.mocked(archiveEvaluation).mockResolvedValue({} as never)
    vi.mocked(unarchiveEvaluation).mockResolvedValue({} as never)
    const w = await render()
    await w.get('[data-testid="archive-a"]').trigger('click')
    await flushPromises()
    expect(w.get('[data-testid="undo-toast"]').text()).toContain('N-a archived.')
    expect(w.get('[data-testid="archive-announcement"]').text()).toBe('N-a archived.')
    const live = w.findAll('[role=status]').filter((e) => e.attributes('aria-live') !== 'off' && e.text().includes('N-a archived.'))
    expect(live.map((e) => e.attributes('data-testid'))).toEqual(['archive-announcement'])
    await w.get('[data-testid="undo-toast-undo"]').trigger('click')
    await flushPromises()
    expect(unarchiveEvaluation).toHaveBeenCalledWith('a')
    expect(w.get('[data-testid="undo-toast"]').text()).toContain('N-a restored to your active evaluations.')
  })

  it('status change shows a toast; Undo restores the previous status', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a', 'analysis')))
    vi.mocked(setEvaluationStatus).mockResolvedValue({} as never)
    const w = await render()
    const sel = w.get('[data-testid="status-a"]')
    await sel.setValue('closed')
    await flushPromises()
    expect(w.get('[data-testid="undo-toast"]').text()).toContain('N-a moved to Closed.')
    await w.get('[data-testid="undo-toast-undo"]').trigger('click')
    await flushPromises()
    expect(vi.mocked(setEvaluationStatus).mock.calls.at(-1)?.[1]).toBe('analysis')
    expect(w.get('[data-testid="undo-toast"]').text()).toContain('N-a moved back to Analysis.')
  })

  it('status change with a Strategy filter and a sort active moves the row and shows the undo toast', async () => {
    const s = (id: string, status: EvaluationSummary['status'], strategy: string) => ({ ...item(id, status), strategy })
    vi.mocked(listEvaluations)
      .mockResolvedValueOnce(list(s('a', 'analysis', 'ltr'), s('b', 'analysis', 'ltr'), s('c', 'analysis', 'flip')))
      .mockResolvedValueOnce(list(s('a', 'closed', 'ltr'), s('b', 'analysis', 'ltr'), s('c', 'analysis', 'flip')))
    vi.mocked(setEvaluationStatus).mockResolvedValue({} as never)
    const w = await render()
    await w.get('[data-testid="deals-strategy-filter"]').setValue('ltr')
    const analysis = () => w.get('[data-testid="section-analysis"]')
    await analysis().findAll('th')[0]!.trigger('click')
    await analysis().findAll('th')[0]!.trigger('click') // descending
    expect(analysis().findAll('tbody tr').map((r) => r.find('strong').text())).toEqual(['N-b', 'N-a'])
    await w.get('[data-testid="status-a"]').setValue('closed')
    await flushPromises()
    expect(w.get('[data-testid="section-closed"]').text()).toContain('N-a')
    expect(analysis().findAll('tbody tr').map((r) => r.find('strong').text())).toEqual(['N-b'])
    expect(w.get('[data-testid="undo-toast"]').text()).toContain('N-a moved to Closed.')
  })

  it('failed undo shows the error', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a')))
    vi.mocked(archiveEvaluation).mockResolvedValue({} as never)
    vi.mocked(unarchiveEvaluation).mockRejectedValue(new ApiError(500, 'INTERNAL', 'Server said no', []))
    const w = await render()
    await w.get('[data-testid="archive-a"]').trigger('click')
    await flushPromises()
    await w.get('[data-testid="undo-toast-undo"]').trigger('click')
    await flushPromises()
    expect(w.get('[data-testid="undo-toast"]').text()).toContain('Server said no')
  })

  it('no toast when the original action fails', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a')))
    vi.mocked(archiveEvaluation).mockRejectedValue(new Error('x'))
    const w = await render()
    await w.get('[data-testid="archive-a"]').trigger('click')
    await flushPromises()
    expect(w.find('[data-testid="undo-toast"]').exists()).toBe(false)
  })
})
