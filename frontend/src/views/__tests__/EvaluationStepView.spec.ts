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

const detail = (over: Partial<EvaluationDetail> = {}): EvaluationDetail => ({
  id: 'e1',
  name: 'Oak',
  current_step: 'property',
  revision: 1,
  inputs: {
    property: { address: '1 Oak St', asset_type: 'Condo', state: 'Texas', sq_ft: 900, year_built: 1990 },
    purchase_price: 250000,
    expenses: { mode: 'itemized' },
    income: { monthly_rent: 2000, vacancy_pct: 5, vacancy_is_override: false },
    financing: { purchase_mode: 'financed', mode: 'LTV %', ltv_pct: 80, interest_rate_pct: 6, term_years: 30, closing_costs_pct: 3 },
  },
  results: {},
  ...over,
})

async function mountAt(path: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/app/deals/:id/:step', name: 'deal-step', component: View }, { path: '/app/deals/:id/history', name: 'deal-history', component: { template: '<div />' } }, { path: '/app/deals/:id/activity', name: 'deal-activity', component: { template: '<div />' } }, { path: '/app/deals/:id/actuals', name: 'deal-actuals', component: { template: '<div />' } }, { path: '/app/deals/:id/history/:kind/:recordId', name: 'deal-snapshot', component: { template: '<div />' } }, ],
  })
  await router.push(path)
  const w = mount({ template: '<RouterView />' }, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return { w, router }
}

beforeEach(() => {
  setActivePinia(createPinia())
  get.mockReset().mockResolvedValue(detail())
  update.mockReset().mockImplementation(async (_id, body) => detail({ revision: body.expected_revision + 1 }))
})

