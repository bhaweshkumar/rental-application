import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import { ApiError, type CompareResult, type CompareRow, type EvaluationSummary } from '@/api/client'
import CompareView from '../CompareView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  compareEvaluations: vi.fn<typeof import('@/api/client').compareEvaluations>(),
}))
import { compareEvaluations, listEvaluations } from '@/api/client'

const item = (id: string, archived = false): EvaluationSummary => ({
  id, name: `N-${id}`, address: null, current_step: 'income', complete: true, updated_at: null, revision: 1, archived,
})
const list = (...items: EvaluationSummary[]) => ({ items, counts: { total: items.length, incomplete: 0 } })
const none = { all_in_cost: null, equity_capture: null, monthly_cash_flow: null, cap_rate: null, dscr: null }
const row = (id: string, over: Partial<CompareRow> = {}): CompareRow => ({
  id, name: `N-${id}`, address: null, archived: false, complete: true,
  metrics: { all_in_cost: 100000, equity_capture: 5000, monthly_cash_flow: 250, cap_rate: 6.5, dscr: 1.25 },
  rank: 1, status: 'ranked', ...over,
})
const result = (rows: CompareRow[], excluded: CompareResult['excluded'] = []): CompareResult => ({
  metric: 'all_in_cost', direction: 'ascending', rows, excluded,
})

