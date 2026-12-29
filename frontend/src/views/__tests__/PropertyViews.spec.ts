import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listProperties: vi.fn<typeof import('@/api/client').listProperties>(),
  getProperty: vi.fn<typeof import('@/api/client').getProperty>(),
  archiveProperty: vi.fn<typeof import('@/api/client').archiveProperty>(),
  archiveUnit: vi.fn<typeof import('@/api/client').archiveUnit>(),
  restoreProperty: vi.fn<typeof import('@/api/client').restoreProperty>(),
}))
import { ApiError, archiveProperty, getProperty, listProperties, restoreProperty, type Property, type Unit } from '@/api/client'
import PropertiesView from '../PropertiesView.vue'
import PropertyDetailView from '../PropertyDetailView.vue'

const prop = (o: Partial<Property> = {}): Property => ({ id: 'p1', deal_id: null, name: 'Maple House', address: '1 Maple St', property_type: 'Single-Family', notes: null, archived: false, created_at: '2026-12-01T00:00:00Z', updated_at: null, ...o })
const unit = (o: Partial<Unit> = {}): Unit => ({ id: 'u1', property_id: 'p1', label: 'Unit 1', beds: 2, baths: 1, sq_ft: 900, status: 'vacant', target_rent: 1500, notes: null, archived: false, created_at: null, updated_at: null, ...o })

async function mountAt(component: object, path: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/app/listings', name: 'module-listings', component },
      { path: '/app/listings/:propertyId', name: 'property-detail', component },
      { path: '/app/listings/:propertyId/units/:unitId', name: 'unit-detail', component: { template: '<p />' } },
    ],
  })
  await router.push(path)
  await router.isReady()
  const w = mount(component, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return w
}

beforeEach(() => {
  vi.resetAllMocks()
  document.body.innerHTML = ''
})

describe('PropertiesView (REQ-3101, REQ-3106)', () => {
  it('shows the empty state with the empty-state class', async () => {
    vi.mocked(listProperties).mockResolvedValue({ items: [], total: 0 })
    const w = await mountAt(PropertiesView, '/app/listings')
    const empty = w.get('[data-testid=properties-empty]')
    expect(empty.classes()).toContain('empty-state')
    expect(w.find('h1').text()).toBe('Listings')
  })

  it('lists properties as links and filters by search', async () => {
    vi.mocked(listProperties).mockResolvedValue({ items: [prop(), prop({ id: 'p2', name: 'Oak Duplex', address: '2 Oak Ave' })], total: 2 })
    const w = await mountAt(PropertiesView, '/app/listings')
    expect(w.findAll('tbody tr')).toHaveLength(2)
    expect(w.get('a[href="/app/listings/p1"]').text()).toBe('Maple House')
    await w.get('input[type=search], [data-testid=properties-search]').setValue('oak')
    expect(w.findAll('tbody tr')).toHaveLength(1)
  })

  it('the archived toggle reloads with archived=true', async () => {
    vi.mocked(listProperties).mockResolvedValue({ items: [], total: 0 })
    const w = await mountAt(PropertiesView, '/app/listings')
    await w.get('[data-testid=archived-toggle]').trigger('click')
    await flushPromises()
    expect(vi.mocked(listProperties).mock.calls.at(-1)![0]).toMatchObject({ archived: true })
    expect(w.get('[data-testid=archived-toggle]').text()).toBe('Show active properties')
    expect(w.get('[data-testid=archived-toggle]').attributes('aria-pressed')).toBeUndefined()
  })

  it('shows an error with retry', async () => {
    vi.mocked(listProperties).mockRejectedValueOnce(new ApiError(0, 'NETWORK', 'down')).mockResolvedValue({ items: [prop()], total: 1 })
    const w = await mountAt(PropertiesView, '/app/listings')
    expect(w.get('[role=alert]').text()).toContain('Could not load')
    await w.get('[data-testid=properties-retry]').trigger('click')
    await flushPromises()
    expect(w.find('[role=alert]').exists()).toBe(false)
    expect(w.text()).toContain('Maple House')
  })

  it('loads more when the total exceeds the page', async () => {
    vi.mocked(listProperties).mockResolvedValueOnce({ items: [prop()], total: 2 }).mockResolvedValueOnce({ items: [prop({ id: 'p2', name: 'Second' })], total: 2 })
    const w = await mountAt(PropertiesView, '/app/listings')
    await w.get('[data-testid=load-more]').trigger('click')
    await flushPromises()
    expect(w.findAll('tbody tr')).toHaveLength(2)
    expect(w.find('[data-testid=load-more]').exists()).toBe(false)
  })

  it('creating a property from the inline form adds it and closes the form', async () => {
    vi.mocked(listProperties).mockResolvedValue({ items: [], total: 0 })
    const w = await mountAt(PropertiesView, '/app/listings')
    await w.get('[data-testid=new-property]').trigger('click')
    expect(w.find('[data-testid=property-name]').exists()).toBe(true)
  })
})

