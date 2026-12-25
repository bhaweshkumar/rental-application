import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { ApiError, listActivity, listHistory } from '@/api/client'
import ActivityView from '../ActivityView.vue'
import HistoryView from '../HistoryView.vue'

vi.mock('vue-router', () => ({ useRoute: () => ({ params: { id: 'e1' } }) }))
vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listHistory: vi.fn<typeof import('@/api/client').listHistory>(),
  listActivity: vi.fn<typeof import('@/api/client').listActivity>(),
}))
const historyMock = vi.mocked(listHistory)
const activityMock = vi.mocked(listActivity)

// Stub that exposes the link target so tests can assert it without a router.
const stubs = {
  RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' },
  EvaluationTabs: { template: '<nav />' },
}
const mountView = (c: unknown) => mount(c as never, { global: { stubs } })

describe('HistoryView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('lists analyses and decisions, marks outdated records as text', async () => {
    historyMock.mockResolvedValue({
      items: [
        { kind: 'decision', id: 'd1', created_at: '2026-12-21T10:00:00Z', decision_type: 'pursue', status: 'pass', outdated: true },
        { kind: 'analysis', id: 's1', created_at: '2026-12-21T09:00:00Z', status: 'pass', outdated: false },
      ],
      next_offset: null,
      current_revision: 2,
    } as never)
    const w = mountView(HistoryView)
    await flushPromises()
    expect(w.text()).toContain('Decision: Pursue')
    expect(w.text()).toContain('Saved analysis')
    expect(w.findAll('.outdated')).toHaveLength(1)
    expect(w.text()).toContain('Outdated: inputs changed since this record was made')
  })

  it('shows an empty state and retries after an error', async () => {
    historyMock.mockRejectedValueOnce(new ApiError(500, 'BOOM', 'Server error'))
    historyMock.mockResolvedValueOnce({ items: [], next_offset: null, current_revision: 1 } as never)
    const w = mountView(HistoryView)
    await flushPromises()
    expect(w.get('[role="alert"]').text()).toContain('Server error')
    await w.get('button').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('No saved analyses or decisions yet.')
  })

  it('appends the next page on Load more', async () => {
    historyMock.mockResolvedValueOnce({ items: [{ kind: 'analysis', id: 's1', created_at: '2026-12-21T09:00:00Z', status: 'pass', outdated: false }], next_offset: 1, current_revision: 1 } as never)
    historyMock.mockResolvedValueOnce({ items: [{ kind: 'analysis', id: 's0', created_at: '2026-12-20T09:00:00Z', status: 'fail', outdated: false }], next_offset: null, current_revision: 1 } as never)
    const w = mountView(HistoryView)
    await flushPromises()
    await w.findAll('button').find((b) => b.text() === 'Load more')!.trigger('click')
    await flushPromises()
    expect(w.findAll('li')).toHaveLength(2)
    expect(historyMock).toHaveBeenLastCalledWith('e1', 1)
  })
})

describe('ActivityView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('links analysis and decision events to their record, never status changes', async () => {
    activityMock.mockResolvedValue({
      items: [
        { id: 'a1', event_type: 'analysis_saved', created_at: '2026-12-21T09:00:00Z', source_record_id: 's1' },
        { id: 'a2', event_type: 'decision_recorded', created_at: '2026-12-21T10:00:00Z', source_record_id: 'd1' },
        { id: 'a3', event_type: 'status_changed', created_at: '2026-12-21T11:00:00Z', source_record_id: 'a3', old_status: 'analysis', new_status: 'under_contract' },
      ],
      next_offset: null,
    } as never)
    const w = mountView(ActivityView)
    await flushPromises()
    const links = w.findAll('a[data-to]').map((a) => JSON.parse(a.attributes('data-to')!))
    expect(links).toEqual([
      { name: 'analysis-snapshot', params: { id: 'e1', kind: 'analysis', recordId: 's1' } },
      { name: 'analysis-snapshot', params: { id: 'e1', kind: 'decision', recordId: 'd1' } },
    ])
    expect(w.text()).toContain('Status changed: Analysis to Under Contract')
  })

  it('shows the empty state', async () => {
    activityMock.mockResolvedValue({ items: [], next_offset: null } as never)
    const w = mountView(ActivityView)
    await flushPromises()
    expect(w.text()).toContain('No activity yet.')
  })
})
