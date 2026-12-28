import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError, type EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import View from '../EvaluationStepView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
  getEvaluation: vi.fn<typeof import('@/api/client').getEvaluation>(),
}))
import { getEvaluation, updateEvaluation } from '@/api/client'
const get = vi.mocked(getEvaluation)
const update = vi.mocked(updateEvaluation)

const detail = (archived?: boolean): EvaluationDetail => ({
  id: 'e1', name: 'Oak', current_step: 'income', revision: 1, archived,
  inputs: { income: { monthly_rent: 2000 } }, results: {},
})

async function mountAt(path: string) {
  const Stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/app/deals/:id/:step', name: 'deal-step', component: View },
      { path: '/app/deals/:id/history', name: 'deal-history', component: Stub },
      { path: '/app/deals/:id/activity', name: 'deal-activity', component: Stub },
      { path: '/app/deals/:id/actuals', name: 'deal-actuals', component: Stub },
      { path: '/app/deals/:id/history/:kind/:recordId', name: 'deal-snapshot', component: Stub },
      { path: '/app/deals', component: Stub },
    ],
  })
  await router.push(path)
  const w = mount({ template: '<RouterView />' }, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => {
  setActivePinia(createPinia())
  update.mockReset()
  get.mockReset()
})

describe('archived evaluation is read-only', () => {
  it('shows the banner, disables every control, and sends nothing on edit', async () => {
    get.mockResolvedValue(detail(true))
    const w = await mountAt('/app/deals/e1/income')
    const banner = w.get('[data-testid="archived-banner"]')
    expect(banner.text()).toContain('archived and read-only')
    expect(banner.get('a').attributes('href')).toBe('/app/deals')
    const controls = w.findAll('fieldset.steps input, fieldset.steps select, fieldset.steps button')
    expect(controls.length).toBeGreaterThan(0)
    expect(controls.every((c) => (c.element as HTMLInputElement).matches(':disabled'))).toBe(true)
    const store = useEvaluationStore()
    store.patchInputs({ income: { monthly_rent: 5 } })
    await store.flush()
    expect(update).not.toHaveBeenCalled()
    expect(w.text()).toContain('archived and read-only. Changes are not saved.')
    expect(w.findAll('a').some((a) => a.attributes('href') === '/app/deals/e1/history')).toBe(true)
  })

  it('value-add step is read-only when archived and Next reaches Analysis without any value-add data', async () => {
    get.mockResolvedValue(detail(true))
    const w = await mountAt('/app/deals/e1/value_add')
    const controls = w.findAll('fieldset.steps input, fieldset.steps button')
    expect(controls.length).toBeGreaterThan(0)
    expect(controls.every((c) => (c.element as HTMLInputElement).matches(':disabled'))).toBe(true)
    expect(w.text()).toContain('Optional')
    expect(w.text()).toContain('Next: Analysis')
  })

  it('archived preset-mismatch note button is disabled and sends nothing', async () => {
    get.mockResolvedValue({ ...detail(true), inputs: { value_add: { rehab_level: 'Heavy', rehab_rate_per_sqft: 20 } } })
    const w = await mountAt('/app/deals/e1/value_add')
    const btn = w.get('[data-testid=use-preset-rate]')
    expect((btn.element as HTMLButtonElement).matches(':disabled')).toBe(true)
    await btn.trigger('click')
    await useEvaluationStore().flush()
    expect(update).not.toHaveBeenCalled()
  })

  it('an unarchived evaluation shows no banner and enabled inputs', async () => {
    get.mockResolvedValue(detail(false))
    const w = await mountAt('/app/deals/e1/income')
    expect(w.find('[data-testid="archived-banner"]').exists()).toBe(false)
    expect((w.get('fieldset.steps input').element as HTMLInputElement).matches(':disabled')).toBe(false)
  })

  it('a 409 EVALUATION_ARCHIVED on save says archived and read-only, not a generic failure', async () => {
    get.mockResolvedValue(detail(false))
    update.mockRejectedValue(new ApiError(409, 'EVALUATION_ARCHIVED', 'archived'))
    const w = await mountAt('/app/deals/e1/income')
    const store = useEvaluationStore()
    store.patchInputs({ income: { monthly_rent: 5 } })
    await store.flush()
    await flushPromises()
    expect(update).toHaveBeenCalledTimes(1)
    expect(w.get('[role=status].save-status').text()).toContain('archived and read-only')
    expect(w.text()).not.toContain('Not saved — retry')
    expect(w.find('[data-testid="archived-banner"]').exists()).toBe(true)
  })
})
