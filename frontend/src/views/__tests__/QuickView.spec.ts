import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import QuickView from '../QuickView.vue'
import EvaluateNewView from '../EvaluateNewView.vue'
import { routes } from '@/router'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  quickAnalyze: vi.fn<typeof import('@/api/client').quickAnalyze>(),
  createEvaluation: vi.fn<typeof import('@/api/client').createEvaluation>(),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
  archiveEvaluation: vi.fn<typeof import('@/api/client').archiveEvaluation>(),
  listStrategies: vi.fn<typeof import('@/api/client').listStrategies>().mockResolvedValue([]),
}))
import { ApiError, archiveEvaluation, createEvaluation, listStrategies, quickAnalyze, updateEvaluation } from '@/api/client'

const assumption = (key: string, label: string, value: number, unit: string, source: 'suggestion' | 'user' = 'suggestion') => ({
  key, label, value, unit, source, req: 'REQ-1604',
})
const ALL = [
  assumption('vacancy_pct', 'Vacancy', 5, 'percent'),
  assumption('closing_costs_pct', 'Closing costs', 3, 'percent'),
  assumption('interest_rate_pct', 'Interest rate', 7.5, 'percent'),
  assumption('term_years', 'Loan term', 30, 'years'),
  assumption('rent_ready_repairs', 'Rent-ready repairs', 0, 'usd'),
]
const result = (assumptions = ALL) => ({
  mode: 'QUICK', scope: 'QUICK', use_suggestions: true, complete: true, missing_fields: [], deferred_fields: [],
  verdict: { status: 'pass', reasons: [] },
  outputs: { monthly_cash_flow: 405.05, cash_on_cash_return: 8.45, cap_rate: 8.42, dscr: 1.41, noi: 16836, total_cash_required: 57500 },
  output_states: {}, financing: {}, assumptions, engine_version: 'x',
}) as never

async function render() {
  const Stub = { template: '<p>x</p>' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/app/deals/quick', component: Stub }, { path: '/app/deals/new', component: Stub }, { path: '/app/deals/:id/:step', component: Stub }],
  })
  await router.push('/app/deals/quick')
  const wrapper = mount(QuickView, { global: { plugins: [router, PrimeVue] } })
  return { wrapper, router }
}
async function fill(wrapper: Awaited<ReturnType<typeof render>>['wrapper']) {
  await wrapper.get('#q-price').setValue('200000')
  await wrapper.get('#q-rent').setValue('2400')
  await wrapper.get('#q-expenses').setValue('900')
  await wrapper.get('#q-down').setValue('50000')
  vi.advanceTimersByTime(400)
  await flushPromises()
}

