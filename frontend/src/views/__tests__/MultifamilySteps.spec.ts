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
  id: 'e1', name: 'Oak', current_step: 'property', revision: 1, strategy: 'multifamily',
  inputs: { property: { address: '1 Oak St' }, purchase_price: 500000 }, results: {}, ...over,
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
  list.mockReset().mockResolvedValue(['ltr:Long-term rental', 'flip:Flip', 'wholesale:Wholesale', 'str:Short-term rental', 'multifamily:Multifamily'].map((x) => ({ name: x.split(':')[0]!, label: x.split(':')[1]!, enabled: true })))
})

describe('Multifamily step list and redirects (REQ-1907)', () => {
  it('shows the five steps with the Unit mix label and no other strategy step', async () => {
    const { w } = await mountAt('/app/deals/e1/property')
    const labels = w.findAll('nav[aria-label="Evaluation steps"] ol button').map((b) => b.text().replace(/^\d+\s*/, '').replace(' (completed)', ''))
    expect(labels).toEqual(['Property', 'Financing', 'Unit mix', 'Analysis', 'Decision'])
    expect(w.text()).toContain('Step 1 of 5')
  })

  it.each(['income', 'expenses', 'value_add'])('redirects /%s to property, replacing the history entry', async (step) => {
    const { router, replace } = await mountAt(`/app/deals/e1/${step}`)
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(replace).toHaveBeenCalledWith({ name: 'deal-step', params: { id: 'e1', step: 'property' } })
  })

  it.each(['ltr', 'flip', 'wholesale', 'str'])('redirects /multifamily on a %s deal to its first step', async (strategy) => {
    get.mockResolvedValue(detail({ strategy }))
    const { router, replace } = await mountAt('/app/deals/e1/multifamily')
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(replace).toHaveBeenCalledOnce()
  })

  it('walks the steps in order from Property to Decision', async () => {
    update.mockImplementation(async (_id, body) => detail({ revision: body.expected_revision + 1 }))
    const { w, router } = await mountAt('/app/deals/e1/property')
    const seen = [router.currentRoute.value.params.step]
    for (let i = 0; i < 4; i++) {
      await w.findAll('button').find((b) => b.text().startsWith('Next'))!.trigger('click')
      await flushPromises()
      seen.push(router.currentRoute.value.params.step)
    }
    expect(seen).toEqual(['property', 'financing', 'multifamily', 'analysis', 'decision'])
  })

  it('hides Rent-ready repairs on a Multifamily deal (D11) and keeps LTR unchanged', async () => {
    const mf = await mountAt('/app/deals/e1/property')
    expect(mf.w.text()).not.toContain('Rent-ready repairs')
    mf.w.unmount()
    setActivePinia(createPinia())
    get.mockResolvedValue(detail({ strategy: 'ltr' }))
    const ltr = await mountAt('/app/deals/e1/income')
    expect(ltr.w.text()).toContain('Step 2 of 7')
  })
})

describe('Change strategy lists Multifamily (REQ-1911)', () => {
  it('offers it, and switching from LTR lands on the first step with replace', async () => {
    get.mockResolvedValue(detail({ strategy: 'ltr' }))
    const { router } = await mountAt('/app/deals/e1/income')
    const control = mount(ChangeStrategy, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
    await flushPromises()
    update.mockResolvedValue(detail({ strategy: 'multifamily', revision: 2 }))
    await control.get('[data-testid=change-strategy]').trigger('click')
    const dlg = control.get('[role=dialog]')
    expect(dlg.findAll('input[type=radio]').map((r) => r.attributes('value'))).toContain('multifamily')
    await dlg.get('input[value=multifamily]').setValue(true)
    await control.get('[data-testid=change-strategy-confirm]').trigger('click')
    await flushPromises()
    expect(update).toHaveBeenCalledWith('e1', { expected_revision: 1, strategy: 'multifamily', inputs: {} })
    expect(useEvaluationStore().strategy).toBe('multifamily')
    expect(router.currentRoute.value.params.step).toBe('property')
  })
})
