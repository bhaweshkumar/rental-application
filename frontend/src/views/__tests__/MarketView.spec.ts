import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import { ApiError, type MarketFigure, type MarketResult, type ProviderState } from '@/api/client'
import MarketView from '../MarketView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getProviderState: vi.fn<typeof import('@/api/client').getProviderState>(),
  lookupMarket: vi.fn<typeof import('@/api/client').lookupMarket>(),
}))
import * as api from '@/api/client'
const m = vi.mocked(api)

const AT = '2026-12-24T00:00:00+00:00'
const state = (configured: boolean, consent: boolean): ProviderState => ({ configured, key_hint: configured ? '0000' : null, consent, consent_updated_at: null })
const fig = (o: Partial<MarketFigure>): MarketFigure => ({
  key: 'rent_estimate', label: 'Rent estimate', value: 2000, unit: 'usd_per_month', period: 'monthly', range_low: 1800, range_high: 2200,
  as_of: AT, source: 'RentCast', kind: 'provider_estimate', ...o,
})
const result = (o: Partial<MarketResult> = {}): MarketResult => ({
  address_used: '1 Test Way', cached: false, stale_reason: null, as_of: AT, source: 'RentCast',
  figures: [fig({}), fig({ key: 'value_estimate', label: 'Value estimate', value: null, unit: 'usd', period: 'point_in_time', range_low: null, range_high: null })],
  sections: [{ name: 'property', status: 'available', code: null }], ...o,
})
async function view(s: ProviderState = state(true, true)) {
  m.getProviderState.mockResolvedValue(s)
  const w = mount(MarketView, { global: { plugins: [PrimeVue], stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  return w
}
beforeEach(() => vi.resetAllMocks())

describe('MarketView', () => {
  it('no key: link to Settings, no form, no request', async () => {
    const w = await view(state(false, false))
    expect(w.find('[data-testid="market-no-key"]').exists()).toBe(true)
    expect(w.find('form').exists()).toBe(false)
    expect(m.lookupMarket).not.toHaveBeenCalled()
  })
  it('no consent: notice, no form, no request', async () => {
    const w = await view(state(true, false))
    expect(w.find('[data-testid="market-no-consent"]').exists()).toBe(true)
    expect(w.find('form').exists()).toBe(false)
    expect(m.lookupMarket).not.toHaveBeenCalled()
  })
  it('labels the field, states the request count, and Refresh appears only after a result', async () => {
    const w = await view()
    expect(w.get('label[for="market-address"]').text()).toBe('Property address')
    expect(w.text()).toContain('up to 3 requests')
    expect(w.text()).toContain('refresh uses up to 3 more')
    expect(w.find('[data-testid="market-refresh"]').exists()).toBe(false)
    expect(w.get('[role="status"]').attributes('aria-live')).toBe('polite')
  })
  it('shows each figure with source, date, unit words and range; null is Unavailable, never $0', async () => {
    m.lookupMarket.mockResolvedValue(result())
    const w = await view()
    await w.get('[data-testid="market-address"]').setValue('1 Test Way, Nowhere')
    await w.get('form').trigger('submit')
    await flushPromises()
    const rent = w.get('[data-testid="fig-rent_estimate"]').text()
    expect(rent).toContain('$2,000')
    expect(rent).toContain('per month')
    expect(rent).toContain('provider range $1,800 to $2,200')
    expect(rent).toContain('RentCast, retrieved')
    const val = w.get('[data-testid="fig-value_estimate"]').text()
    expect(val).toContain('Unavailable')
    expect(val).toContain('RentCast, retrieved')
    expect(w.text()).not.toContain('$0')
    expect(w.text()).toContain('not appraisals')
    expect(m.lookupMarket).toHaveBeenCalledWith('1 Test Way, Nowhere', false)
    expect(w.find('[data-testid="market-refresh"]').exists()).toBe(true)
  })
  it('refresh passes refresh=true', async () => {
    m.lookupMarket.mockResolvedValue(result())
    const w = await view()
    await w.get('[data-testid="market-address"]').setValue('1 Test Way, Nowhere')
    await w.get('form').trigger('submit')
    await flushPromises()
    await w.get('[data-testid="market-refresh"]').trigger('click')
    await flushPromises()
    expect(m.lookupMarket).toHaveBeenLastCalledWith('1 Test Way, Nowhere', true)
  })
  it('offline with cache: marked cached with the reason, figures kept', async () => {
    m.lookupMarket.mockResolvedValue(result({ cached: true, stale_reason: 'timeout' }))
    const w = await view()
    await w.get('[data-testid="market-address"]').setValue('1 Test Way, Nowhere')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid="market-cached"]').text()).toMatch(/^Cached, as of .*; RentCast did not answer in time$/)
    expect(w.find('[data-testid="fig-rent_estimate"]').exists()).toBe(true)
    expect(w.get('[data-testid="market-status"]').text()).toContain('cached')
  })
  it('partial: lists unavailable sections with a fixed message', async () => {
    m.lookupMarket.mockResolvedValue(result({ sections: [{ name: 'rent', status: 'unavailable', code: 'not_found' }] }))
    const w = await view()
    await w.get('[data-testid="market-address"]').setValue('1 Test Way, Nowhere')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid="market-partial"]').text()).toContain('rent (RentCast has no result for this address.)')
  })
  it.each([
    ['network', 502, 'RentCast could not be reached.'],
    ['auth', 502, 'RentCast rejected the API key.'],
    ['MARKET_LOCAL_LIMIT', 429, 'Too many market lookups this hour. Try again later.'],
  ])('error %s shows a fixed alert, never provider text', async (code, status, text) => {
    m.lookupMarket.mockRejectedValue(new ApiError(status, code, 'raw provider words'))
    const w = await view()
    await w.get('[data-testid="market-address"]').setValue('1 Test Way, Nowhere')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[role="alert"]').text()).toBe(text)
    expect(w.text()).not.toContain('raw provider words')
  })
  it('not_found renders the empty state', async () => {
    m.lookupMarket.mockRejectedValue(new ApiError(404, 'not_found', 'x'))
    const w = await view()
    await w.get('[data-testid="market-address"]').setValue('1 Test Way, Nowhere')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid="market-empty"]').text()).toContain('no result')
  })
  it('has no control that writes a deal', async () => {
    m.lookupMarket.mockResolvedValue(result())
    const w = await view()
    await w.get('[data-testid="market-address"]').setValue('1 Test Way, Nowhere')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.findAll('button').map((b) => b.text()).sort()).toEqual(['Look up', 'Refresh'])
  })
})
