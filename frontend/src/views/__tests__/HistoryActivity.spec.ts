import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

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
const mountView = (c: unknown) => mount(c as never, { global: { stubs, plugins: [PrimeVue] } })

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
    expect(w.findAll('tbody tr')).toHaveLength(2)
    expect(historyMock).toHaveBeenLastCalledWith('e1', 1)
  })
})

describe('History table (REQ-1304)', () => {
  const rec = (id: string, created_at: string, status: string, kind = 'analysis') =>
    ({ kind, id, created_at, status, outdated: false, ...(kind === 'decision' ? { decision_type: 'pursue' } : {}) })
  const page = (items: unknown[], next_offset: number | null) => ({ items, next_offset, current_revision: 1 }) as never
  const created = (w: ReturnType<typeof mountView>) => w.findAll('th').find((h) => h.text().startsWith('Created'))!
  const ids = (w: ReturnType<typeof mountView>) => w.findAll('tbody tr').map((r) => r.findAll('a').map((a) => JSON.parse(a.attributes('data-to')!).params.recordId)[0])
  beforeEach(() => { setActivePinia(createPinia()); vi.clearAllMocks() })

  it('defaults to newest first and sorts by timestamp across month and year boundaries', async () => {
    historyMock.mockResolvedValue(page([
      rec('new', '2027-01-02T09:00:00Z', 'pass'), rec('mid', '2026-12-30T09:00:00Z', 'fail'), rec('old', '2026-02-03T09:00:00Z', 'pass'),
    ], null))
    const w = mountView(HistoryView)
    await flushPromises()
    expect(ids(w)).toEqual(['new', 'mid', 'old'])
    expect(created(w).attributes('aria-sort')).toBe('descending')
    await created(w).trigger('click')
    expect(ids(w)).toEqual(['old', 'mid', 'new'])
    expect(created(w).attributes('aria-sort')).toBe('ascending')
    await created(w).trigger('keydown', { code: 'Enter' })
    expect(ids(w)).toEqual(['new', 'mid', 'old'])
  })

  it('orders mixed timestamp formats by instant, not by string', async () => {
    historyMock.mockResolvedValue(page([
      rec('z-late', '2026-12-21T10:00:00.500Z', 'pass'),
      rec('offset', '2026-12-21T10:00:00+00:00', 'pass'),
      rec('frac', '2026-12-21T09:59:59.999Z', 'pass'),
      rec('tz', '2026-12-21T11:30:00+02:00', 'pass'),
    ], null))
    const w = mountView(HistoryView)
    await flushPromises()
    // 09:30Z tz < 09:59:59.999 frac < 10:00:00 offset < 10:00:00.500 z-late (newest first below)
    expect(ids(w)).toEqual(['z-late', 'offset', 'frac', 'tz'])
    await created(w).trigger('click')
    expect(ids(w)).toEqual(['tz', 'frac', 'offset', 'z-late'])
  })

  it('sorts by assessment and filters by the record label with a labeled box', async () => {
    historyMock.mockResolvedValue(page([
      rec('s1', '2026-12-21T09:00:00Z', 'pass'), rec('d1', '2026-12-21T10:00:00Z', 'fail', 'decision'), rec('s2', '2026-12-20T09:00:00Z', 'fail'),
    ], null))
    const w = mountView(HistoryView)
    await flushPromises()
    expect(w.text()).toContain('Filter records')
    await w.get('[data-testid="history-filter"]').setValue('decision')
    expect(ids(w)).toEqual(['d1'])
    await w.get('[data-testid="history-filter"]').setValue('zzz')
    expect(w.text()).toContain('No records match the filter.')
    await w.get('[data-testid="history-filter"]').setValue('')
    const th = w.findAll('th').find((h) => h.text().startsWith('Assessment'))!
    await th.trigger('click')
    const rowsText = w.findAll('tbody tr').map((r) => r.text())
    expect(rowsText[0]).toContain('Fail')
    expect(th.attributes('aria-sort')).toBe('ascending')
  })

  it('Load more appends and keeps the sort and filter; the note shows only while more rows exist', async () => {
    historyMock.mockResolvedValueOnce(page([rec('a', '2026-12-21T09:00:00Z', 'pass'), rec('b', '2026-12-22T09:00:00Z', 'pass')], 2))
    historyMock.mockResolvedValueOnce(page([rec('c', '2026-12-23T09:00:00Z', 'pass')], null))
    const w = mountView(HistoryView)
    await flushPromises()
    expect(w.text()).toContain('Sorting and filtering apply to loaded rows')
    await created(w).trigger('click')
    expect(ids(w)).toEqual(['a', 'b'])
    await w.findAll('button').find((b) => b.text() === 'Load more')!.trigger('click')
    await flushPromises()
    expect(ids(w)).toEqual(['a', 'b', 'c'])
    expect(created(w).attributes('aria-sort')).toBe('ascending')
    expect(w.text()).not.toContain('Sorting and filtering apply to loaded rows')
  })
})

describe('Activity table (REQ-1305)', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.clearAllMocks() })
  it('defaults newest first, sorts by timestamp, filters by event text, shows the note while more rows exist', async () => {
    activityMock.mockResolvedValue({
      items: [
        { id: 'a1', event_type: 'analysis_saved', created_at: '2027-01-02T09:00:00Z', source_record_id: 's1' },
        { id: 'a2', event_type: 'status_changed', created_at: '2026-12-30T11:00:00Z', source_record_id: 'a2', old_status: 'analysis', new_status: 'closed' },
        { id: 'a3', event_type: 'decision_recorded', created_at: '2026-02-03T10:00:00Z', source_record_id: 'd1' },
      ],
      next_offset: 3,
    } as never)
    const w = mountView(ActivityView)
    await flushPromises()
    const first = () => w.findAll('tbody tr').map((r) => r.findAll('td')[0]!.text())
    expect(first()).toEqual(['Saved analysis', 'Status changed: Analysis to Closed', 'Recorded decision'])
    const when = w.findAll('th').find((h) => h.text().startsWith('When'))!
    expect(when.attributes('aria-sort')).toBe('descending')
    await when.trigger('click')
    expect(first()[0]).toBe('Recorded decision')
    expect(w.text()).toContain('Sorting and filtering apply to loaded rows')
    expect(w.text()).toContain('Filter events')
    await w.get('[data-testid="activity-filter"]').setValue('closed')
    expect(first()).toEqual(['Status changed: Analysis to Closed'])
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
    // Default order is newest first: the decision (10:00) precedes the analysis (09:00).
    expect(links).toEqual([
      { name: 'deal-snapshot', params: { id: 'e1', kind: 'decision', recordId: 'd1' } },
      { name: 'deal-snapshot', params: { id: 'e1', kind: 'analysis', recordId: 's1' } },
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
