import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import { ApiError, acceptComps, getComps, putComps, type CompsResponse } from '@/api/client'
import CompsView from '../CompsView.vue'

vi.mock('vue-router', () => ({ useRoute: () => ({ params: { id: 'e1' } }) }))
vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getComps: vi.fn<typeof import('@/api/client').getComps>(),
  putComps: vi.fn<typeof import('@/api/client').putComps>(),
  acceptComps: vi.fn<typeof import('@/api/client').acceptComps>(),
}))
const getMock = vi.mocked(getComps)
const putMock = vi.mocked(putComps)
const acceptMock = vi.mocked(acceptComps)

const stubs = { RouterLink: { props: ['to'], template: '<a><slot /></a>' }, EvaluationTabs: { template: '<nav />' } }
const mountView = () => mount(CompsView as never, { global: { stubs, plugins: [PrimeVue] }, attachTo: document.body })

const EMPTY: CompsResponse = {
  items: [],
  result: { comps: [], included_count: 0, arv_suggestion: null, range_low: null, range_high: null, confidence: null, spread_pct: null, reason: 'Add at least 3 comps for an ARV suggestion' },
  accepted: null,
}
const item = (n: number) => ({ id: `c${n}`, address: `${n} Elm St`, sale_price: 400000, sq_ft: 1500, sold_date: '2026-01-15', adjustments: [] })
const FULL: CompsResponse = {
  items: [item(1), item(2), item(3)],
  result: {
    comps: [1, 2, 3].map((n) => ({ id: `c${n}`, adjusted_price: 400000, adjusted_ppsf: 266.67, excluded: null })),
    included_count: 3, arv_suggestion: 412000, range_low: 398000, range_high: 425000, confidence: 'medium', spread_pct: 0.065, reason: null,
  },
  accepted: null,
}

async function fillForm(w: ReturnType<typeof mountView>, over: Record<string, string> = {}) {
  const v = { '#c-address': '9 Oak Ave', '#c-price': '350000', '#c-sqft': '1400', '#c-date': '2026-02-01', ...over }
  for (const [sel, val] of Object.entries(v)) await w.get(sel).setValue(val)
}

describe('CompsView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('REQ-1804 says Unknown with the reason and disables Accept when under 3 comps', async () => {
    getMock.mockResolvedValue(EMPTY)
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="comps-unknown"]').text()).toContain('Unknown. Add at least 3 comps')
    expect(w.get('[data-testid="accept-arv"]').attributes('disabled')).toBeDefined()
    expect(w.get('#accept-reason').text()).toContain('Add at least 3 comps')
    expect(w.get('[data-testid="comps-results"]').attributes('aria-live')).toBe('polite')
    expect(w.text()).toContain('not an appraisal')
  })

  it('REQ-1804 shows server-computed suggestion, range and confidence', async () => {
    getMock.mockResolvedValue(FULL)
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="comps-arv"]').text()).toBe('$412,000.00')
    expect(w.get('[data-testid="comps-range"]').text()).toContain('$398,000.00 to $425,000.00')
    expect(w.get('[data-testid="comps-confidence"]').text()).toContain('Medium')
    expect(w.get('[data-testid="accept-arv"]').attributes('disabled')).toBeUndefined()
  })

  it('REQ-1804 validation messages are tied to fields and nothing is sent', async () => {
    getMock.mockResolvedValue(EMPTY)
    const w = mountView()
    await flushPromises()
    await w.get('form').trigger('submit')
    expect(putMock).not.toHaveBeenCalled()
    expect(w.get('#c-address').attributes('aria-describedby')).toBe('err-address')
    expect(w.get('#err-address').text()).toContain('Enter the comp address')
    expect(w.get('#err-sale_price').text()).toContain('greater than 0')
    expect(w.get('#err-sq_ft').text()).toContain('whole square feet')
    expect(w.get('#err-sold_date').text()).toContain('sold date')
  })

  it('REQ-1804 a zero adjustment amount is rejected on the field', async () => {
    getMock.mockResolvedValue(EMPTY)
    const w = mountView()
    await flushPromises()
    await fillForm(w)
    await w.findAll('button').find((b) => b.text() === 'Add adjustment')!.trigger('click')
    await w.get('#adj-label-0').setValue('Garage')
    await w.get('#adj-amount-0').setValue('0')
    await w.get('form').trigger('submit')
    expect(putMock).not.toHaveBeenCalled()
    expect(w.get('#err-adj_amount_0').text()).toContain('nonzero')
  })

  it('REQ-1804 adds a comp by sending the whole list', async () => {
    getMock.mockResolvedValue(EMPTY)
    putMock.mockResolvedValue({ ...EMPTY, items: [item(1)] })
    const w = mountView()
    await flushPromises()
    await fillForm(w)
    await w.findAll('button').find((b) => b.text() === 'Add adjustment')!.trigger('click')
    await w.get('#adj-label-0').setValue('Garage')
    await w.get('#adj-amount-0').setValue('8000')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(putMock).toHaveBeenCalledWith('e1', [
      expect.objectContaining({ address: '9 Oak Ave', sale_price: 350000, sq_ft: 1400, sold_date: '2026-02-01', adjustments: [{ label: 'Garage', amount: 8000 }] }),
    ])
    expect(w.get('[data-testid="comps-notice"]').text()).toBe('Comp added.')
  })

  it('REQ-1804 removes a comp and shows server field errors', async () => {
    getMock.mockResolvedValue(FULL)
    putMock.mockRejectedValue(new ApiError(422, 'VALIDATION_ERROR', 'Invalid', [{ field: 'x', message: 'sold_date: must not be in the future' } as never]))
    const w = mountView()
    await flushPromises()
    await w.get('button[aria-label="Remove comp 2 Elm St"]').trigger('click')
    await flushPromises()
    expect(putMock).toHaveBeenCalledWith('e1', [FULL.items[0], FULL.items[2]])
    expect(w.get('[data-testid="comps-error"]').text()).toContain('must not be in the future')
  })

  it('REQ-1803 Accept calls the server with no money and reloads', async () => {
    getMock.mockResolvedValueOnce(FULL)
    const w = mountView()
    await flushPromises()
    acceptMock.mockResolvedValue({} as never)
    getMock.mockResolvedValueOnce({ ...FULL, accepted: { arv: 412000, low: 398000, high: 425000, confidence: 'medium', comp_count: 3, accepted_at: 'x' } })
    await w.get('[data-testid="accept-arv"]').trigger('click')
    await flushPromises()
    expect(acceptMock).toHaveBeenCalledWith('e1')
    expect(w.get('[data-testid="comps-accepted"]').text()).toContain('Accepted ARV $412,000.00 from 3 comps')
    expect(w.find('[data-testid="comps-changed"]').exists()).toBe(false)
  })

  it('REQ-1803 warns when the suggestion changed since accepting', async () => {
    getMock.mockResolvedValue({ ...FULL, accepted: { arv: 400000, low: 1, high: 2, confidence: 'low', comp_count: 3, accepted_at: 'x' } })
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="comps-changed"]').text()).toContain('Suggestion changed since you accepted')
    expect(w.get('[data-testid="comps-changed"]').text()).toContain('$412,000.00')
    expect(w.get('[data-testid="comps-changed"]').text()).toContain('$400,000.00')
  })
})