describe('QuickView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.useFakeTimers()
  })
  afterEach(() => vi.useRealTimers())

  it('shows ghost tiles reading Unknown and what to add, and makes no call (REQ-1602)', async () => {
    const { wrapper } = await render()
    await wrapper.get('#q-price').setValue('200000')
    vi.advanceTimersByTime(500)
    await flushPromises()
    expect(quickAnalyze).not.toHaveBeenCalled()
    expect(wrapper.get('[data-testid=quick-needed]').text()).toContain('monthly rent')
    expect(wrapper.get('[data-testid=quick-kpi-monthly_cash_flow]').text()).toBe('Unknown')
  })

  it('rejects negative money (REQ-1602)', async () => {
    const { wrapper } = await render()
    await wrapper.get('#q-rent').setValue('-5')
    expect(wrapper.get('#q-rent-err').text()).toContain('0 or more')
  })

  it('debounces 400 ms and sends explicit mode and use_suggestions (D8, D10)', async () => {
    vi.mocked(quickAnalyze).mockResolvedValue(result())
    const { wrapper } = await render()
    await wrapper.get('#q-price').setValue('200000')
    await wrapper.get('#q-rent').setValue('2400')
    await wrapper.get('#q-expenses').setValue('900')
    await wrapper.get('#q-down').setValue('50000')
    vi.advanceTimersByTime(399)
    expect(quickAnalyze).not.toHaveBeenCalled()
    vi.advanceTimersByTime(1)
    await flushPromises()
    expect(quickAnalyze).toHaveBeenCalledTimes(1)
    expect(quickAnalyze).toHaveBeenCalledWith({
      mode: 'QUICK', strategy: 'ltr', use_suggestions: true, purchase_price: 200000, monthly_rent: 2400,
      monthly_expenses: 900, purchase_mode: 'financed', down_payment: 50000,
    })
  })

  it('lists five Suggested assumptions with text tags, labels and aria-describedby (REQ-1609, REQ-1610)', async () => {
    vi.mocked(quickAnalyze).mockResolvedValue(result())
    const { wrapper } = await render()
    await fill(wrapper)
    const inputs = wrapper.findAll('#quick-assumptions-h ~ details input')
    expect(inputs).toHaveLength(5)
    for (const a of ALL) {
      const input = wrapper.get(`#q-a-${a.key}`)
      expect((input.element as HTMLInputElement).value).toBe(String(a.value))
      expect(wrapper.get(`label[for=q-a-${a.key}]`).text()).toContain(a.label)
      expect(input.attributes('aria-describedby')).toContain(`q-a-${a.key}-tag`)
      expect(wrapper.get(`#q-a-${a.key}-tag`).text()).toBe('Suggested')
    }
    expect(wrapper.get('[data-testid=quick-estimate-tag]').text()).toBe('Quick estimate, based on assumptions')
    expect(wrapper.get('[data-testid=quick-assumption-count]').text()).toContain('5 suggested')
    expect(wrapper.get('[data-testid=quick-disclaimer]').text()).toBe('Estimate for decision support, not advice.')
    expect(wrapper.get('[data-testid=quick-results]').attributes('aria-live')).toBe('polite')
  })

  it('shows three assumptions for cash and no rate or term (REQ-1609)', async () => {
    vi.mocked(quickAnalyze).mockResolvedValue(result(ALL.filter((a) => !['interest_rate_pct', 'term_years'].includes(a.key))))
    const { wrapper } = await render()
    await wrapper.get('#q-price').setValue('200000')
    await wrapper.get('#q-rent').setValue('2400')
    await wrapper.get('#q-expenses').setValue('900')
    await wrapper.get('input[value=cash]').setValue()
    vi.advanceTimersByTime(400)
    await flushPromises()
    expect(wrapper.find('#q-down').exists()).toBe(false)
    expect(vi.mocked(quickAnalyze).mock.calls.at(-1)?.[0]).toMatchObject({ purchase_mode: 'cash' })
    expect(wrapper.findAll('#quick-assumptions-h ~ details input')).toHaveLength(3)
  })

  it('edits an assumption to Edited, sends it as a user value, and resets (REQ-1609)', async () => {
    vi.mocked(quickAnalyze).mockResolvedValue(result())
    const { wrapper } = await render()
    await fill(wrapper)
    await wrapper.get('#q-a-interest_rate_pct').setValue('6.25')
    vi.advanceTimersByTime(400)
    await flushPromises()
    expect(vi.mocked(quickAnalyze).mock.calls.at(-1)?.[0]).toMatchObject({ interest_rate_pct: 6.25 })
    expect(wrapper.get('#q-a-interest_rate_pct-tag').text()).toBe('Edited')
    await wrapper.get('button[aria-label="Reset Interest rate to suggested"]').trigger('click')
    vi.advanceTimersByTime(400)
    await flushPromises()
    expect(vi.mocked(quickAnalyze).mock.calls.at(-1)?.[0]).not.toHaveProperty('interest_rate_pct')
    expect(wrapper.get('#q-a-interest_rate_pct-tag').text()).toBe('Suggested')
  })

  it('reads "Quick estimate" with 0 suggestions when every value is a user value (REQ-1610)', async () => {
    vi.mocked(quickAnalyze).mockResolvedValue(result(ALL.map((a) => ({ ...a, source: 'user' as const }))))
    const { wrapper } = await render()
    await fill(wrapper)
    expect(wrapper.get('[data-testid=quick-estimate-tag]').text()).toBe('Quick estimate')
    expect(wrapper.get('[data-testid=quick-assumption-count]').text()).toContain('0 suggested')
  })

  it('keeps the old result with a Retry on network failure', async () => {
    vi.mocked(quickAnalyze).mockResolvedValueOnce(result()).mockRejectedValueOnce(new ApiError(0, 'NETWORK', 'Could not reach the server.'))
    const { wrapper } = await render()
    await fill(wrapper)
    await wrapper.get('#q-rent').setValue('2500')
    vi.advanceTimersByTime(400)
    await flushPromises()
    expect(wrapper.text()).toContain('Could not reach the server.')
    expect(wrapper.get('[data-testid=quick-verdict-status]').text()).toBe('Meets criteria')
  })

  describe('Go deeper (REQ-1611)', () => {
    async function ready(edit = false) {
      vi.mocked(quickAnalyze).mockResolvedValue(result())
      const r = await render()
      await fill(r.wrapper)
      if (edit) {
        await r.wrapper.get('#q-a-vacancy_pct').setValue('8')
        vi.advanceTimersByTime(400)
        await flushPromises()
      }
      return r
    }
    const created = { id: 'n1', revision: 1 } as never
    const updated = (by: Record<string, string[]>) => ({ id: 'n1', revision: 2, results: { missing_fields_by_step: by } }) as never

    it('creates, saves typed values only, and opens the first incomplete step', async () => {
      vi.mocked(createEvaluation).mockResolvedValue(created)
      vi.mocked(updateEvaluation).mockResolvedValue(updated({ property: [], income: [], financing: ['closing_costs'], expenses: ['monthly_expenses'] }))
      const { wrapper, router } = await ready(true)
      await wrapper.get('[data-testid=quick-deeper]').trigger('click')
      await flushPromises()
      expect(createEvaluation).toHaveBeenCalledWith({ name: 'Quick analysis', address: 'Address not entered' })
      const body = vi.mocked(updateEvaluation).mock.calls[0]![1] as { inputs: Record<string, unknown> }
      expect(body.inputs).toEqual({
        purchase_price: 200000,
        income: { monthly_rent: 2400, vacancy_pct: 8 },
        expenses: { mode: 'monthly_total', total_amount: 900 },
        financing: { purchase_mode: 'financed', mode: 'Down Payment $', down_payment: 50000 },
      })
      expect(router.currentRoute.value.path).toBe('/app/deals/n1/financing')
    })

    it('opens Analysis when no step is incomplete', async () => {
      vi.mocked(createEvaluation).mockResolvedValue(created)
      vi.mocked(updateEvaluation).mockResolvedValue(updated({}))
      const { wrapper, router } = await ready()
      await wrapper.get('[data-testid=quick-deeper]').trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.path).toBe('/app/deals/n1/analysis')
    })

    it('failed create shows an error, keeps the inputs and calls nothing else', async () => {
      vi.mocked(createEvaluation).mockRejectedValue(new ApiError(500, 'X', 'Boom'))
      const { wrapper } = await ready()
      await wrapper.get('[data-testid=quick-deeper]').trigger('click')
      await flushPromises()
      expect(wrapper.get('[data-testid=quick-deeper-error]').text()).toContain('Boom')
      expect((wrapper.get('#q-price').element as HTMLInputElement).value).toBe('200000')
      expect(updateEvaluation).not.toHaveBeenCalled()
    })

    it('failed update then Retry repeats only the update', async () => {
      vi.mocked(createEvaluation).mockResolvedValue(created)
      vi.mocked(updateEvaluation).mockRejectedValueOnce(new ApiError(500, 'X', 'Nope')).mockResolvedValueOnce(updated({}))
      const { wrapper, router } = await ready()
      await wrapper.get('[data-testid=quick-deeper]').trigger('click')
      await flushPromises()
      const retry = wrapper.findAll('[data-testid=quick-deeper-error] button').find((b) => b.text() === 'Retry')!
      await retry.trigger('click')
      await flushPromises()
      expect(createEvaluation).toHaveBeenCalledTimes(1)
      expect(updateEvaluation).toHaveBeenCalledTimes(2)
      expect(router.currentRoute.value.path).toBe('/app/deals/n1/analysis')
    })

    it('failed update then Cancel archives the created evaluation and keeps the inputs', async () => {
      vi.mocked(createEvaluation).mockResolvedValue(created)
      vi.mocked(updateEvaluation).mockRejectedValue(new ApiError(500, 'X', 'Nope'))
      vi.mocked(archiveEvaluation).mockResolvedValue({} as never)
      const { wrapper } = await ready()
      await wrapper.get('[data-testid=quick-deeper]').trigger('click')
      await flushPromises()
      const cancel = wrapper.findAll('[data-testid=quick-deeper-error] button').find((b) => b.text() === 'Cancel')!
      await cancel.trigger('click')
      await flushPromises()
      expect(archiveEvaluation).toHaveBeenCalledWith('n1')
      expect(wrapper.find('[data-testid=quick-deeper-error]').exists()).toBe(false)
      expect((wrapper.get('#q-price').element as HTMLInputElement).value).toBe('200000')
    })

    it('tells the user the evaluation stays when the archive also fails', async () => {
      vi.mocked(createEvaluation).mockResolvedValue(created)
      vi.mocked(updateEvaluation).mockRejectedValue(new ApiError(500, 'X', 'Nope'))
      vi.mocked(archiveEvaluation).mockRejectedValue(new ApiError(500, 'X', 'Nope'))
      const { wrapper } = await ready()
      await wrapper.get('[data-testid=quick-deeper]').trigger('click')
      await flushPromises()
      await wrapper.findAll('[data-testid=quick-deeper-error] button').find((b) => b.text() === 'Cancel')!.trigger('click')
      await flushPromises()
      expect(wrapper.get('[data-testid=quick-deeper-error]').text()).toContain('stays in Deals')
    })
  })

  it('has the route under /app/deals before the :id routes (REQ-1602)', () => {
    const paths = routes.map((r) => r.path)
    expect(paths.indexOf('/app/deals/quick')).toBeLessThan(paths.indexOf('/app/deals/:id/:step'))
    const r = routes.find((x) => x.path === '/app/deals/quick')!
    expect(r.name).toBe('deal-quick')
    expect(r.meta).toMatchObject({ section: 'deals', title: 'Quick verdict' })
  })

  it('adds a keyboard-reachable Quick link to New analysis without touching the form (REQ-1601)', async () => {
    setActivePinia(createPinia())
    vi.mocked(listStrategies).mockResolvedValue([])
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals/new', component: { template: '<p/>' } }, { path: '/app/deals/quick', component: { template: '<p/>' } }] })
    await router.push('/app/deals/new')
    const w = mount(EvaluateNewView, { global: { plugins: [router, PrimeVue] } })
    await flushPromises()
    const link = w.get('[data-testid=quick-link]')
    expect(link.text()).toBe('Quick verdict (about 1 minute)')
    expect(link.attributes('href')).toBe('/app/deals/quick')
    expect(w.find('#eval-name').exists() && w.find('#eval-address').exists()).toBe(true)
  })

  it('does no money arithmetic and uses the target token (NFR-1602, NFR-1603)', () => {
    const src = readFileSync(resolve(__dirname, '../QuickView.vue'), 'utf8')
    const script = src.split('</script>')[0]!
    expect(script).not.toMatch(/\*\s*(12|0\.\d+|rent|price)|\bMath\.(round|floor|ceil)/)
    const css = src.split('<style scoped>')[1]!
    expect(css).toContain('--target-min')
    expect([...css.matchAll(/(?:^|[\s;{])width:\s*(\d+)px/g)].filter((m) => Number(m[1]) > 320)).toEqual([])
    expect(src).toContain('aria-live="polite"')
  })
})
