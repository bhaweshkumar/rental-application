import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/api/client', async (orig) => ({ ...(await orig<typeof import('@/api/client')>()), createListing: vi.fn<typeof import('@/api/client').createListing>() }))
import { ApiError, createListing, type Listing } from '@/api/client'
import ListingForm from '../ListingForm.vue'

const mnt = () => mount(ListingForm, { props: { unitId: 'u1' }, global: { plugins: [PrimeVue] } })
const set = (w: ReturnType<typeof mnt>, id: string, v: string) => w.get(`[data-testid=${id}]`).setValue(v)

beforeEach(() => vi.resetAllMocks())

describe('ListingForm (REQ-3104)', () => {
  it('blocks zero or non-numeric asking rent and a missing date, sending nothing', async () => {
    const w = mnt()
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('Asking rent must be greater than zero')
    expect(w.text()).toContain('Available date is required')
    await set(w, 'listing-rent', '0')
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('Asking rent must be greater than zero')
    await set(w, 'listing-rent', 'abc')
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('Asking rent must be greater than zero')
    expect(createListing).not.toHaveBeenCalled()
  })

  it('sends parsed values, splits channels on commas, and allows a past date', async () => {
    vi.mocked(createListing).mockResolvedValue({ id: 'l1' } as Listing)
    const w = mnt()
    await set(w, 'listing-rent', '1500')
    await set(w, 'listing-available', '2020-01-01')
    await set(w, 'listing-channels', 'Zillow, Craigslist ,')
    await set(w, 'listing-description', ' Sunny ')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(createListing).toHaveBeenCalledWith('u1', { asking_rent: 1500, available_on: '2020-01-01', channels: ['Zillow', 'Craigslist'], description: 'Sunny' })
    expect(w.emitted('saved')).toHaveLength(1)
  })

  it('shows the duplicate-listing conflict inline', async () => {
    vi.mocked(createListing).mockRejectedValue(new ApiError(409, 'ACTIVE_LISTING_EXISTS', 'x', [{ code: 'ACTIVE_LISTING_EXISTS' }]))
    const w = mnt()
    await set(w, 'listing-rent', '1500')
    await set(w, 'listing-available', '2026-12-01')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[role=alert]').text()).toContain('already has an active listing')
  })
})

describe('ListingForm limits and conflicts', () => {
  it('rejects more than 20 channels or a channel over 60 characters before sending', async () => {
    const w = mnt()
    await set(w, 'listing-rent', '1500')
    await set(w, 'listing-available', '2026-12-01')
    await set(w, 'listing-channels', Array.from({ length: 21 }, (_, i) => `s${i}`).join(','))
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('at most 20')
    await set(w, 'listing-channels', 'x'.repeat(61))
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('60 characters')
    expect(createListing).not.toHaveBeenCalled()
  })

  it('emits conflict on a 409 so the page can refresh', async () => {
    vi.mocked(createListing).mockRejectedValue(new ApiError(409, 'ACTIVE_LISTING_EXISTS', 'x'))
    const w = mnt()
    await set(w, 'listing-rent', '1500')
    await set(w, 'listing-available', '2026-12-01')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.emitted('conflict')).toHaveLength(1)
  })
})
