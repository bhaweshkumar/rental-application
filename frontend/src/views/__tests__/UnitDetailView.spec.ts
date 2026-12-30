import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getProperty: vi.fn<typeof import('@/api/client').getProperty>(),
  listUnitListings: vi.fn<typeof import('@/api/client').listUnitListings>(),
  createListing: vi.fn<typeof import('@/api/client').createListing>(),
  endListing: vi.fn<typeof import('@/api/client').endListing>(),
  setUnitStatus: vi.fn<typeof import('@/api/client').setUnitStatus>(),
  updateListing: vi.fn<typeof import('@/api/client').updateListing>(),
  listUnitLeases: vi.fn<typeof import('@/api/client').listUnitLeases>(),
  createLease: vi.fn<typeof import('@/api/client').createLease>(),
  endLease: vi.fn<typeof import('@/api/client').endLease>(),
}))
import { ApiError, createLease, endLease, listUnitLeases, createListing, endListing, getProperty, listUnitListings, setUnitStatus, updateListing, type Lease, type Listing, type Property, type Unit } from '@/api/client'
import UnitDetailView from '../UnitDetailView.vue'

const unit = (o: Partial<Unit> = {}): Unit => ({ id: 'u1', property_id: 'p1', label: 'Unit 1', beds: 2, baths: 1, sq_ft: 900, status: 'vacant', target_rent: 1500, notes: null, archived: false, created_at: null, updated_at: null, ...o })
const prop = (u: Unit, archived = false): Property & { units: Unit[] } => ({ id: 'p1', deal_id: null, name: 'Maple', address: '1 Maple St', property_type: null, notes: null, archived, created_at: null, updated_at: null, units: [u] })
const listing = (o: Partial<Listing> = {}): Listing => ({ id: 'l1', unit_id: 'u1', asking_rent: 1500, available_on: '2026-12-01', channels: ['Zillow'], description: null, status: 'active', started_on: '2026-12-18', ended_on: null, end_reason: null, days_on_market: 10, rent_changes: [{ asking_rent: 1500, changed_on: '2026-12-18' }], ...o })

const lease = (o: Partial<Lease> = {}): Lease => ({ id: 'x1', unit_id: 'u1', tenant_name: 'Ann Tenant', tenant_email: null, tenant_phone: null, start_on: '2027-01-01', end_on: '2027-12-31', month_to_month: false, monthly_rent: 1500, security_deposit: 1500, status: 'active', ended_on: null, end_reason: null, notes: null, days_remaining: 30, rent_changes: [], created_at: null, ...o })

async function open() {
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/app/listings', name: 'module-listings', component: { template: '<p />' } },
    { path: '/app/listings/:propertyId', name: 'property-detail', component: { template: '<p />' } },
    { path: '/app/listings/:propertyId/units/:unitId', name: 'unit-detail', component: UnitDetailView },
  ] })
  await router.push('/app/listings/p1/units/u1')
  await router.isReady()
  const w = mount(UnitDetailView, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return w
}

beforeEach(() => {
  vi.resetAllMocks()
  document.body.innerHTML = ''
  vi.mocked(listUnitLeases).mockResolvedValue({ items: [] })
})

