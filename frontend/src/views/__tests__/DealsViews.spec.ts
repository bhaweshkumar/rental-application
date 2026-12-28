import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { EvaluationSummary, PipelineStatus } from '@/api/client'
import { MAX_STARS, STARS_KEY, VIEWS_KEY, readStars, readViews, type SavedView } from '@/dealsViews'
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
const ACTIVE = [item('1', 'Bravo', { strategy: 'flip' }), item('2', 'alpha', { strategy: 'ltr' }), item('3', 'Charlie', { strategy: 'ltr', status: 'closed' })]
const view = (name: string, extra: Partial<SavedView> = {}): SavedView => ({
  name, search: '', strategy: '', newOnly: false, starredOnly: false, archived: false, layout: 'list', ...extra,
})

async function render(path = '/app/deals') {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals', component: Stub }, { path: '/app/deals/:id/:step', component: Stub }, { path: '/app/deals/compare', component: Stub }, { path: '/app/deals/import', component: Stub }, { path: '/app/deals/new', component: Stub }] })
  await router.push(path)
  const w = mount(DealsView, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return { w, router }
}
type W = Awaited<ReturnType<typeof render>>['w']
const ids = (w: W) => w.findAll('[data-testid^="star-"]').map((b) => b.attributes('data-testid')!.slice(5))
const tid = (w: W, t: string) => w.get(`[data-testid="${t}"]`)
const open = async (w: W) => {
  await tid(w, 'views-toggle').trigger('click')
}
const save = async (w: W, name: string) => {
  await tid(w, 'view-name-input').setValue(name)
  await tid(w, 'view-save').trigger('click')
}
const status = (w: W) => tid(w, 'view-status').text()

beforeEach(() => {
  localStorage.clear()
  vi.mocked(listEvaluations).mockReset()
  vi.mocked(listEvaluations).mockResolvedValue(list(ACTIVE))
})
afterEach(() => document.body.replaceChildren())

describe('Saved views (REQ-2101, REQ-2102)', () => {
  it('shows no view name and no stars with empty storage (NFR-2103)', async () => {
    const { w } = await render()
    expect(w.find('[data-testid="active-view"]').exists()).toBe(false)
    expect(w.findAll('[aria-pressed="true"][data-testid^="star-"]')).toHaveLength(0)
  })

  it('saves the current filters, selects it and rejects bad names', async () => {
    const { w } = await render()
    await tid(w, 'deals-search').setValue('alp')
    await open(w)
    await save(w, '  Mine ')
    expect(readViews()).toEqual([view('Mine', { search: 'alp' })])
    expect(tid(w, 'active-view').text()).toBe('View: Mine')
    expect(status(w)).toBe('View Mine saved.')
    for (const bad of ['', '   ', 'x'.repeat(41), 'MINE']) {
      await save(w, bad)
      expect(w.find('[data-testid="view-error"]').exists()).toBe(true)
    }
    expect(readViews()).toHaveLength(1)
  })

  it('refuses the 21st view', async () => {
    localStorage.setItem(VIEWS_KEY, JSON.stringify({ version: 1, views: Array.from({ length: 20 }, (_, i) => view(`v${i}`)) }))
    const { w } = await render()
    await open(w)
    await save(w, 'one more')
    expect(tid(w, 'view-error').text()).toMatch(/at most 20/)
    expect(readViews()).toHaveLength(20)
  })

  it('applies a view without a request when archived matches; Custom after an edit, name again when restored', async () => {
    localStorage.setItem(VIEWS_KEY, JSON.stringify({ version: 1, views: [view('Flip', { strategy: 'flip', newOnly: true })] }))
    const { w, router } = await render()
    await open(w)
    vi.mocked(listEvaluations).mockClear()
    await tid(w, 'view-apply-0').trigger('click')
    await flushPromises()
    expect(listEvaluations).not.toHaveBeenCalled()
    expect((tid(w, 'deals-strategy-filter').element as HTMLSelectElement).value).toBe('flip')
    expect(router.currentRoute.value.query.leads).toBe('new')
    expect(tid(w, 'active-view').text()).toBe('View: Flip')
    expect(status(w)).toBe('View Flip applied.')
    await tid(w, 'deals-search').setValue('zz')
    expect(tid(w, 'active-view').text()).toBe('View: Custom')
    await tid(w, 'deals-search').setValue('')
    expect(tid(w, 'active-view').text()).toBe('View: Flip')
  })

  it('applies a view with a different archived value by loading, announcing after success', async () => {
    localStorage.setItem(VIEWS_KEY, JSON.stringify({ version: 1, views: [view('Old', { archived: true })] }))
    const { w } = await render()
    await open(w)
    vi.mocked(listEvaluations).mockResolvedValue(list([item('9', 'Gone', { archived: true })]))
    await tid(w, 'view-apply-0').trigger('click')
    await flushPromises()
    expect(listEvaluations).toHaveBeenLastCalledWith(true)
    expect(w.text()).toContain('Gone')
    expect(status(w)).toBe('View Old applied.')
  })

  it('keeps filters and reports a failed load', async () => {
    localStorage.setItem(VIEWS_KEY, JSON.stringify({ version: 1, views: [view('Old', { archived: true, search: 'q' })] }))
    const { w } = await render()
    await open(w)
    vi.mocked(listEvaluations).mockRejectedValue(new Error('down'))
    await tid(w, 'view-apply-0').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('Could not load your evaluations')
    expect(status(w)).toBe('View Old applied, but the list could not be loaded.')
    vi.mocked(listEvaluations).mockResolvedValue(list([]))
    await w.get('button.p-button-sm:not([data-testid])').trigger('click')
    await flushPromises()
    expect(listEvaluations).toHaveBeenLastCalledWith(true)
    expect(w.text()).not.toContain('Could not load your evaluations')
  })

  it('falls back to All strategies for a stale strategy and says so', async () => {
    localStorage.setItem(VIEWS_KEY, JSON.stringify({ version: 1, views: [view('Stale', { strategy: 'gone' })] }))
    const { w } = await render()
    await open(w)
    await tid(w, 'view-apply-0').trigger('click')
    await flushPromises()
    expect((tid(w, 'deals-strategy-filter').element as HTMLSelectElement).value).toBe('')
    expect(tid(w, 'view-notice').text()).toMatch(/no longer exists/)
  })

  it('renames with the name rules and deletes only after confirmation', async () => {
    localStorage.setItem(VIEWS_KEY, JSON.stringify({ version: 1, views: [view('A'), view('B')] }))
    const { w } = await render()
    await open(w)
    await tid(w, 'view-rename-0').trigger('click')
    await tid(w, 'view-rename-input-0').setValue('b')
    await tid(w, 'view-rename-save-0').trigger('click')
    expect(tid(w, 'view-error').text()).toMatch(/already exists/)
    await tid(w, 'view-rename-input-0').setValue('C')
    await tid(w, 'view-rename-save-0').trigger('click')
    expect(readViews().map((v) => v.name)).toEqual(['C', 'B'])
    await tid(w, 'view-delete-1').trigger('click')
    expect(readViews()).toHaveLength(2)
    await tid(w, 'view-delete-confirm-1').trigger('click')
    expect(readViews().map((v) => v.name)).toEqual(['C'])
  })
})

describe('Stars (REQ-2103)', () => {
  it('toggles with aria-pressed and a named button, persists, and filters with AND', async () => {
    const { w } = await render()
    vi.mocked(listEvaluations).mockClear()
    const star = tid(w, 'star-1')
    expect(star.attributes('aria-label')).toBe('Star Bravo')
    expect(star.attributes('aria-pressed')).toBe('false')
    await star.trigger('click')
    await tid(w, 'star-3').trigger('click')
    expect(star.attributes('aria-pressed')).toBe('true')
    expect(star.text()).toContain('★')
    expect(readStars()).toEqual(['1', '3'])
    expect(listEvaluations).not.toHaveBeenCalled()
    expect(tid(w, 'starred-filter').text()).toBe('Starred (2)')
    await tid(w, 'starred-filter').trigger('click')
    expect(ids(w).sort()).toEqual(['1', '3'])
    await tid(w, 'deals-strategy-filter').setValue('flip')
    expect(ids(w)).toEqual(['1'])
    expect(tid(w, 'starred-filter').text()).toBe('Starred (2)') // D9: other filters ignored
  })

  it('names the filter when nothing is starred', async () => {
    const { w } = await render()
    await tid(w, 'starred-filter').trigger('click')
    expect(tid(w, 'section-analysis').text()).toContain('No starred evaluations in Analysis.')
  })

  it('keeps stars across the Active/Archived toggle', async () => {
    const { w } = await render()
    await tid(w, 'star-1').trigger('click')
    vi.mocked(listEvaluations).mockResolvedValue(list([item('9', 'Old', { archived: true })]))
    await tid(w, 'archived-toggle').trigger('click')
    await flushPromises()
    await tid(w, 'star-9').trigger('click')
    expect(tid(w, 'starred-filter').text()).toBe('Starred (1)')
    vi.mocked(listEvaluations).mockResolvedValue(list(ACTIVE))
    await tid(w, 'archived-toggle').trigger('click')
    await flushPromises()
    expect(tid(w, 'star-1').attributes('aria-pressed')).toBe('true')
    expect(readStars()).toEqual(['1', '9'])
  })

  it('refuses a star at the cap but always allows unstar', async () => {
    const full = Array.from({ length: MAX_STARS }, (_, i) => `x${i}`)
    localStorage.setItem(STARS_KEY, JSON.stringify({ version: 1, ids: [...full.slice(1), '1'] }))
    const { w } = await render()
    await tid(w, 'star-2').trigger('click')
    expect(readStars()).toHaveLength(MAX_STARS)
    expect(tid(w, 'star-message').text()).toMatch(/at most 500/)
    await tid(w, 'star-1').trigger('click')
    expect(readStars()).toHaveLength(MAX_STARS - 1)
  })

  it('works for the session and warns once when storage throws', async () => {
    const { w } = await render()
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota') })
    await tid(w, 'star-1').trigger('click')
    expect(tid(w, 'star-1').attributes('aria-pressed')).toBe('true')
    expect(w.findAll('[data-testid="storage-warning"]')).toHaveLength(1)
    vi.restoreAllMocks()
  })
})

describe('List and Board (REQ-2104)', () => {
  it('shows the same ids and per-status headings in both layouts, and keeps test ids', async () => {
    const { w } = await render()
    const headings = () => w.findAll('.section-heading').map((h) => h.text())
    const listIds = ids(w)
    const listHeads = headings()
    await tid(w, 'layout-board').trigger('click')
    expect(w.find('[data-testid="deals-board"]').exists()).toBe(true)
    expect(ids(w)).toEqual(listIds)
    expect(headings()).toEqual(listHeads)
    expect(w.find('[data-testid="status-1"]').exists()).toBe(true)
    expect(w.find('[data-testid="archive-1"]').exists()).toBe(true)
    expect(w.find('[data-testid="section-analysis"]').exists()).toBe(true)
    expect(w.find('[draggable="true"]').exists()).toBe(false)
    expect(localStorage.getItem('rental.deals.layout')).toContain('board')
  })

  it('remembers the layout between visits and a view carries its layout', async () => {
    localStorage.setItem(VIEWS_KEY, JSON.stringify({ version: 1, views: [view('Brd', { layout: 'board' })] }))
    const first = await render()
    await open(first.w)
    await tid(first.w, 'view-apply-0').trigger('click')
    await flushPromises()
    expect(tid(first.w, 'layout-board').attributes('aria-pressed')).toBe('true')
    first.w.unmount()
    const second = await render()
    expect(second.w.find('[data-testid="deals-board"]').exists()).toBe(true)
  })
})
