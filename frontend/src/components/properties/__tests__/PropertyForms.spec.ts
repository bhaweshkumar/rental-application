import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  createProperty: vi.fn<typeof import('@/api/client').createProperty>(),
  updateProperty: vi.fn<typeof import('@/api/client').updateProperty>(),
  createUnit: vi.fn<typeof import('@/api/client').createUnit>(),
  updateUnit: vi.fn<typeof import('@/api/client').updateUnit>(),
}))
import { ApiError, createProperty, createUnit, updateProperty, type Property, type Unit } from '@/api/client'
import PropertyForm from '../PropertyForm.vue'
import UnitForm from '../UnitForm.vue'

const prop = (o: Partial<Property> = {}): Property => ({ id: 'p1', deal_id: null, name: 'Maple', address: '1 Maple St', property_type: null, notes: null, archived: false, created_at: null, updated_at: null, ...o })
const mnt = (c: object, props: object) => mount(c, { props, global: { plugins: [PrimeVue] } })
const type = async (w: ReturnType<typeof mnt>, id: string, v: string) => w.get(`[data-testid=${id}]`).setValue(v)

beforeEach(() => vi.resetAllMocks())

describe('PropertyForm (REQ-3101)', () => {
  it('blocks an empty name or address and sends nothing', async () => {
    const w = mnt(PropertyForm, {})
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('Name is required')
    expect(w.text()).toContain('Address is required')
    expect(w.get('[data-testid=property-name]').attributes('aria-invalid')).toBe('true')
    expect(createProperty).not.toHaveBeenCalled()
  })

  it('creates with trimmed values and emits saved', async () => {
    vi.mocked(createProperty).mockResolvedValue(prop())
    const w = mnt(PropertyForm, {})
    await type(w, 'property-name', '  Maple  ')
    await type(w, 'property-address', ' 1 Maple St ')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(createProperty).toHaveBeenCalledWith({ name: 'Maple', address: '1 Maple St', property_type: null, notes: null })
    expect(w.emitted('saved')![0]).toEqual([prop()])
  })

  it('edits an existing property with PATCH and shows server errors inline', async () => {
    vi.mocked(updateProperty).mockRejectedValue(new ApiError(422, 'VALIDATION_ERROR', 'Bad'))
    const w = mnt(PropertyForm, { initial: prop() })
    expect((w.get('[data-testid=property-name]').element as HTMLInputElement).value).toBe('Maple')
    await type(w, 'property-name', 'Renamed')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(updateProperty).toHaveBeenCalledWith('p1', expect.objectContaining({ name: 'Renamed' }))
    expect(w.get('[role=alert]').text()).toContain('Could not save')
    expect(w.emitted('saved')).toBeUndefined()
  })
})

describe('UnitForm (REQ-3102)', () => {
  it('requires a label and rejects bad numbers', async () => {
    const w = mnt(UnitForm, { propertyId: 'p1' })
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('Label is required')
    await type(w, 'unit-label', 'Unit 1')
    await type(w, 'unit-beds', '-1')
    await type(w, 'unit-sqft', '0')
    await type(w, 'unit-rent', 'abc')
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('Beds must be a whole number')
    expect(w.text()).toContain('Square feet must be greater than zero')
    expect(w.text()).toContain('Target rent must be a number')
    expect(createUnit).not.toHaveBeenCalled()
  })

  it('allows zero beds (studio) and sends parsed numbers', async () => {
    vi.mocked(createUnit).mockResolvedValue({ id: 'u1' } as Unit)
    const w = mnt(UnitForm, { propertyId: 'p1' })
    await type(w, 'unit-label', 'Studio')
    await type(w, 'unit-beds', '0')
    await type(w, 'unit-baths', '1.5')
    await type(w, 'unit-sqft', '400')
    await type(w, 'unit-rent', '1200')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(createUnit).toHaveBeenCalledWith('p1', { label: 'Studio', beds: 0, baths: 1.5, sq_ft: 400, target_rent: 1200, notes: null })
  })

  it('shows the duplicate-label conflict inline', async () => {
    vi.mocked(createUnit).mockRejectedValue(new ApiError(409, 'UNIT_LABEL_TAKEN', 'taken', [{ code: 'UNIT_LABEL_TAKEN' }]))
    const w = mnt(UnitForm, { propertyId: 'p1' })
    await type(w, 'unit-label', 'Unit 1')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.text()).toContain('A unit with this label already exists')
  })
})

describe('UnitForm upper limits (match the API)', () => {
  it('rejects values above the API bounds', async () => {
    const w = mnt(UnitForm, { propertyId: 'p1' })
    await type(w, 'unit-label', 'U')
    await type(w, 'unit-beds', '101')
    await type(w, 'unit-baths', '101')
    await type(w, 'unit-sqft', '10000001')
    await type(w, 'unit-rent', '1e13')
    await w.get('form').trigger('submit')
    for (const t of ['Beds must be', 'Baths must be', 'Square feet must be', 'Target rent must be']) expect(w.text()).toContain(t)
    expect(createUnit).not.toHaveBeenCalled()
  })
})