async function render(active: EvaluationSummary[], archived: EvaluationSummary[] = []) {
  vi.mocked(listEvaluations).mockImplementation(async (a) => list(...(a ? archived : active)))
  const w = mount(CompareView, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return w
}
const boxes = (w: Awaited<ReturnType<typeof render>>) => w.findAll('input[type="checkbox"]')
const btn = (w: Awaited<ReturnType<typeof render>>) => w.find('button[type="submit"]')

beforeEach(() => {
  vi.mocked(listEvaluations).mockReset()
  vi.mocked(compareEvaluations).mockReset()
})

describe('CompareView', () => {
  it('shows the empty state with fewer than two evaluations', async () => {
    const w = await render([item('a')])
    expect(w.find('[data-testid="empty"]').text()).toContain('at least two')
    expect(w.find('table').exists()).toBe(false)
  })

  it('shows a load error', async () => {
    vi.mocked(listEvaluations).mockRejectedValue(new ApiError(500, 'X', 'boom'))
    const w = mount(CompareView, { global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(w.text()).toContain('Could not load your evaluations: boom')
  })

  it('enforces 2 to 6 selection and labels checkboxes, incl. archived', async () => {
    const ids = 'abcdefg'.split('')
    const w = await render(ids.slice(0, 6).map((i) => item(i)), [item('g', true)])
    expect(boxes(w)).toHaveLength(7)
    expect(w.text()).toContain('(Archived)')
    expect(w.find('label').text()).toContain('N-a')
    expect(btn(w).attributes('disabled')).toBeDefined()
    await boxes(w)[0]!.setValue(true)
    expect(btn(w).attributes('disabled')).toBeDefined()
    await boxes(w)[1]!.setValue(true)
    expect(btn(w).attributes('disabled')).toBeUndefined()
    for (const b of boxes(w).slice(2, 6)) await b.setValue(true)
    expect(w.find('[data-testid="selection-count"]').text()).toContain('6 of 6')
    expect(boxes(w)[6]!.attributes('disabled')).toBeDefined()
    expect(boxes(w)[0]!.attributes('disabled')).toBeUndefined()
  })

  it('sends unique ids and metric, renders ranked then unknown, never 0 for unknown, and is read-only', async () => {
    vi.mocked(compareEvaluations).mockResolvedValue(
      result([row('a'), row('b', { rank: null, status: 'unknown', metrics: none, archived: true })], [{ id: 'zz', reason: 'not_found' }]),
    )
    const warn = vi.spyOn(console, 'warn')
    const w = await render([item('a'), item('b')])
    await boxes(w)[0]!.setValue(true)
    await boxes(w)[1]!.setValue(true)
    await w.find('select').setValue('dscr')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(compareEvaluations).toHaveBeenCalledTimes(1)
    expect(compareEvaluations).toHaveBeenCalledWith(['a', 'b'], 'dscr')
    const rows = w.findAll('tbody tr')
    expect(rows[0]!.text()).toContain('$100,000.00')
    expect(rows[0]!.text()).toContain('6.50%')
    expect(rows[0]!.text()).toContain('1.25x')
    expect(rows[1]!.text()).toContain('N-b')
    expect(rows[1]!.text()).toContain('(Archived)')
    expect(rows[0]!.text()).not.toContain('Unknown')
    expect(rows[1]!.text().match(/Unknown/g)).toHaveLength(5)
    expect(rows[1]!.text()).not.toMatch(/\$0|0\.00|Pass/)
    expect(rows[1]!.find('td').text()).toBe('—')
    expect(w.find('[data-testid="direction"]').text()).toContain('Lower is better')
    expect(w.find('[data-testid="excluded"]').text()).toContain('zz (Not found)')
    expect(w.get('table').attributes('aria-label')).toBe('Evaluations ranked by All-In Cost')
    expect(w.text()).toContain('Evaluations ranked by All-In Cost')
    expect(w.get('table').element.closest('.table-wrap')).not.toBeNull() // scrolls on its own at 320px
    expect(w.findAll('th').find((h) => h.text().includes('All-In Cost'))!.text()).toContain('(ranked by)')
    expect(listEvaluations).toHaveBeenCalledTimes(2) // active + archived GETs only
    expect(warn.mock.calls.filter((c) => String(c[0]).includes('Invalid prop'))).toEqual([]) // no Vue prop-type warnings (headerClass)
    warn.mockRestore()
  })

  it('renders an explicit 0 metric as a value, not Unknown', async () => {
    const zero = { all_in_cost: 0, equity_capture: 0, monthly_cash_flow: 0, cap_rate: 0, dscr: 0 }
    vi.mocked(compareEvaluations).mockResolvedValue(result([row('a'), row('b', { metrics: zero, rank: 2 })]))
    const w = await render([item('a'), item('b')])
    await boxes(w)[0]!.setValue(true)
    await boxes(w)[1]!.setValue(true)
    await w.find('form').trigger('submit')
    await flushPromises()
    const t = w.findAll('tbody tr')[1]!.text()
    expect(t).toContain('$0.00')
    expect(t).toContain('0.00%')
    expect(t).not.toContain('Unknown')
  })

  it('shows a specific message for 422', async () => {
    vi.mocked(compareEvaluations).mockRejectedValue(new ApiError(422, 'VALIDATION_ERROR', 'ids must be unique'))
    const w = await render([item('a'), item('b')])
    await boxes(w)[0]!.setValue(true)
    await boxes(w)[1]!.setValue(true)
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('not valid: ids must be unique')
  })

  describe('sorting (REQ-1303, D4)', () => {
    const rows = [
      row('a', { rank: 1, metrics: { ...none, all_in_cost: 300 } }),
      row('b', { rank: 2, metrics: { ...none, all_in_cost: 100 } }),
      row('c', { rank: null, status: 'unknown', metrics: none }),
      row('d', { rank: 3, metrics: { ...none, all_in_cost: 200 } }),
    ]
    async function ranked() {
      vi.mocked(compareEvaluations).mockResolvedValue(result(rows))
      const w = await render([item('a'), item('b')])
      await boxes(w)[0]!.setValue(true)
      await boxes(w)[1]!.setValue(true)
      await w.find('form').trigger('submit')
      await flushPromises()
      return w
    }
    const order = (w: Awaited<ReturnType<typeof render>>) => w.findAll('tbody tr').map((r) => r.findAll('td')[1]!.text())
    const ranks = (w: Awaited<ReturnType<typeof render>>) => w.findAll('tbody tr').map((r) => r.findAll('td')[0]!.text())
    const header = (w: Awaited<ReturnType<typeof render>>) => w.findAll('th').find((h) => h.text().startsWith('All-In Cost'))!

    it('opens in server order; Rank is not sortable', async () => {
      const w = await ranked()
      expect(order(w)).toEqual(['N-a', 'N-b', 'N-c', 'N-d'])
      expect(ranks(w)).toEqual(['1', '2', '—', '3'])
      expect(w.findAll('th').find((h) => h.text() === 'Rank')!.attributes('aria-sort')).toBeUndefined()
      expect(header(w).attributes('aria-sort')).toBe('none')
    })

    it('sorts ascending and descending with Unknown last both ways; Rank values follow their rows', async () => {
      const w = await ranked()
      await header(w).trigger('click')
      expect(order(w)).toEqual(['N-b', 'N-d', 'N-a', 'N-c'])
      expect(ranks(w)).toEqual(['2', '3', '1', '—'])
      expect(header(w).attributes('aria-sort')).toBe('ascending')
      await header(w).trigger('keydown', { code: 'Enter' })
      expect(order(w)).toEqual(['N-a', 'N-d', 'N-b', 'N-c'])
      expect(ranks(w)).toEqual(['1', '3', '2', '—'])
      expect(header(w).attributes('aria-sort')).toBe('descending')
      expect(w.findAll('tbody tr')[3]!.text()).toContain('Unknown')
    })
  })
})