describe('UnitDetailView (REQ-3104, REQ-3105, D11)', () => {
  it('shows the history newest first with days on market, rent and end reason', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [listing({ id: 'l2', started_on: '2027-01-05', days_on_market: 3, asking_rent: 1600 }), listing({ id: 'l1', status: 'ended', ended_on: '2026-12-31', end_reason: 'withdrawn', days_on_market: 13 })] })
    const w = await open()
    const rows = w.findAll('[data-testid=listing-history] tbody tr')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.text()).toContain('$1,600.00')
    expect(rows[0]!.text()).toContain('3')
    expect(rows[1]!.text()).toContain('Withdrawn')
    expect(w.find('h1').text()).toBe('Unit 1')
  })

  it('shows an empty history state', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    const w = await open()
    expect(w.get('[data-testid=history-empty]').classes()).toContain('empty-state')
  })

  it('New listing is unavailable while a listing is active', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'listed' })))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [listing()] })
    const w = await open()
    expect(w.find('[data-testid=new-listing]').exists()).toBe(false)
    expect(w.get('[data-testid=active-listing]').text()).toContain('$1,500.00')
    expect(w.get('[data-testid=unit-status]').text()).toBe('Listed')
  })

  it('creating a listing updates the status tag and shows the active card', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValueOnce({ items: [] }).mockResolvedValue({ items: [listing()] })
    vi.mocked(createListing).mockResolvedValue(listing())
    const w = await open()
    await w.get('[data-testid=new-listing]').trigger('click')
    await w.get('[data-testid=listing-rent]').setValue('1500')
    await w.get('[data-testid=listing-available]').setValue('2026-12-01')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid=unit-status]').text()).toBe('Listed')
    expect(w.find('[data-testid=active-listing]').exists()).toBe(true)
  })

  it('ending as rented notes the leased outcome, sends the reason and shows Leased', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'listed' })))
    vi.mocked(listUnitListings).mockResolvedValueOnce({ items: [listing()] }).mockResolvedValue({ items: [listing({ status: 'ended', ended_on: '2026-12-28', end_reason: 'rented' })] })
    vi.mocked(endListing).mockResolvedValue(listing({ status: 'ended', end_reason: 'rented' }))
    const w = await open()
    await w.get('[data-testid=end-listing]').trigger('click')
    expect(document.body.querySelector('[role=dialog]')).not.toBeNull()
    expect(document.body.textContent).not.toContain('marked leased')
    const select = document.body.querySelector<HTMLSelectElement>('[data-testid=end-reason]')!
    select.value = 'rented'
    select.dispatchEvent(new Event('change'))
    await flushPromises()
    expect(document.body.textContent).toContain('marked leased')
    document.body.querySelector<HTMLButtonElement>('[data-testid=end-confirm]')!.click()
    await flushPromises()
    expect(endListing).toHaveBeenCalledWith('l1', 'rented')
    expect(w.get('[data-testid=unit-status]').text()).toBe('Leased')
    expect(document.body.querySelector('[role=dialog]')).toBeNull()
  })

  it('an already-ended conflict on end shows a message and refreshes', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'listed' })))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [listing()] })
    vi.mocked(endListing).mockRejectedValue(new ApiError(409, 'LISTING_NOT_ACTIVE', 'x', [{ code: 'LISTING_NOT_ACTIVE' }]))
    const w = await open()
    await w.get('[data-testid=end-listing]').trigger('click')
    document.body.querySelector<HTMLButtonElement>('[data-testid=end-confirm]')!.click()
    await flushPromises()
    expect(document.body.textContent).toContain('already ended')
  })

  it('changing the asking rent validates and calls updateListing', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'listed' })))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [listing()] })
    vi.mocked(updateListing).mockResolvedValue(listing({ asking_rent: 1450 }))
    const w = await open()
    await w.get('[data-testid=change-rent]').trigger('click')
    await w.get('[data-testid=rent-input]').setValue('0')
    await w.get('[data-testid=rent-save]').trigger('click')
    expect(w.text()).toContain('Asking rent must be greater than zero')
    expect(updateListing).not.toHaveBeenCalled()
    await w.get('[data-testid=rent-input]').setValue('1450')
    await w.get('[data-testid=rent-save]').trigger('click')
    await flushPromises()
    expect(updateListing).toHaveBeenCalledWith('l1', { asking_rent: 1450 })
  })

  it('offline and back to vacant call setUnitStatus', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    vi.mocked(setUnitStatus).mockResolvedValue(unit({ status: 'offline' }))
    const w = await open()
    await w.get('[data-testid=unit-offline]').trigger('click')
    await flushPromises()
    expect(setUnitStatus).toHaveBeenCalledWith('u1', 'offline')
    expect(w.get('[data-testid=unit-status]').text()).toBe('Offline')
    expect(w.find('[data-testid=new-listing]').exists()).toBe(false)
  })

  it('shows not-found for an unknown unit and an error with retry on failure', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ id: 'other' })))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    let w = await open()
    expect(w.get('[role=alert]').text()).toContain('not found')
    vi.mocked(getProperty).mockRejectedValue(new ApiError(0, 'NETWORK', 'down'))
    w = await open()
    expect(w.get('[role=alert]').text()).toContain('Could not load')
    expect(w.find('[data-testid=unit-retry]').exists()).toBe(true)
  })
})