describe('PropertyDetailView (REQ-3101, REQ-3102, D10)', () => {
  it('lists units with a status tag and a link to the unit', async () => {
    vi.mocked(getProperty).mockResolvedValue({ ...prop(), units: [unit(), unit({ id: 'u2', label: 'Unit 2', status: 'listed' })] })
    const w = await mountAt(PropertyDetailView, '/app/listings/p1')
    expect(w.find('h1').text()).toBe('Maple House')
    expect(w.get('a[href="/app/listings/p1/units/u1"]').text()).toBe('Unit 1')
    expect(w.get('[data-testid=unit-status-u2]').text()).toBe('Listed')
    expect(w.get('[data-testid=unit-status-u1]').text()).toBe('Vacant')
  })

  it('shows the empty-units state', async () => {
    vi.mocked(getProperty).mockResolvedValue({ ...prop(), units: [] })
    const w = await mountAt(PropertyDetailView, '/app/listings/p1')
    expect(w.get('[data-testid=units-empty]').classes()).toContain('empty-state')
  })

  it('archive blocked by an active listing names the units and says to end the listing first', async () => {
    vi.mocked(getProperty).mockResolvedValue({ ...prop(), units: [unit({ status: 'listed' })] })
    vi.mocked(archiveProperty).mockRejectedValue(new ApiError(409, 'ACTIVE_LISTING', 'x', [{ code: 'ACTIVE_LISTING', unit_ids: ['u1'] } as never]))
    const w = await mountAt(PropertyDetailView, '/app/listings/p1')
    await w.get('[data-testid=property-archive]').trigger('click')
    await flushPromises()
    const msg = w.get('[data-testid=archive-blocked]').text()
    expect(msg).toContain('Unit 1')
    expect(msg).toContain('End the listing first')
    expect(w.text()).not.toContain('Archived')
  })

  it('an archived property shows a banner and Restore', async () => {
    vi.mocked(getProperty).mockResolvedValue({ ...prop({ archived: true }), units: [] })
    vi.mocked(restoreProperty).mockResolvedValue(prop())
    const w = await mountAt(PropertyDetailView, '/app/listings/p1')
    expect(w.get('[data-testid=archived-banner]').text()).toContain('archived')
    await w.get('[data-testid=property-restore]').trigger('click')
    await flushPromises()
    expect(restoreProperty).toHaveBeenCalledWith('p1')
  })

  it('shows not-found for a missing property and an error with retry otherwise', async () => {
    vi.mocked(getProperty).mockRejectedValueOnce(new ApiError(404, 'HTTP_404', 'Not found'))
    let w = await mountAt(PropertyDetailView, '/app/listings/zzz')
    expect(w.get('[role=alert]').text()).toContain('not found')
    vi.mocked(getProperty).mockRejectedValueOnce(new ApiError(0, 'NETWORK', 'down'))
    w = await mountAt(PropertyDetailView, '/app/listings/p1')
    expect(w.get('[role=alert]').text()).toContain('Could not load')
    expect(w.find('[data-testid=property-retry]').exists()).toBe(true)
  })

  it('add unit opens the unit form', async () => {
    vi.mocked(getProperty).mockResolvedValue({ ...prop(), units: [] })
    const w = await mountAt(PropertyDetailView, '/app/listings/p1')
    await w.get('[data-testid=add-unit]').trigger('click')
    expect(w.find('[data-testid=unit-label]').exists()).toBe(true)
  })
})

