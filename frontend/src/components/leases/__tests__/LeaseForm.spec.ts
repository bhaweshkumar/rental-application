import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  createLease: vi.fn<typeof import('@/api/client').createLease>(),
  updateLease: vi.fn<typeof import('@/api/client').updateLease>(),
}))
import { ApiError, createLease, type Lease } from '@/api/client'
import LeaseForm from '../LeaseForm.vue'

const mnt = () => mount(LeaseForm, { props: { unitId: 'u1' }, global: { plugins: [PrimeVue] } })
const set = (w: ReturnType<typeof mnt>, id: string, v: string) => w.get(`[data-testid=${id}]`).setValue(v)
async function fill(w: ReturnType<typeof mnt>) {
  await set(w, 'lease-name', ' Ann ')
  await set(w, 'lease-start', '2027-01-01')
  await set(w, 'lease-end', '2027-12-31')
  await set(w, 'lease-rent', '1500')
}

beforeEach(() => vi.resetAllMocks())

describe('LeaseForm (REQ-3205)', () => {
  it('blocks empty and over-limit values, sending nothing', async () => {
    const w = mnt()
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('Tenant name is required')
    await fill(w)
    await set(w, 'lease-email', 'a'.repeat(255))
    await set(w, 'lease-phone', '1'.repeat(41))
    await set(w, 'lease-notes', 'n'.repeat(2001))
    await set(w, 'lease-rent', '1000000000001')
    await set(w, 'lease-deposit', '-1')
    await set(w, 'lease-end', '2026-01-01')
    await w.get('form').trigger('submit')
    for (const t of ['at most 254', 'at most 40', 'at most 2000', 'Monthly rent must', 'Deposit must', 'after the start date']) expect(w.text()).toContain(t)
    expect(createLease).not.toHaveBeenCalled()
  })

  it('length limits apply to the trimmed email and phone', async () => {
    vi.mocked(createLease).mockResolvedValue({ id: 'l1' } as Lease)
    const w = mnt()
    await fill(w)
    await set(w, 'lease-email', ` ${'a'.repeat(254)} `)
    await set(w, 'lease-phone', ` ${'1'.repeat(40)} `)
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.text()).not.toContain('at most 254')
    expect(w.text()).not.toContain('at most 40')
    expect(createLease).toHaveBeenCalledTimes(1)
  })

  it.each(['.5', '5.'])('accepts plain decimal %s', async (v) => {
    const w = mnt()
    await fill(w)
    await set(w, 'lease-rent', v)
    await set(w, 'lease-deposit', v)
    await w.get('form').trigger('submit')
    expect(w.text()).not.toContain('Monthly rent must')
    expect(w.text()).not.toContain('Deposit must')
  })

  it.each(['0x10', '1e3', '0b11', 'Infinity'])('rejects non-decimal money %s', async (v) => {
    const w = mnt()
    await fill(w)
    await set(w, 'lease-rent', v)
    await set(w, 'lease-deposit', v)
    await w.get('form').trigger('submit')
    expect(w.text()).toContain('Monthly rent must')
    expect(w.text()).toContain('Deposit must')
    expect(createLease).not.toHaveBeenCalled()
  })

  it('month-to-month sends no end date; values are trimmed', async () => {
    vi.mocked(createLease).mockResolvedValue({ id: 'l1' } as Lease)
    const w = mnt()
    await fill(w)
    await w.get('[data-testid=lease-mtm]').setValue(true)
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(createLease).toHaveBeenCalledWith('u1', expect.objectContaining({ tenant_name: 'Ann', end_on: null, month_to_month: true, monthly_rent: 1500, security_deposit: 0 }))
    expect(w.emitted('saved')).toHaveLength(1)
  })

  it('double submit sends one request', async () => {
    vi.mocked(createLease).mockReturnValue(new Promise(() => {}))
    const w = mnt()
    await fill(w)
    await w.get('form').trigger('submit')
    await w.get('form').trigger('submit')
    expect(createLease).toHaveBeenCalledTimes(1)
  })

  it('409 emits conflict; other failures show could not save', async () => {
    vi.mocked(createLease).mockRejectedValueOnce(new ApiError(409, 'x', 'UNIT_NOT_AVAILABLE')).mockRejectedValueOnce(new Error('boom'))
    const w = mnt()
    await fill(w)
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.emitted('conflict')).toHaveLength(1)
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.text()).toContain('Could not save')
  })
})
