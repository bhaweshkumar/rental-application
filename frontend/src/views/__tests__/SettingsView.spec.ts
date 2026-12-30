import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import { ApiError, type LookupResult, type ProviderState } from '@/api/client'
import SettingsView from '../SettingsView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getProviderState: vi.fn<typeof import('@/api/client').getProviderState>(),
  saveProviderKey: vi.fn<typeof import('@/api/client').saveProviderKey>(),
  removeProviderKey: vi.fn<typeof import('@/api/client').removeProviderKey>(),
  setProviderConsent: vi.fn<typeof import('@/api/client').setProviderConsent>(),
  testProvider: vi.fn<typeof import('@/api/client').testProvider>(),
  lookupProvider: vi.fn<typeof import('@/api/client').lookupProvider>(),
  getWebhookState: vi.fn<typeof import('@/api/client').getWebhookState>(),
  generateWebhookSecret: vi.fn<typeof import('@/api/client').generateWebhookSecret>(),
  deleteWebhookSecret: vi.fn<typeof import('@/api/client').deleteWebhookSecret>(),
}))
import * as api from '@/api/client'
const m = vi.mocked(api)

const off: ProviderState = { configured: false, key_hint: null, consent: false, consent_updated_at: null }
const saved: ProviderState = { configured: true, key_hint: '0000', consent: false, consent_updated_at: null }
const shortKey: ProviderState = { ...saved, key_hint: '00' }
const ready: ProviderState = { ...saved, consent: true, consent_updated_at: '2026-12-24T00:00:00+00:00' }
const meta = { source: 'RentCast', retrieved_at: '2026-12-24T00:00:00+00:00' }

