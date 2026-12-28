import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, type EvaluationDetail } from '@/api/client'
import { dealLabel } from '@/composables/useDealLabel'
import ChangeStrategy from '@/components/ChangeStrategy.vue'
import { useEvaluationStore } from '@/stores/evaluation'
import View from '../EvaluationStepView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
  getEvaluation: vi.fn<typeof import('@/api/client').getEvaluation>(),
  listStrategies: vi.fn<typeof import('@/api/client').listStrategies>(),
}))
import { getEvaluation, listStrategies, updateEvaluation } from '@/api/client'
const get = vi.mocked(getEvaluation)
const update = vi.mocked(updateEvaluation)
const list = vi.mocked(listStrategies)

const detail = (over: Partial<EvaluationDetail> = {}): EvaluationDetail => ({
  id: 'e1', name: 'Oak', current_step: 'property', revision: 1, strategy: 'ltr',
  inputs: { property: { address: '1 Oak St' }, purchase_price: 250000, income: { monthly_rent: 2000 } }, results: {}, ...over,
})

async function mountAt(path: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/app/deals/:id/:step', name: 'deal-step', component: View },
      ...['deal-history:history', 'deal-activity:activity', 'deal-actuals:actuals'].map((r) => ({ path: `/app/deals/:id/${r.split(':')[1]}`, name: r.split(':')[0], component: { template: '<div />' } })),
      { path: '/app/deals/:id/history/:kind/:recordId', name: 'deal-snapshot', component: { template: '<div />' } },
    ],
  })
  const replace = vi.spyOn(router, 'replace')
  await router.push(path)
  const w = mount({ template: '<RouterView />' }, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return { w, router, replace }
}

beforeEach(() => {
  setActivePinia(createPinia())
  get.mockReset().mockResolvedValue(detail())
  update.mockReset()
  list.mockReset().mockResolvedValue([
    { name: 'ltr', label: 'Long-term rental', enabled: true },
    { name: 'flip', label: 'Flip', enabled: true },
    { name: 'wholesale', label: 'Wholesale', enabled: false },
  ])
})

describe('Flip step list and redirects (REQ-907)', () => {
  it('a Flip deal shows the six Flip steps with Flip labels and no income step', async () => {
    get.mockResolvedValue(detail({ strategy: 'flip' }))
    const { w } = await mountAt('/app/deals/e1/financing')
    const labels = w.findAll('nav[aria-label="Evaluation steps"] ol button').map((b) => b.text().replace(/^\d+\s*/, '').replace(' (completed)', ''))
    expect(labels).toEqual(['Property', 'Purchase and loan', 'Rehab and ARV', 'Flip plan', 'Analysis', 'Decision'])
    expect(w.text()).toContain('Step 2 of 6')
    expect(w.get('h1').text()).toContain('Purchase and loan')
    expect(w.text()).not.toContain('(Optional)')
  })

  it('walks the Flip steps in order from Property to Decision with no LTR-only step', async () => {
    get.mockResolvedValue(detail({ strategy: 'flip' }))
    update.mockImplementation(async (_id, body) => detail({ strategy: 'flip', revision: body.expected_revision + 1 }))
    const { w, router } = await mountAt('/app/deals/e1/property')
    const seen = [router.currentRoute.value.params.step]
    for (let i = 0; i < 5; i++) {
      await w.findAll('button').find((b) => b.text().startsWith('Next'))!.trigger('click')
      await flushPromises()
      seen.push(router.currentRoute.value.params.step)
    }
    expect(seen).toEqual(['property', 'financing', 'value_add', 'flip', 'analysis', 'decision'])
  })

  it('redirects a step the Flip deal lacks to its first step, replacing the history entry', async () => {
    get.mockResolvedValue(detail({ strategy: 'flip' }))
    const { router, replace } = await mountAt('/app/deals/e1/income')
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(replace).toHaveBeenCalledWith({ name: 'deal-step', params: { id: 'e1', step: 'property' } })
  })

  it('redirects /flip on an LTR deal to property', async () => {
    const { router, replace } = await mountAt('/app/deals/e1/flip')
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(replace).toHaveBeenCalledOnce()
  })

  it('keeps the LTR flow unchanged: seven steps, value-add optional', async () => {
    const { w, router, replace } = await mountAt('/app/deals/e1/income')
    expect(router.currentRoute.value.params.step).toBe('income')
    expect(replace).not.toHaveBeenCalled()
    expect(w.text()).toContain('Step 2 of 7')
    expect(w.text()).toContain('(Optional)')
  })

  it('sets the document title from the strategy label', async () => {
    get.mockResolvedValue(detail({ strategy: 'flip' }))
    await mountAt('/app/deals/e1/value_add')
    expect(document.title).toBe('Rehab and ARV · Oak')
  })
})

describe('Change strategy (REQ-911)', () => {
  async function mountControl(over: Partial<EvaluationDetail> = {}) {
    get.mockResolvedValue(detail(over))
    const { w, router, replace } = await mountAt('/app/deals/e1/income')
    const control = mount(ChangeStrategy, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
    await flushPromises()
    return { w, control, router, replace }
  }

  it('lists only enabled strategies, states that inputs are kept, and PUTs strategy with expected_revision', async () => {
    const { control, router } = await mountControl()
    update.mockResolvedValue(detail({ strategy: 'flip', revision: 2 }))
    await control.get('[data-testid=change-strategy]').trigger('click')
    const dlg = control.get('[role=dialog]')
    expect(dlg.text()).toContain('All inputs are kept')
    expect(dlg.text()).toContain('outdated')
    expect(dlg.findAll('input[type=radio]').map((r) => r.attributes('value'))).toEqual(['ltr', 'flip'])
    await dlg.get('input[value=flip]').setValue(true)
    await control.get('[data-testid=change-strategy-confirm]').trigger('click')
    await flushPromises()
    expect(update).toHaveBeenCalledWith('e1', { expected_revision: 1, strategy: 'flip', inputs: {} })
    expect(useEvaluationStore().strategy).toBe('flip')
    expect(dealLabel('e1', useEvaluationStore())?.strategy).toBe('flip') // the header chip reads this
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(control.find('[role=dialog]').exists()).toBe(false)
    expect(control.get('[data-testid=change-strategy-status]').text()).toBe('Strategy changed to Flip.')
  })

  it('a stale revision shows the conflict message and keeps the strategy', async () => {
    const { control } = await mountControl()
    update.mockRejectedValue(new ApiError(409, 'REVISION_CONFLICT', 'conflict', [{ code: 'REVISION_CONFLICT', current_revision: 5 }]))
    await control.get('[data-testid=change-strategy]').trigger('click')
    await control.get('input[value=flip]').setValue(true)
    await control.get('[data-testid=change-strategy-confirm]').trigger('click')
    await flushPromises()
    expect(control.get('[data-testid=change-strategy-error]').text()).toContain('changed elsewhere')
    expect(useEvaluationStore().strategy).toBe('ltr')
  })

  it('is disabled on an archived evaluation', async () => {
    const { control } = await mountControl({ archived: true })
    expect(control.get('[data-testid=change-strategy]').attributes('disabled')).toBeDefined()
  })

  it('Escape closes the dialog and returns focus to the button', async () => {
    const { control } = await mountControl()
    const button = control.get('[data-testid=change-strategy]')
    ;(button.element as HTMLElement).focus()
    await button.trigger('click')
    await flushPromises()
    await control.get('[role=dialog]').trigger('keydown', { key: 'Escape' })
    expect(control.find('[role=dialog]').exists()).toBe(false)
    expect(document.activeElement).toBe(button.element)
  })
})
