import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { EvaluationDetail } from '@/api/client'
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
  id: 'e1', name: 'Oak', current_step: 'property', revision: 1, strategy: 'wholesale',
  inputs: { property: { address: '1 Oak St' }, purchase_price: 150000 }, results: {}, ...over,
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
    { name: 'wholesale', label: 'Wholesale', enabled: true },
    { name: 'str', label: 'Short-term rental', enabled: false },
  ])
})

describe('Wholesale step list and redirects (REQ-1007)', () => {
  it('shows the four Wholesale steps with Wholesale labels and no LTR or Flip-only step', async () => {
    const { w } = await mountAt('/app/deals/e1/property')
    const labels = w.findAll('nav[aria-label="Evaluation steps"] ol button').map((b) => b.text().replace(/^\d+\s*/, '').replace(' (completed)', ''))
    expect(labels).toEqual(['Property', 'Wholesale plan', 'Analysis', 'Decision'])
    expect(w.text()).toContain('Step 1 of 4')
    expect(w.text()).not.toContain('(Optional)')
  })

  it.each(['financing', 'income', 'expenses', 'value_add', 'flip'])('redirects /%s on a Wholesale deal to property, replacing the history entry', async (step) => {
    const { router, replace } = await mountAt(`/app/deals/e1/${step}`)
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(replace).toHaveBeenCalledWith({ name: 'deal-step', params: { id: 'e1', step: 'property' } })
  })

  it.each(['ltr', 'flip'])('redirects /wholesale on a %s deal to its first step', async (strategy) => {
    get.mockResolvedValue(detail({ strategy }))
    const { router, replace } = await mountAt('/app/deals/e1/wholesale')
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(replace).toHaveBeenCalledOnce()
  })

  it('walks the Wholesale steps in order from Property to Decision', async () => {
    update.mockImplementation(async (_id, body) => detail({ revision: body.expected_revision + 1 }))
    const { w, router } = await mountAt('/app/deals/e1/property')
    const seen = [router.currentRoute.value.params.step]
    for (let i = 0; i < 3; i++) {
      await w.findAll('button').find((b) => b.text().startsWith('Next'))!.trigger('click')
      await flushPromises()
      seen.push(router.currentRoute.value.params.step)
    }
    expect(seen).toEqual(['property', 'wholesale', 'analysis', 'decision'])
  })

  it('renders the Wholesale plan on its own step and sets the title', async () => {
    const { w } = await mountAt('/app/deals/e1/wholesale')
    expect(w.get('h1').text()).toContain('Wholesale plan')
    expect(w.find('#f-wholesale-assignment_fee').exists()).toBe(true)
    expect(document.title).toBe('Wholesale plan · Oak')
  })

  it('keeps the LTR flow unchanged: seven steps', async () => {
    get.mockResolvedValue(detail({ strategy: 'ltr' }))
    const { w, router, replace } = await mountAt('/app/deals/e1/income')
    expect(router.currentRoute.value.params.step).toBe('income')
    expect(replace).not.toHaveBeenCalled()
    expect(w.text()).toContain('Step 2 of 7')
  })
})

describe('Change strategy lists Wholesale (REQ-1011)', () => {
  it('offers LTR, Flip and Wholesale, and switching lands on the first Wholesale step', async () => {
    get.mockResolvedValue(detail({ strategy: 'ltr' }))
    const { router } = await mountAt('/app/deals/e1/income')
    const control = mount(ChangeStrategy, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
    await flushPromises()
    update.mockResolvedValue(detail({ strategy: 'wholesale', revision: 2 }))
    await control.get('[data-testid=change-strategy]').trigger('click')
    const dlg = control.get('[role=dialog]')
    expect(dlg.findAll('input[type=radio]').map((r) => r.attributes('value'))).toEqual(['ltr', 'flip', 'wholesale'])
    await dlg.get('input[value=wholesale]').setValue(true)
    await control.get('[data-testid=change-strategy-confirm]').trigger('click')
    await flushPromises()
    expect(update).toHaveBeenCalledWith('e1', { expected_revision: 1, strategy: 'wholesale', inputs: {} })
    expect(useEvaluationStore().strategy).toBe('wholesale')
    expect(router.currentRoute.value.params.step).toBe('property')
  })
})