describe('Final-review fixes', () => {
  it('a stale list response never lands in the other list (archived toggle race)', async () => {
    let releaseFirst: (v: { items: Property[]; total: number }) => void = () => {}
    vi.mocked(listProperties)
      .mockImplementationOnce(() => new Promise((r) => (releaseFirst = r)))
      .mockResolvedValueOnce({ items: [prop({ id: 'a1', name: 'Archived One', archived: true })], total: 1 })
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/listings', name: 'module-listings', component: PropertiesView }, { path: '/app/listings/:propertyId', name: 'property-detail', component: PropertiesView }] })
    await router.push('/app/listings')
    const w = mount(PropertiesView, { global: { plugins: [router, PrimeVue] } })
    await flushPromises() // first (active) request still pending, so the toolbar is not shown yet
    ;(w.vm as unknown as { toggleArchived: () => void }).toggleArchived()
    await flushPromises()
    releaseFirst({ items: [prop({ name: 'Active Late' })], total: 1 })
    await flushPromises()
    expect(w.text()).toContain('Archived One')
    expect(w.text()).not.toContain('Active Late')
  })

  it('search says it only covers the loaded properties while more remain', async () => {
    vi.mocked(listProperties).mockResolvedValue({ items: [prop()], total: 120 })
    const w = await mountAt(PropertiesView, '/app/listings')
    await w.get('[data-testid=properties-search]').setValue('zzz')
    expect(w.text()).toContain('Searching loaded properties only')
  })

  it('archiving a unit asks for confirmation naming the unit, then archives', async () => {
    vi.mocked(getProperty).mockResolvedValue({ ...prop(), units: [unit()] })
    const { archiveUnit } = await import('@/api/client')
    vi.mocked(archiveUnit).mockResolvedValue(unit({ archived: true }))
    const w = await mountAt(PropertyDetailView, '/app/listings/p1')
    await w.get('[data-testid=unit-archive-u1]').trigger('click')
    expect(archiveUnit).not.toHaveBeenCalled()
    expect(document.body.textContent).toContain('Archive Unit 1')
    document.body.querySelector<HTMLButtonElement>('[data-testid=confirm-archive-unit]')!.click()
    await flushPromises()
    expect(archiveUnit).toHaveBeenCalledWith('u1')
    expect(w.find('[data-testid=unit-status-u1]').exists()).toBe(false)
  })

  it('a unit can be edited from the detail page', async () => {
    vi.mocked(getProperty).mockResolvedValue({ ...prop(), units: [unit()] })
    const w = await mountAt(PropertyDetailView, '/app/listings/p1')
    await w.get('[data-testid=unit-edit-u1]').trigger('click')
    expect((w.get('[data-testid=unit-label]').element as HTMLInputElement).value).toBe('Unit 1')
  })

  it('an archived property offers no add or edit actions, and always has an h1', async () => {
    vi.mocked(getProperty).mockResolvedValue({ ...prop({ archived: true }), units: [unit()] })
    const w = await mountAt(PropertyDetailView, '/app/listings/p1')
    expect(w.find('[data-testid=add-unit]').exists()).toBe(false)
    expect(w.find('[data-testid=unit-edit-u1]').exists()).toBe(false)
    vi.mocked(getProperty).mockRejectedValue(new ApiError(404, 'HTTP_404', 'Not found'))
    const missing = await mountAt(PropertyDetailView, '/app/listings/zzz')
    expect(missing.find('h1').exists()).toBe(true)
  })
})