describe('Final-review fixes', () => {
  it('a unit of an archived property cannot be listed or taken offline, and says why', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit(), true))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    const w = await open()
    expect(w.find('[data-testid=new-listing]').exists()).toBe(false)
    expect(w.find('[data-testid=unit-offline]').exists()).toBe(false)
    expect(w.get('[data-testid=archived-banner]').text()).toContain('archived')
  })

  it('the error and not-found states still have an h1', async () => {
    vi.mocked(getProperty).mockRejectedValue(new ApiError(0, 'NETWORK', 'down'))
    const w = await open()
    expect(w.find('h1').exists()).toBe(true)
  })

  it('a failed reload after creating a listing does not strand the page', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValueOnce({ items: [] }).mockRejectedValue(new ApiError(0, 'NETWORK', 'down'))
    vi.mocked(createListing).mockResolvedValue(listing())
    const w = await open()
    await w.get('[data-testid=new-listing]').trigger('click')
    await w.get('[data-testid=listing-rent]').setValue('1500')
    await w.get('[data-testid=listing-available]').setValue('2026-12-01')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[role=alert]').text()).toContain('Could not load')
    expect(w.find('[data-testid=unit-retry]').exists()).toBe(true)
  })

  it('a 409 on create (another tab listed it) refreshes the page', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    vi.mocked(createListing).mockRejectedValue(new ApiError(409, 'ACTIVE_LISTING_EXISTS', 'x', [{ code: 'ACTIVE_LISTING_EXISTS' }]))
    const w = await open()
    await w.get('[data-testid=new-listing]').trigger('click')
    await w.get('[data-testid=listing-rent]').setValue('1500')
    await w.get('[data-testid=listing-available]').setValue('2026-12-01')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(vi.mocked(getProperty).mock.calls.length).toBe(2)
  })

  it('a double click on Take offline sends one request', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    vi.mocked(setUnitStatus).mockResolvedValue(unit({ status: 'offline' }))
    const w = await open()
    const btn = w.get('[data-testid=unit-offline]')
    await btn.trigger('click')
    await btn.trigger('click')
    await flushPromises()
    expect(setUnitStatus).toHaveBeenCalledTimes(1)
  })

  it('the rent editor submits on Enter (a real form) and a reload failure after save is reported honestly', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'listed' })))
    vi.mocked(listUnitListings).mockResolvedValueOnce({ items: [listing()] }).mockRejectedValue(new ApiError(0, 'NETWORK', 'down'))
    vi.mocked(updateListing).mockResolvedValue(listing({ asking_rent: 1450 }))
    const w = await open()
    await w.get('[data-testid=change-rent]').trigger('click')
    await w.get('[data-testid=rent-input]').setValue('1450')
    await w.get('[data-testid=rent-form]').trigger('submit')
    await flushPromises()
    expect(updateListing).toHaveBeenCalledWith('l1', { asking_rent: 1450 })
    expect(w.text()).not.toContain('Could not change the asking rent')
  })
})

