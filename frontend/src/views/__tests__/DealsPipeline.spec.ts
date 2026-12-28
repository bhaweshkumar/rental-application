import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, type EvaluationSummary, type PipelineStatus } from '@/api/client'
import DealsView from '../DealsView.vue'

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

async function render(attach = false) {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: Stub }, { path: '/app/deals/compare', component: Stub }, { path: '/app/deals/new', component: Stub }, { path: '/app/deals/:id/:step', component: Stub }] })
  await router.push('/')
  const w = mount(DealsView, { attachTo: attach ? document.body : undefined, global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => {
  vi.mocked(listEvaluations).mockReset()
  vi.mocked(setEvaluationStatus).mockReset()
})

describe('DealsView pipeline', () => {
  it('groups into four ordered sections with counts and empty text', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a', 'closed'), item('b', 'analysis'), item('c', 'analysis')))
    const w = await render()
    expect(w.findAll('h3').map((h) => h.text())).toEqual(['Analysis (2)', 'Under Contract (0)', 'Closed (1)', 'Rejected (0)'])
    expect(w.get('[data-testid="section-under_contract"]').text()).toContain('No evaluations in Under Contract.')
    expect(w.get('[data-testid="section-closed"]').text()).toContain('N-a')
    expect(w.get('[data-testid="section-analysis"]').findAll('tbody tr')).toHaveLength(2)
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

  it('restores focus to the moved row selector after success', async () => {
    vi.mocked(listEvaluations).mockResolvedValueOnce(list(item('a', 'analysis'))).mockResolvedValueOnce(list(item('a', 'closed')))
    vi.mocked(setEvaluationStatus).mockResolvedValue({} as never)
    const w = await render(true)
    await w.get('[data-testid="status-a"]').setValue('closed')
    await flushPromises()
    expect(document.activeElement).toBe(w.get('[data-testid="status-a"]').element)
    w.unmount()
  })

  it('disables only the busy row selector', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a', 'analysis'), item('b', 'analysis')))
    let release!: (v: never) => void
    vi.mocked(setEvaluationStatus).mockReturnValue(new Promise((r) => { release = r as never }))
    const w = await render()
    await w.get('[data-testid="status-a"]').setValue('closed')
    expect(w.get('[data-testid="status-a"]').attributes('disabled')).toBeDefined()
    expect(w.get('[data-testid="status-b"]').attributes('disabled')).toBeUndefined()
    release({} as never)
    await flushPromises()
  })

  it('a failed reload after a successful PATCH shows a load error, no failure or success claim', async () => {
    vi.mocked(listEvaluations)
      .mockResolvedValueOnce(list(item('a', 'analysis')))
      .mockRejectedValueOnce(new ApiError(500, 'X', 'boom'))
    vi.mocked(setEvaluationStatus).mockResolvedValue({} as never)
    const w = await render()
    await w.get('[data-testid="status-a"]').setValue('closed')
    await flushPromises()
    expect(w.get('[role=alert]').text()).toContain('Could not load your evaluations: boom')
    expect(w.text()).not.toContain('Could not change status')
    expect(w.find('[data-testid="archive-announcement"]').exists()).toBe(false)
  })

  it('sends one operation_id per change, with a fallback when randomUUID is missing', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(item('a', 'analysis')))
    vi.mocked(setEvaluationStatus).mockResolvedValue({} as never)
    const original = globalThis.crypto.randomUUID
    Object.defineProperty(globalThis.crypto, 'randomUUID', { value: undefined, configurable: true })
    try {
      const w = await render()
      await w.get('[data-testid="status-a"]').setValue('closed')
      await flushPromises()
      expect(vi.mocked(setEvaluationStatus)).toHaveBeenCalledTimes(1)
      expect(vi.mocked(setEvaluationStatus).mock.calls[0]?.[2]).toMatch(/^op-[a-z0-9-]+$/)
    } finally {
      Object.defineProperty(globalThis.crypto, 'randomUUID', { value: original, configurable: true })
    }
  })

  it('tags webhook leads and no others (REQ-539)', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list({ ...item('a', 'analysis'), lead_received_at: '2026-12-24T10:00:00Z' }, item('b', 'analysis')))
    const w = await render()
    expect(w.findAll('[data-testid=lead-tag]')).toHaveLength(1)
    expect(w.get('[data-testid=section-analysis] tbody tr:first-child').text()).toContain('Lead')
  })
})

describe('DealsView leads query (REQ-806)', () => {
  it('?leads=new turns the New filter on, and the button keeps the query in sync', async () => {
    const lead = { ...item('l', 'analysis'), lead_unread: true }
    vi.mocked(listEvaluations).mockResolvedValue(list(lead, item('b', 'analysis')))
    setActivePinia(createPinia())
    const Stub = { template: '<p>x</p>' }
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals', component: Stub }, { path: '/app/deals/:id/:step', component: Stub }] })
    await router.push('/app/deals?leads=new')
    const w = mount(DealsView, { global: { plugins: [router, PrimeVue] } })
    await flushPromises()
    const btn = w.get('[data-testid="new-filter"]')
    expect(btn.attributes('aria-pressed')).toBe('true')
    expect(w.get('[data-testid="section-analysis"]').findAll('tbody tr')).toHaveLength(1)
    await btn.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.leads).toBeUndefined()
    expect(w.get('[data-testid="section-analysis"]').findAll('tbody tr')).toHaveLength(2)
    await btn.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.leads).toBe('new')
  })
})