const hookOff = { configured: false, key_hint: null, endpoint: '/api/v1/webhooks/leads' }
async function view(state: ProviderState = off, hook: api.WebhookState = hookOff) {
  m.getProviderState.mockResolvedValue(state)
  m.getWebhookState.mockResolvedValue(hook)
  const w = mount(SettingsView, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => vi.resetAllMocks())

describe('SettingsView', () => {
  it('not configured: password field without autofill, no hint, test and lookup disabled', async () => {
    const w = await view()
    const input = w.get('input[type=password]')
    expect(input.attributes('autocomplete')).toBe('off')
    expect(w.text()).toContain('No key saved')
    expect(w.get('[data-testid=test-connection]').attributes('disabled')).toBeDefined()
    expect(w.get('[data-testid=lookup-run]').attributes('disabled')).toBeDefined()
  })

  it('saving shows only the last 4 characters and clears the field', async () => {
    m.saveProviderKey.mockResolvedValue(saved)
    const w = await view()
    await w.get('input[type=password]').setValue('test-key-0000')
    await w.get('form[data-testid=key-form]').trigger('submit')
    await flushPromises()
    expect(m.saveProviderKey).toHaveBeenCalledWith('test-key-0000')
    expect(w.text()).toContain('ending 0000')
    expect(w.text()).not.toContain('test-key-0000')
    expect((w.get('input[type=password]').element as HTMLInputElement).value).toBe('')
    expect(w.get('[role=status]').text()).toContain('saved')
  })

  it('shows whatever hint the server sends (2 characters for short keys)', async () => {
    const w = await view(shortKey)
    expect(w.text()).toContain('ending 00.')
  })

  it('removes the key', async () => {
    m.removeProviderKey.mockResolvedValue(off)
    const w = await view(saved)
    await w.get('[data-testid=remove-key]').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('No key saved')
  })

  it('consent is off by default, shows the full notice and toggles', async () => {
    m.setProviderConsent.mockResolvedValue({ ...saved, consent: true })
    const w = await view(saved)
    const box = w.get('input[data-testid=consent]')
    expect((box.element as HTMLInputElement).checked).toBe(false)
    expect(w.text()).toContain('sends the property address you enter to RentCast')
    expect(w.text()).toContain('counts against your RentCast quota')
    expect(w.get('[data-testid=test-connection]').attributes('disabled')).toBeDefined()
    await box.setValue(true)
    await flushPromises()
    expect(m.setProviderConsent).toHaveBeenCalledWith(true)
    expect(w.get('[data-testid=test-connection]').attributes('disabled')).toBeUndefined()
  })

  it('test connection states the quota use and reports success and failure codes', async () => {
    const w = await view(ready)
    expect(w.text()).toContain('uses one request')
    m.testProvider.mockResolvedValueOnce({ ok: true, code: null })
    await w.get('[data-testid=test-connection]').trigger('click')
    await flushPromises()
    expect(w.get('[data-testid=test-result]').text()).toContain('Connection works')
    m.testProvider.mockResolvedValueOnce({ ok: false, code: 'auth' })
    await w.get('[data-testid=test-connection]').trigger('click')
    await flushPromises()
    expect(w.get('[data-testid=test-result]').text()).toContain('rejected the API key')
  })

  it('lookup shows the per-lookup notice, mixed sections and Unavailable never 0', async () => {
    const result: LookupResult = {
      property: { status: 'available', data: { formatted_address: '1 Test Way', property_type: 'Single Family', bedrooms: 3, bathrooms: null, square_feet: null, year_built: 1990, lot_size: null, latest_annual_property_tax: 2400, tax_year: 2023, asset_type_suggestion: null, ...meta } },
      rent: { status: 'unavailable', code: 'not_found', message: 'x' },
      value: { status: 'available', data: { estimate: 250000, range_low: 230000, range_high: null, comparable_count: 0, ...meta } },
    }
    m.lookupProvider.mockResolvedValue(result)
    const w = await view(ready)
    expect(w.text()).toContain('sends this address to RentCast and uses up to 3 requests')
    await w.get('input[data-testid=lookup-address]').setValue('1 Test Way')
    await w.get('form[data-testid=lookup-form]').trigger('submit')
    await flushPromises()
    expect(m.lookupProvider).toHaveBeenCalledWith('1 Test Way')
    const out = w.get('[data-testid=lookup-result]')
    expect(out.text()).toContain('Single Family')
    expect(out.get('[data-testid=prop-bathrooms]').text()).toBe('Unavailable')
    expect(out.get('[data-testid=prop-square_feet]').text()).toBe('Unavailable')
    expect(out.get('[data-testid=rent-section]').text()).toContain('no result for this address')
    expect(out.get('[data-testid=value-range]').text()).toContain('Unavailable')
    expect(out.text()).toContain("provider's stated confidence interval")
    expect(out.text()).not.toMatch(/\$0\b/)
  })

  it('shows the hosted-mode message and hides the controls', async () => {
    m.getProviderState.mockRejectedValue(new ApiError(403, 'PROVIDER_LOCAL_ONLY', 'x'))
    const w = mount(SettingsView, { global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(w.text()).toContain('available only when the app runs locally')
    expect(w.find('input[type=password]').exists()).toBe(false)
  })

  it('maps a gating error from the server to a fixed message', async () => {
    m.lookupProvider.mockRejectedValue(new ApiError(409, 'PROVIDER_CONSENT_REQUIRED', 'x'))
    const w = await view(ready)
    await w.get('input[data-testid=lookup-address]').setValue('1 Test Way')
    await w.get('form[data-testid=lookup-form]').trigger('submit')
    await flushPromises()
    expect(w.get('[role=alert]').text()).toContain('Turn on')
  })

  describe('webhook section (REQ-539)', () => {
    it('off: shows endpoint, generate shows the secret once with a copy button and warning', async () => {
      const w = await view()
      expect(w.get('[data-testid=webhook-endpoint]').text()).toBe('/api/v1/webhooks/leads')
      expect(w.get('[data-testid=webhook-state]').text()).toContain('off')
      expect(w.text()).toContain('does not expose itself publicly')
      m.generateWebhookSecret.mockResolvedValue({ ...hookOff, configured: true, key_hint: 'wxyz', secret: 'dummy-secret-abcdwxyz' })
      await w.get('[data-testid=webhook-generate]').trigger('click')
      await flushPromises()
      expect(w.get('[data-testid=webhook-secret]').text()).toBe('dummy-secret-abcdwxyz')
      expect(w.text()).toContain('cannot be shown again')
      expect(w.get('[data-testid=webhook-copy]').text()).toBe('Copy secret')
      expect(w.get('[data-testid=webhook-generate]').text()).toBe('Rotate secret')
      expect(w.get('[data-testid=webhook-secret]').attributes('tabindex')).toBe('-1')
    })

    it('configured: shows only the hint; delete clears the secret', async () => {
      const w = await view(off, { ...hookOff, configured: true, key_hint: 'wxyz' })
      expect(w.get('[data-testid=webhook-state]').text()).toContain('wxyz')
      expect(w.find('[data-testid=webhook-secret]').exists()).toBe(false)
      m.deleteWebhookSecret.mockResolvedValue(hookOff)
      await w.get('[data-testid=webhook-delete]').trigger('click')
      await w.get('[data-testid=webhook-confirm]').trigger('click')
      await flushPromises()
      expect(w.get('[data-testid=webhook-state]').text()).toContain('off')
      expect(w.find('[data-testid=webhook-delete]').exists()).toBe(false)
    })

    it('secret is not kept in state after display; delete clears it and focuses Generate', async () => {
      const w = await view(off, { ...hookOff, configured: true, key_hint: 'wxyz' })
      m.generateWebhookSecret.mockResolvedValue({ ...hookOff, configured: true, key_hint: 'wxyz', secret: 'dummy-secret-abcdwxyz' })
      await w.get('[data-testid=webhook-generate]').trigger('click')
      await w.get('[data-testid=webhook-confirm]').trigger('click')
      await flushPromises()
      const vm = w.vm as unknown as { hook: Record<string, unknown> }
      expect(JSON.stringify(vm.hook)).not.toContain('dummy-secret')
      expect(vm.hook).not.toHaveProperty('secret')
      m.deleteWebhookSecret.mockResolvedValue(hookOff)
      await w.get('[data-testid=webhook-delete]').trigger('click')
      await w.get('[data-testid=webhook-confirm]').trigger('click')
      await flushPromises()
      expect(w.find('[data-testid=webhook-secret]').exists()).toBe(false)
      expect(w.text()).not.toContain('dummy-secret')
    })

    it('shows an error when the webhook state cannot load', async () => {
      m.getProviderState.mockResolvedValue(off)
      m.getWebhookState.mockRejectedValue(new Error('x'))
      const w = mount(SettingsView, { attachTo: document.body, global: { plugins: [PrimeVue] } })
      await flushPromises()
      expect(w.get('[data-testid=webhook-error]').text()).toContain('Could not load webhook settings')
      w.unmount()
    })

    it('focus returns to Generate after Delete', async () => {
      m.getProviderState.mockResolvedValue(off)
      m.getWebhookState.mockResolvedValue({ ...hookOff, configured: true, key_hint: 'wxyz' })
      const w = mount(SettingsView, { attachTo: document.body, global: { plugins: [PrimeVue] } })
      await flushPromises()
      m.deleteWebhookSecret.mockResolvedValue(hookOff)
      await w.get('[data-testid=webhook-delete]').trigger('click')
      await w.get('[data-testid=webhook-confirm]').trigger('click')
      await flushPromises()
      expect(document.activeElement).toBe(w.get('[data-testid=webhook-generate]').element)
      w.unmount()
    })
  })

  describe('H5 hardening (Phase 33 audit D1 to D3)', () => {
    it('D1: reverts the consent checkbox when the save fails', async () => {
      m.setProviderConsent.mockRejectedValue(new ApiError(500, 'X', 'boom'))
      const w = await view(saved)
      const box = w.get('input[data-testid=consent]')
      await box.setValue(true)
      await flushPromises()
      expect((box.element as HTMLInputElement).checked).toBe(false)
      expect(w.find('[role=alert]').exists()).toBe(true)
    })

    async function withResults() {
      m.testProvider.mockResolvedValue({ ok: true, code: null })
      m.lookupProvider.mockResolvedValue({
        property: { status: 'unavailable', code: 'not_found', message: 'x' },
        rent: { status: 'unavailable', code: 'not_found', message: 'x' },
        value: { status: 'unavailable', code: 'not_found', message: 'x' },
      })
      const w = await view(ready)
      await w.get('[data-testid=test-connection]').trigger('click')
      await w.get('input[data-testid=lookup-address]').setValue('1 Test Way')
      await w.get('form[data-testid=lookup-form]').trigger('submit')
      await flushPromises()
      expect(w.find('[data-testid=test-result]').exists()).toBe(true)
      expect(w.find('[data-testid=lookup-result]').exists()).toBe(true)
      return w
    }

    it('D2: removing the key clears the test and lookup results', async () => {
      const w = await withResults()
      m.removeProviderKey.mockResolvedValue(off)
      await w.get('[data-testid=remove-key]').trigger('click')
      await flushPromises()
      expect(w.find('[data-testid=test-result]').exists()).toBe(false)
      expect(w.find('[data-testid=lookup-result]').exists()).toBe(false)
    })

    it('D2: turning consent off clears the test and lookup results', async () => {
      const w = await withResults()
      m.setProviderConsent.mockResolvedValue(saved)
      await w.get('input[data-testid=consent]').setValue(false)
      await flushPromises()
      expect(w.find('[data-testid=test-result]').exists()).toBe(false)
      expect(w.find('[data-testid=lookup-result]').exists()).toBe(false)
    })

    const dialog = (w: Awaited<ReturnType<typeof view>>) => w.find('[role=dialog]')

    it('D3: Delete asks first; Cancel changes nothing, Confirm deletes', async () => {
      const w = await view(off, { ...hookOff, configured: true, key_hint: 'wxyz' })
      m.deleteWebhookSecret.mockResolvedValue(hookOff)
      await w.get('[data-testid=webhook-delete]').trigger('click')
      expect(dialog(w).exists()).toBe(true)
      expect(dialog(w).text()).toContain('Lead intake stops')
      expect(m.deleteWebhookSecret).not.toHaveBeenCalled()
      await w.get('[data-testid=webhook-cancel]').trigger('click')
      expect(dialog(w).exists()).toBe(false)
      expect(m.deleteWebhookSecret).not.toHaveBeenCalled()
      await w.get('[data-testid=webhook-delete]').trigger('click')
      await w.get('[data-testid=webhook-confirm]').trigger('click')
      await flushPromises()
      expect(m.deleteWebhookSecret).toHaveBeenCalledTimes(1)
      expect(dialog(w).exists()).toBe(false)
    })

    it('D3: Rotate asks first when a secret exists; Generate with none does not', async () => {
      const first = await view()
      m.generateWebhookSecret.mockResolvedValue({ ...hookOff, configured: true, key_hint: 'wxyz', secret: 'dummy-secret-abcdwxyz' })
      await first.get('[data-testid=webhook-generate]').trigger('click')
      await flushPromises()
      expect(dialog(first).exists()).toBe(false)
      expect(m.generateWebhookSecret).toHaveBeenCalledTimes(1)

      m.generateWebhookSecret.mockClear()
      const w = await view(off, { ...hookOff, configured: true, key_hint: 'wxyz' })
      await w.get('[data-testid=webhook-generate]').trigger('click')
      expect(dialog(w).text()).toContain('old secret stops working')
      expect(m.generateWebhookSecret).not.toHaveBeenCalled()
      await w.get('[data-testid=webhook-confirm]').trigger('click')
      await flushPromises()
      expect(m.generateWebhookSecret).toHaveBeenCalledTimes(1)
    })
  })
})
