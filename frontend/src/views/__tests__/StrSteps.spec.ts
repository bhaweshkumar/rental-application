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
  id: 'e1', name: 'Oak', current_step: 'property', revision: 1, strategy: 'str',
  inputs: { property: { address: '1 Oak St' }, purchase_price: 300000 }, results: {}, ...over,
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
    { name: 'str', label: 'Short-term rental', enabled: true },
  ])
})

describe('STR step list and redirects (REQ-1207)', () => {
  it('shows the five STR steps with STR labels and no other strategy step', async () => {
    const { w } = await mountAt('/app/deals/e1/property')
    const labels = w.findAll('nav[aria-label="Evaluation steps"] ol button').map((b) => b.text().replace(/^\d+\s*/, '').replace(' (completed)', ''))
    expect(labels).toEqual(['Property', 'Financing', 'STR plan', 'Analysis', 'Decision'])
    expect(w.text()).toContain('Step 1 of 5')
    expect(w.text()).not.toContain('(Optional)')
  })

  it.each(['income', 'expenses', 'value_add', 'flip', 'wholesale'])('redirects /%s on an STR deal to property, replacing the history entry', async (step) => {
    const { router, replace } = await mountAt(`/app/deals/e1/${step}`)
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(replace).toHaveBeenCalledWith({ name: 'deal-step', params: { id: 'e1', step: 'property' } })
  })

  it.each(['ltr', 'flip', 'wholesale'])('redirects /str on a %s deal to its first step', async (strategy) => {
    get.mockResolvedValue(detail({ strategy }))
    const { router, replace } = await mountAt('/app/deals/e1/str')
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(replace).toHaveBeenCalledOnce()
  })

  it('keeps the financing step on an STR deal', async () => {
    const { router, replace } = await mountAt('/app/deals/e1/financing')
    expect(router.currentRoute.value.params.step).toBe('financing')
    expect(replace).not.toHaveBeenCalled()
  })

  it('walks the STR steps in order from Property to Decision', async () => {
    update.mockImplementation(async (_id, body) => detail({ revision: body.expected_revision + 1 }))
    const { w, router } = await mountAt('/app/deals/e1/property')
    const seen = [router.currentRoute.value.params.step]
    for (let i = 0; i < 4; i++) {
      await w.findAll('button').find((b) => b.text().startsWith('Next'))!.trigger('click')
      await flushPromises()
      seen.push(router.currentRoute.value.params.step)
    }
    expect(seen).toEqual(['property', 'financing', 'str', 'analysis', 'decision'])
  })

  it('keeps the LTR flow unchanged: seven steps', async () => {
    get.mockResolvedValue(detail({ strategy: 'ltr' }))
    const { w, router, replace } = await mountAt('/app/deals/e1/income')
    expect(router.currentRoute.value.params.step).toBe('income')
    expect(replace).not.toHaveBeenCalled()
    expect(w.text()).toContain('Step 2 of 7')
  })
})

describe('Property step copy (D6, REQ-1211)', () => {
  it('hides Rent-ready repairs on an STR deal and shows it on LTR', async () => {
    const str = await mountAt('/app/deals/e1/property')
    expect(str.w.text()).not.toContain('Rent-ready repairs')
    expect(str.w.find('#f-top-purchase_price').exists()).toBe(true)
    str.w.unmount()
    setActivePinia(createPinia())
    get.mockResolvedValue(detail({ strategy: 'ltr' }))
    const ltr = await mountAt('/app/deals/e1/property')
    expect(ltr.w.text()).toContain('Rent-ready repairs')
  })
})

describe('Change strategy lists Short-term rental (REQ-1211)', () => {
  it('offers all four, and switching from LTR lands on the first STR step', async () => {
    get.mockResolvedValue(detail({ strategy: 'ltr' }))
    const { router } = await mountAt('/app/deals/e1/income')
    const control = mount(ChangeStrategy, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
    await flushPromises()
    update.mockResolvedValue(detail({ strategy: 'str', revision: 2 }))
    await control.get('[data-testid=change-strategy]').trigger('click')
    const dlg = control.get('[role=dialog]')
    expect(dlg.findAll('input[type=radio]').map((r) => r.attributes('value'))).toEqual(['ltr', 'flip', 'wholesale', 'str'])
    await dlg.get('input[value=str]').setValue(true)
    await control.get('[data-testid=change-strategy-confirm]').trigger('click')
    await flushPromises()
    expect(update).toHaveBeenCalledWith('e1', { expected_revision: 1, strategy: 'str', inputs: {} })
    expect(useEvaluationStore().strategy).toBe('str')
    expect(router.currentRoute.value.params.step).toBe('property')
  })
})