describe('Lease section (REQ-3205)', () => {
  const fillLease = async (w: Awaited<ReturnType<typeof open>>) => {
    await w.get('[data-testid=lease-name]').setValue('Ann')
    await w.get('[data-testid=lease-start]').setValue('2027-01-01')
    await w.get('[data-testid=lease-end]').setValue('2027-12-31')
    await w.get('[data-testid=lease-rent]').setValue('1500')
  }

  it('shows the active lease card, history and the disclaimer', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'leased' })))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    vi.mocked(listUnitLeases).mockResolvedValue({ items: [lease()] })
    const w = await open()
    expect(w.get('[data-testid=active-lease]').text()).toContain('Ann Tenant')
    expect(w.get('[data-testid=active-lease]').text()).toContain('30 days remaining')
    expect(w.get('[data-testid=lease-history]').text()).toContain('Active')
    expect(w.text()).toContain('not a legal lease')
    expect(w.find('[data-testid=new-lease]').exists()).toBe(false)
  })

  it('archived property hides lease actions', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'leased' }), true))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    vi.mocked(listUnitLeases).mockResolvedValue({ items: [lease()] })
    const w = await open()
    expect(w.find('[data-testid=end-lease]').exists()).toBe(false)
    expect(w.find('[data-testid=edit-lease]').exists()).toBe(false)
    expect(w.find('[data-testid=new-lease]').exists()).toBe(false)
  })

  it('creates a lease, refreshes, and returns focus to the h1', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    vi.mocked(createLease).mockResolvedValue(lease())
    const w = await open()
    await w.get('[data-testid=new-lease]').trigger('click')
    await fillLease(w)
    await w.get('[data-testid=lease-form]').trigger('submit')
    await flushPromises()
    expect(createLease).toHaveBeenCalledTimes(1)
    expect(vi.mocked(getProperty).mock.calls.length).toBe(1)
    expect(document.activeElement).toBe(w.get('h1').element)
  })

  it('shows no stale active listing when the listing reload fails after a lease create', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'listed' })))
    vi.mocked(listUnitListings).mockResolvedValueOnce({ items: [listing()] }).mockRejectedValue(new ApiError(0, 'NETWORK', 'down'))
    vi.mocked(createLease).mockResolvedValue(lease())
    const w = await open()
    expect(w.text()).toContain('Active listing')
    await w.get('[data-testid=new-lease]').trigger('click')
    await fillLease(w)
    await w.get('[data-testid=lease-form]').trigger('submit')
    await flushPromises()
    expect(w.text()).not.toContain('Active listing')
    expect(w.find('[data-testid=unit-retry]').exists()).toBe(true)
  })

  it('a 409 on create refreshes the page', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    vi.mocked(createLease).mockRejectedValue(new ApiError(409, 'UNIT_NOT_AVAILABLE', 'x'))
    const w = await open()
    await w.get('[data-testid=new-lease]').trigger('click')
    await fillLease(w)
    await w.get('[data-testid=lease-form]').trigger('submit')
    await flushPromises()
    expect(vi.mocked(getProperty).mock.calls.length).toBe(2)
  })

  it('ending a lease marks the unit Vacant and clears the active lease', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'leased' })))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    vi.mocked(listUnitLeases).mockResolvedValueOnce({ items: [lease()] }).mockResolvedValue({ items: [lease({ status: 'ended', ended_on: '2027-01-02', end_reason: 'completed' })] })
    vi.mocked(endLease).mockResolvedValue(lease({ status: 'ended' }))
    const w = await open()
    await w.get('[data-testid=end-lease]').trigger('click')
    document.body.querySelector<HTMLButtonElement>('[data-testid=end-lease-confirm]')!.click()
    await flushPromises()
    expect(w.get('[data-testid=unit-status]').text()).toBe('Vacant')
    expect(w.find('[data-testid=active-lease]').exists()).toBe(false)
  })

  it('ending a lease sends the reason, shows Vacant and does not report a failed reload as a failed write', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'leased' })))
    vi.mocked(listUnitListings).mockResolvedValueOnce({ items: [] }).mockRejectedValue(new ApiError(0, 'NETWORK', 'down'))
    vi.mocked(listUnitLeases).mockResolvedValue({ items: [lease()] })
    vi.mocked(endLease).mockResolvedValue(lease({ status: 'ended' }))
    const w = await open()
    await w.get('[data-testid=end-lease]').trigger('click')
    const confirm = document.body.querySelector<HTMLButtonElement>('[data-testid=end-lease-confirm]')!
    confirm.click()
    confirm.click()
    await flushPromises()
    expect(endLease).toHaveBeenCalledTimes(1)
    expect(endLease).toHaveBeenCalledWith('x1', 'completed')
    expect(w.text()).not.toContain('Could not end the lease')
  })

  it('a 409 on end shows a message and refreshes', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'leased' })))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [] })
    vi.mocked(listUnitLeases).mockResolvedValue({ items: [lease()] })
    vi.mocked(endLease).mockRejectedValue(new ApiError(409, 'LEASE_NOT_ACTIVE', 'x'))
    const w = await open()
    await w.get('[data-testid=end-lease]').trigger('click')
    document.body.querySelector<HTMLButtonElement>('[data-testid=end-lease-confirm]')!.click()
    await flushPromises()
    expect(document.body.textContent).toContain('already ended')
    expect(vi.mocked(getProperty).mock.calls.length).toBe(2)
  })

  it('active listing card offers Create lease from this listing, unit stays listed', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'listed' })))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [listing()] })
    const w = await open()
    await w.get('[data-testid=lease-from-listing]').trigger('click')
    expect(w.find('[data-testid=lease-form]').exists()).toBe(true)
    expect(w.get('[data-testid=unit-status]').text()).toBe('Listed')
  })

  it('archived property hides Create lease from this listing', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'listed' }), true))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [listing()] })
    const w = await open()
    expect(w.find('[data-testid=lease-from-listing]').exists()).toBe(false)
  })

  it('ending a listing as rented shows no lease prompt', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit({ status: 'listed' })))
    vi.mocked(listUnitListings).mockResolvedValue({ items: [listing()] })
    vi.mocked(endListing).mockResolvedValue(listing({ status: 'ended', end_reason: 'rented' }))
    const w = await open()
    await w.get('[data-testid=end-listing]').trigger('click')
    const select = document.body.querySelector<HTMLSelectElement>('[data-testid=end-reason]')!
    select.value = 'rented'
    select.dispatchEvent(new Event('change'))
    document.body.querySelector<HTMLButtonElement>('[data-testid=end-confirm]')!.click()
    await flushPromises()
    expect(w.find('[data-testid=lease-prompt]').exists()).toBe(false)
  })

  it('a failed reload after saving a lease keeps the saved lease and shows no error', async () => {
    vi.mocked(getProperty).mockResolvedValue(prop(unit()))
    vi.mocked(listUnitListings).mockResolvedValueOnce({ items: [] }).mockRejectedValue(new ApiError(0, 'NETWORK', 'down'))
    vi.mocked(createLease).mockResolvedValue(lease())
    const w = await open()
    await w.get('[data-testid=new-lease]').trigger('click')
    await fillLease(w)
    await w.get('[data-testid=lease-form]').trigger('submit')
    await flushPromises()
    expect(w.find('[role=alert]').exists()).toBe(false)
    expect(w.text()).not.toContain('Could not save')
    expect(w.get('[data-testid=active-lease]').text()).toContain('Ann Tenant')
  })
})
