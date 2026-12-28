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

const item = (id: string, name: string, extra: Partial<EvaluationSummary> = {}): EvaluationSummary => ({
  id, name, address: null, current_step: 'income', complete: false, updated_at: null, revision: 1, archived: false, status: 'analysis' as PipelineStatus, ...extra,
})
const list = (items: EvaluationSummary[]) => ({ items, counts: { total: items.length, incomplete: items.length } }) as never

async function render(path = '/app/deals') {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals', component: Stub }, { path: '/app/deals/:id/:step', component: Stub }, { path: '/app/deals/compare', component: Stub }, { path: '/app/deals/import', component: Stub }, { path: '/app/deals/new', component: Stub }] })
  await router.push(path)
  const w = mount(DealsView, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}
const analysis = (w: Awaited<ReturnType<typeof render>>) => w.get('[data-testid="section-analysis"]')
const names = (w: Awaited<ReturnType<typeof render>>) => analysis(w).findAll('tbody tr').map((r) => r.find('td strong').text())

beforeEach(() => vi.mocked(listEvaluations).mockReset())

describe('Deals tables (REQ-1302)', () => {
  const data = () =>
    list([
      item('1', 'Bravo', { address: '12 Main St', strategy: 'flip' }),
      item('2', 'alpha', { address: '9 Oak Ave', strategy: 'ltr' }),
      item('3', 'Charlie', { address: '3 Main Rd', strategy: 'ltr', lead_unread: true, lead_received_at: '2026-12-24T10:00:00Z' }),
      item('4', 'Delta', { status: 'closed' }),
    ])

  it('sorts by Evaluation within a section only, with aria-sort and keyboard', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(data())
    const w = await render()
    expect(names(w)).toEqual(['Bravo', 'alpha', 'Charlie'])
    const th = analysis(w).findAll('th')[0]!
    expect(th.attributes('aria-sort')).toBe('none')
    await th.trigger('click')
    expect(names(w)).toEqual(['alpha', 'Bravo', 'Charlie'])
    expect(th.attributes('aria-sort')).toBe('ascending')
    await th.trigger('keydown', { code: 'Enter' })
    expect(names(w)).toEqual(['Charlie', 'Bravo', 'alpha'])
    expect(th.attributes('aria-sort')).toBe('descending')
    expect(w.get('[data-testid="section-closed"]').findAll('th')[0]!.attributes('aria-sort')).toBe('none')
  })

  it('sorts by Strategy label', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(data())
    const w = await render()
    await analysis(w).findAll('th')[1]!.trigger('click')
    // Flip < Long-term rental (label order)
    expect(names(w)).toEqual(['Bravo', 'alpha', 'Charlie'])
    await analysis(w).findAll('th')[1]!.trigger('click')
    expect(names(w)).toEqual(['alpha', 'Charlie', 'Bravo'])
  })

  it('search is labeled, matches name and address case-insensitively, and shows filtered counts and empty text', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(data())
    const w = await render()
    const box = w.get('[data-testid="deals-search"]')
    expect(w.text()).toContain('Search evaluations')
    await box.setValue('MAIN')
    expect(names(w)).toEqual(['Bravo', 'Charlie'])
    expect(w.findAll('h3').map((h) => h.text())).toEqual(['Analysis (2)', 'Under Contract (0)', 'Closed (0)', 'Rejected (0)'])
    await box.setValue('ALPH')
    expect(names(w)).toEqual(['alpha'])
    await box.setValue('nomatch')
    expect(analysis(w).text()).toContain('No evaluations in Analysis.')
  })

  it('Strategy filter limits rows across sections and combines with search and ?leads=new', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(data())
    const w = await render('/app/deals?leads=new')
    expect(names(w)).toEqual(['Charlie'])
    await w.get('[data-testid="new-filter"]').trigger('click')
    await flushPromises()
    await w.get('[data-testid="deals-strategy-filter"]').setValue('ltr')
    expect(names(w)).toEqual(['alpha', 'Charlie'])
    await w.get('[data-testid="deals-search"]').setValue('oak')
    expect(names(w)).toEqual(['alpha'])
    await w.get('[data-testid="deals-strategy-filter"]').setValue('flip')
    expect(analysis(w).text()).toContain('No evaluations in Analysis.')
  })

  it('renders 200 rows and still sorts and filters', async () => {
    const many = Array.from({ length: 200 }, (_, i) => item(String(i), `Deal ${String(i).padStart(3, '0')}`, { address: i % 2 ? '1 Odd St' : '2 Even St' }))
    vi.mocked(listEvaluations).mockResolvedValue(list(many))
    const w = await render()
    expect(analysis(w).findAll('tbody tr')).toHaveLength(200)
    const th = analysis(w).findAll('th')[0]!
    await th.trigger('click')
    await th.trigger('click')
    expect(names(w)[0]).toBe('Deal 199')
    await w.get('[data-testid="deals-search"]').setValue('odd')
    expect(analysis(w).findAll('tbody tr')).toHaveLength(100)
    // 200 jsdom rows can pass the 5s default on a loaded machine (flaked 2 of 9 runs).
  }, 30000)
})
