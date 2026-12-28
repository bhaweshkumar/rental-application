import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, type EvaluationDetail, type EvaluationSummary } from '@/api/client'
import DealsView from '../DealsView.vue'
import StepView from '../EvaluationStepView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  getEvaluation: vi.fn<typeof import('@/api/client').getEvaluation>(),
  getLeadNotifications: vi.fn<typeof import('@/api/client').getLeadNotifications>(),
  markLeadSeen: vi.fn<typeof import('@/api/client').markLeadSeen>(),
  archiveEvaluation: vi.fn<typeof import('@/api/client').archiveEvaluation>(),
  markAllLeadsSeen: vi.fn<typeof import('@/api/client').markAllLeadsSeen>(),
}))
import { getEvaluation, getLeadNotifications, listEvaluations, markAllLeadsSeen, markLeadSeen, archiveEvaluation } from '@/api/client'

const row = (id: string, lead: 'new' | 'seen' | 'none'): EvaluationSummary => ({
  id, name: `N-${id}`, address: null, current_step: 'income', complete: false, updated_at: null, revision: 1, status: 'analysis',
  lead_received_at: lead === 'none' ? null : 'r', lead_unread: lead === 'new',
})
const list = (...items: EvaluationSummary[]) => ({
  items,
  counts: { total: items.length, incomplete: items.length, unread_leads: items.filter((i) => i.lead_unread).length },
})

async function renderList() {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: Stub }, { path: '/app/deals/compare', component: Stub }, { path: '/app/deals/new', component: Stub }, { path: '/app/deals/:id/:step', component: Stub }] })
  await router.push('/')
  const w = mount(DealsView, { attachTo: document.body, global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(getLeadNotifications).mockResolvedValue({ unread: 0 })
})

describe('DealsView lead notifications', () => {
  it('marks unread rows with New beside the Lead tag', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(row('a', 'new'), row('b', 'seen'), row('c', 'none')))
    const w = await renderList()
    expect(w.findAll('[data-testid="new-marker"]')).toHaveLength(1)
    expect(w.findAll('[data-testid="lead-tag"]')).toHaveLength(2)
    expect(w.get('[data-testid="new-marker"]').element.closest('tr')!.textContent).toContain('N-a')
  })

  it('New filter toggles with aria-pressed, shows only unread, and shows the count', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(row('a', 'new'), row('b', 'seen'), row('c', 'new')))
    const w = await renderList()
    const btn = w.get('[data-testid="new-filter"]')
    expect(btn.text()).toContain('2')
    expect(btn.attributes('aria-pressed')).toBe('false')
    await btn.trigger('click')
    expect(btn.attributes('aria-pressed')).toBe('true')
    const names = w.findAll('tbody tr td:first-child > strong:first-child').map((s) => s.text())
    expect(names).toEqual(['N-a', 'N-c'])
    await btn.trigger('click')
    expect(w.findAll('tbody tr td:first-child > strong:first-child')).toHaveLength(3)
  })

  it('Mark all seen is inert at 0 unread', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(row('b', 'seen')))
    const w = await renderList()
    const btn = w.get('[data-testid="mark-all-seen"]')
    expect(btn.attributes('aria-disabled')).toBe('true')
    await btn.trigger('click')
    expect(markAllLeadsSeen).not.toHaveBeenCalled()
  })

  it('Mark all seen shows busy, announces the result, reloads, and keeps focus', async () => {
    vi.mocked(listEvaluations).mockResolvedValueOnce(list(row('a', 'new'), row('c', 'new'))).mockResolvedValue(list(row('a', 'seen'), row('c', 'seen')))
    let done!: (v: { marked: number; failed?: number }) => void
    vi.mocked(markAllLeadsSeen).mockReturnValue(new Promise((r) => (done = r)))
    const w = await renderList()
    const btn = w.get('[data-testid="mark-all-seen"]')
    ;(btn.element as HTMLElement).focus()
    await btn.trigger('click')
    expect(btn.attributes('aria-busy')).toBe('true')
    expect(btn.text()).toContain('Marking')
    done({ marked: 2, failed: 0 })
    await flushPromises()
    expect(w.get('[data-testid="archive-announcement"]').text()).toBe('2 leads marked seen.')
    expect(w.findAll('[data-testid="new-marker"]')).toHaveLength(0)
    expect(btn.attributes('aria-busy')).toBeUndefined()
    expect(document.activeElement).toBe(btn.element)
  })

  it('Mark all seen failure announces an error', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(row('a', 'new')))
    vi.mocked(markAllLeadsSeen).mockRejectedValue(new ApiError(500, 'X', 'Boom'))
    const w = await renderList()
    await w.get('[data-testid="mark-all-seen"]').trigger('click')
    await flushPromises()
    expect(w.get('[role="alert"]').text()).toContain('Boom')
  })
})

