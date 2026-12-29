import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import PrimeVue from 'primevue/config'

import { ApiError, type CriteriaDefaults } from '@/api/client'
import DealSettingsView from '../DealSettingsView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getCriteriaDefaults: vi.fn<typeof import('@/api/client').getCriteriaDefaults>(),
  putCriteriaDefaults: vi.fn<typeof import('@/api/client').putCriteriaDefaults>(),
}))
import * as api from '@/api/client'
const m = vi.mocked(api)

const base: CriteriaDefaults = { monthly_cash_flow_target: null, dscr_target: null, built_in: { monthly_cash_flow_target: 300, dscr_target: 1.2 }, updated_at: null }

async function view(initial: CriteriaDefaults = base) {
  m.getCriteriaDefaults.mockResolvedValue(initial)
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<i />' } }] })
  const w = mount(DealSettingsView, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}
const cf = (w: Awaited<ReturnType<typeof view>>) => w.get('#ds-monthly_cash_flow_target')
const dscr = (w: Awaited<ReturnType<typeof view>>) => w.get('#ds-dscr_target')
beforeEach(() => vi.resetAllMocks())

describe('DealSettingsView', () => {
  it('shows labels with units, the built-in hint, and the estimates copy', async () => {
    const w = await view()
    expect(w.text()).toContain('Monthly cash flow target (US dollars per month)')
    expect(w.text()).toContain('DSCR target (ratio)')
    expect(w.text()).toContain('Built-in: $300.00')
    expect(w.text()).toContain('Built-in: 1.20x')
    expect(w.text()).toContain('not advice')
  })

  it('empty saves as null, 0 saves as 0, a value saves as typed', async () => {
    const w = await view()
    m.putCriteriaDefaults.mockResolvedValue({ ...base, monthly_cash_flow_target: 0, dscr_target: 1.35 })
    await cf(w).setValue('0')
    await dscr(w).setValue('1.35')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(m.putCriteriaDefaults).toHaveBeenLastCalledWith({ monthly_cash_flow_target: 0, dscr_target: 1.35 })
    expect(w.get('[data-testid="save-status"]').text()).toBe('Default targets saved.')
    expect((cf(w).element as HTMLInputElement).value).toBe('0')

    m.putCriteriaDefaults.mockResolvedValue(base)
    await cf(w).setValue('')
    await dscr(w).setValue('')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(m.putCriteriaDefaults).toHaveBeenLastCalledWith({ monthly_cash_flow_target: null, dscr_target: null })
  })

  it('loads stored values, and Reset to built-in clears one field', async () => {
    const w = await view({ ...base, monthly_cash_flow_target: 500, dscr_target: 1.35 })
    expect((cf(w).element as HTMLInputElement).value).toBe('500')
    await w.get('[data-testid="reset-monthly_cash_flow_target"]').trigger('click')
    expect((cf(w).element as HTMLInputElement).value).toBe('')
    expect((dscr(w).element as HTMLInputElement).value).toBe('1.35')
  })

  it('a 422 shows next to the field, links it by aria-describedby, and keeps the typed text', async () => {
    const w = await view()
    m.putCriteriaDefaults.mockRejectedValue(new ApiError(422, 'VALIDATION_ERROR', 'bad', [{ field: 'body → dscr_target', message: 'Input should be at most 100' }]))
    await dscr(w).setValue('1.5')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('#ds-dscr_target-err').text()).toContain('Input should be at most 100')
    expect(dscr(w).attributes('aria-describedby')).toContain('ds-dscr_target-err')
    expect((dscr(w).element as HTMLInputElement).value).toBe('1.5')
  })

  it('a non-numeric or negative value is rejected locally and sends nothing', async () => {
    const w = await view()
    await cf(w).setValue('-5')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(m.putCriteriaDefaults).not.toHaveBeenCalled()
    expect(w.get('#ds-monthly_cash_flow_target-err').text()).toContain('Enter a value from 0')
    expect(cf(w).classes()).toContain('p-invalid')
  })

  it('a failed save without field errors keeps the text and says so', async () => {
    const w = await view()
    m.putCriteriaDefaults.mockRejectedValue(new ApiError(0, 'NETWORK', 'down'))
    await cf(w).setValue('250')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect((cf(w).element as HTMLInputElement).value).toBe('250')
    expect(w.get('[data-testid="save-status"]').text()).toContain('Could not save')
  })

  it('a load failure shows an inline error with retry', async () => {
    m.getCriteriaDefaults.mockRejectedValueOnce(new ApiError(500, 'X', 'x'))
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<i />' } }] })
    const w = mount(DealSettingsView, { global: { plugins: [router, PrimeVue] } })
    await flushPromises()
    expect(w.get('[data-testid="load-error"]').text()).toContain('built-in targets')
    m.getCriteriaDefaults.mockResolvedValue(base)
    await w.get('[data-testid="load-error"] button').trigger('click')
    await flushPromises()
    expect(w.find('form').exists()).toBe(true)
  })

  it('clears the stale saved status when a field is reset or edited', async () => {
    const w = await view({ ...base, monthly_cash_flow_target: 500 })
    m.putCriteriaDefaults.mockResolvedValue({ ...base, monthly_cash_flow_target: 500 })
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid="save-status"]').text()).toBe('Default targets saved.')
    await w.get('[data-testid="reset-monthly_cash_flow_target"]').trigger('click')
    expect(w.get('[data-testid="save-status"]').text()).toBe('')
    await w.get('form').trigger('submit')
    await flushPromises()
    await cf(w).setValue('7')
    expect(w.get('[data-testid="save-status"]').text()).toBe('')
  })

  it('ignores a second submit while a save is in flight', async () => {
    const w = await view()
    m.putCriteriaDefaults.mockReturnValue(new Promise(() => {}))
    await w.get('form').trigger('submit')
    await w.get('form').trigger('submit')
    expect(m.putCriteriaDefaults).toHaveBeenCalledTimes(1)
  })
})