describe('EvaluationStepView', () => {
  it('loads by route id and shows saved values in labeled fields', async () => {
    const { w } = await mountAt('/app/deals/e1/property')
    expect(get).toHaveBeenCalledWith('e1')
    expect((w.get('#f-property-address').element as HTMLInputElement).value).toBe('1 Oak St')
    expect((w.get('#f-property-asset_type').element as HTMLSelectElement).value).toBe('Condo')
    expect((w.get('#f-top-purchase_price').element as HTMLInputElement).value).toBe('250000')
    expect(w.get('label[for="f-property-sq_ft"]').text()).toBe('Square feet')
    expect(w.text()).toContain('Step 1 of 7')
  })

  it('reloads when the id changes', async () => {
    const { w, router } = await mountAt('/app/deals/e1/property')
    get.mockResolvedValueOnce(detail({ id: 'e2', name: 'Elm' }))
    await router.push('/app/deals/e2/property')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('e2')
    expect(useEvaluationStore().id).toBe('e2')
    expect(w.text()).toContain('Elm')
  })

  it('shows not found for a missing evaluation', async () => {
    get.mockRejectedValueOnce(new ApiError(404, 'HTTP_404', 'Evaluation not found'))
    const { w } = await mountAt('/app/deals/nope/property')
    expect(w.get('[role="alert"]').text()).toContain('Evaluation not found.')
  })

  it('saves an edit on blur', async () => {
    const { w } = await mountAt('/app/deals/e1/income')
    await w.get('#f-income-monthly_rent').setValue('2,500')
    expect(update).not.toHaveBeenCalled()
    await w.get('#f-income-monthly_rent').trigger('blur')
    await flushPromises()
    expect(update).toHaveBeenCalledWith('e1', expect.objectContaining({ expected_revision: 1, inputs: { income: { monthly_rent: 2500 } } }))
  })

  it('blocks out-of-bounds values locally, linked by aria-describedby, without calling the API', async () => {
    const { w } = await mountAt('/app/deals/e1/financing')
    const input = w.get('#f-financing-ltv_pct')
    await input.setValue('0')
    await input.trigger('blur')
    await flushPromises()
    const err = w.get('#f-financing-ltv_pct-err')
    expect(err.text()).toContain('1 to 100')
    expect(input.attributes('aria-describedby')).toContain('f-financing-ltv_pct-err')
    expect(input.attributes('aria-invalid')).toBe('true')
    expect(update).not.toHaveBeenCalled()
    expect(w.get('#f-financing-ltv_pct-help').text()).toContain('1 to 100')
  })

  it('shows API 422 field errors next to the right field', async () => {
    update.mockRejectedValueOnce(
      new ApiError(422, 'VALIDATION_ERROR', 'Request payload validation failed.', [
        { field: 'body → inputs → property → state', message: 'must be a US state name', type: 'value_error' },
      ]),
    )
    const { w } = await mountAt('/app/deals/e1/property')
    await w.get('#f-property-state').setValue('Texas')
    await w.get('#f-property-state').trigger('change')
    await w.get('#f-property-state').trigger('blur')
    await flushPromises()
    expect(w.get('#f-property-state-err').text()).toContain('must be a US state name')
    expect(w.find('#f-property-address-err').exists()).toBe(false)
    expect(w.get('#f-property-state').attributes('aria-describedby')).toContain('f-property-state-err')
  })

  it('Next saves with the new step then navigates; a failed save keeps the user on the step', async () => {
    const { w, router } = await mountAt('/app/deals/e1/property')
    update.mockRejectedValueOnce(new ApiError(500, 'HTTP_500', 'boom'))
    await w.findAll('button').find((b) => b.text().startsWith('Next'))!.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.params.step).toBe('property')
    expect(w.text()).toContain('Not saved')

    await w.findAll('button').find((b) => b.text().startsWith('Next'))!.trigger('click')
    await flushPromises()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ current_step: 'income' }))
    expect(router.currentRoute.value.params.step).toBe('income')
    expect(w.get('h1').text()).toContain('Income')
  })

  it('income shows whether vacancy is a market default or an override', async () => {
    const { w } = await mountAt('/app/deals/e1/income')
    expect(w.get('[data-testid="vacancy-source"]').text()).toContain('Market default')
    await w.get('#f-income-vacancy_pct').setValue('9')
    expect(w.get('[data-testid="vacancy-source"]').text()).toContain('Your override')
    await w.get('#f-income-vacancy_pct').trigger('blur')
    await flushPromises()
    expect(update).toHaveBeenLastCalledWith('e1', expect.objectContaining({ inputs: { income: { vacancy_pct: 9, vacancy_is_override: true } } }))
  })

  it('financing is mortgage-only and swaps LTV and down payment by mode', async () => {
    const { w } = await mountAt('/app/deals/e1/financing')
    expect(w.text()).toContain('Financing availability depends on the property and the borrower')
    expect(w.find('#f-financing-ltv_pct').exists()).toBe(true)
    expect(w.find('#f-financing-down_payment').exists()).toBe(false)
    const options = w.findAll('#f-financing-mode option').map((o) => o.text())
    expect(options).toEqual(['Select…', 'LTV %', 'Down Payment $'])
    await w.get('#f-financing-mode').setValue('Down Payment $')
    await w.get('#f-financing-mode').trigger('change')
    expect(w.find('#f-financing-down_payment').exists()).toBe(true)
    expect(w.find('#f-financing-ltv_pct').exists()).toBe(false)
  })

  it('expenses lists every Appendix A line with period in help text', async () => {
    const { w } = await mountAt('/app/deals/e1/expenses')
    expect(w.findAll('fieldset.steps input:not([type=radio])')).toHaveLength(7)
    expect(w.get('#f-expenses-annual_insurance-help').text()).toContain('per year')
    expect(w.get('#f-expenses-monthly_hoa-help').text()).toContain('per month')
  })
})

describe('EvaluationStepView strategy label', () => {
  it('shows the strategy name, reading a missing strategy as Long-term rental', async () => {
    const { w } = await mountAt('/app/deals/e1/property')
    expect(w.get('[data-testid=strategy-label]').text()).toBe('Strategy: Long-term rental')
    get.mockResolvedValueOnce(detail({ id: 'e2', strategy: 'flip' }))
    const { w: w2 } = await mountAt('/app/deals/e2/property')
    expect(w2.get('[data-testid=strategy-label]').text()).toBe('Strategy: Flip')
  })
})