describe('DealsView lead notifications, partial failure and empty state', () => {
  it('reports failures honestly and keeps unread rows unread', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(row('a', 'new'), row('c', 'new')))
    vi.mocked(markAllLeadsSeen).mockResolvedValue({ marked: 1, failed: 1 })
    const w = await renderList()
    await w.get('[data-testid="mark-all-seen"]').trigger('click')
    await flushPromises()
    expect(w.get('[data-testid="archive-announcement"]').text()).toContain('1 could not be marked and stay new')
    expect(w.get('[role="alert"]').text()).toContain('1 lead could not be marked seen.')
    expect(w.findAll('[data-testid="new-marker"]')).toHaveLength(2)
  })

  it('shows a no-new-leads message when the New filter matches nothing', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(row('b', 'seen')))
    const w = await renderList()
    await w.get('[data-testid="new-filter"]').trigger('click')
    expect(w.get('[data-testid="section-analysis"]').text()).toContain('No new leads in Analysis.')
  })

  it('refreshes the badge count after an archive', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(row('a', 'new')))
    vi.mocked(archiveEvaluation).mockResolvedValue({} as never)
    const w = await renderList()
    vi.mocked(getLeadNotifications).mockClear()
    await w.get('[data-testid="archive-a"]').trigger('click')
    await flushPromises()
    expect(getLeadNotifications).toHaveBeenCalled()
  })
})

describe('Evaluation open clears the lead', () => {
  const detail = (inputs: Record<string, unknown>, archived = false): EvaluationDetail =>
    ({ id: 'e1', name: 'Oak', current_step: 'property', revision: 1, archived, inputs, results: {} }) as EvaluationDetail

  async function open() {
    setActivePinia(createPinia())
    const Stub = { template: '<div />' }
    const router = createRouter({ history: createMemoryHistory(), routes: [
      { path: '/app/deals/:id/:step', name: 'deal-step', component: StepView },
      { path: '/app/deals/:id/history', name: 'deal-history', component: Stub },
      { path: '/app/deals/:id/activity', name: 'deal-activity', component: Stub },
      { path: '/app/deals/:id/actuals', name: 'deal-actuals', component: Stub },
      { path: '/app/deals/:id/history/:kind/:recordId', name: 'deal-snapshot', component: Stub },
    ] })
    await router.push('/app/deals/e1/property')
    const w = mount({ template: '<RouterView />' }, { global: { plugins: [router, PrimeVue] } })
    await flushPromises()
    return w
  }

  it('calls seen once then refreshes the count', async () => {
    vi.mocked(getEvaluation).mockResolvedValue(detail({ lead: { received_at: 'r' } }))
    vi.mocked(markLeadSeen).mockResolvedValue({ seen_at: 'z' })
    await open()
    expect(markLeadSeen).toHaveBeenCalledTimes(1)
    expect(markLeadSeen).toHaveBeenCalledWith('e1')
    expect(getLeadNotifications).toHaveBeenCalledTimes(1)
  })

  it('does not call seen for seen, archived or non-lead evaluations', async () => {
    for (const d of [detail({ lead: { seen_at: 's' } }), detail({ lead: {} }, true), detail({})]) {
      vi.mocked(getEvaluation).mockResolvedValue(d)
      await open()
    }
    expect(markLeadSeen).not.toHaveBeenCalled()
  })

  it('a failed seen call does not block the page', async () => {
    vi.mocked(getEvaluation).mockResolvedValue(detail({ lead: { received_at: 'r' } }))
    vi.mocked(markLeadSeen).mockRejectedValue(new ApiError(500, 'X', 'x'))
    const w = await open()
    expect(w.text()).not.toContain('Could not load')
    expect(w.find('h1, h2').exists()).toBe(true)
  })
})
