import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import PrimeVue from 'primevue/config'

import { ApiError } from '@/api/client'
import CrmImport from '../CrmImport.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  importCrmDeals: vi.fn<typeof import('@/api/client').importCrmDeals>(),
  importPropertyCsv: vi.fn<typeof import('@/api/client').importPropertyCsv>(),
}))
import { importCrmDeals, importPropertyCsv } from '@/api/client'
const imp = vi.mocked(importCrmDeals)
const impCsv = vi.mocked(importPropertyCsv)

async function pick(file: File, format?: 'csv') {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals/:id/history', component: { template: '<i />' } }] })
  const w = mount(CrmImport, { global: { plugins: [router, PrimeVue] } })
  if (format) await w.get('input[type=radio][value=csv]').setValue(true)
  const input = w.get('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
  await input.trigger('change')
  await flushPromises()
  return w
}
async function commit(w: Awaited<ReturnType<typeof pick>>) {
  await w.get('[data-testid="import-commit"]').trigger('click')
  await flushPromises()
}
const json = (size = 10) => new File(['x'.repeat(size)], 'deals.json', { type: 'application/json' })
beforeEach(() => {
  imp.mockReset()
  impCsv.mockReset()
})

const prev = (n = 1, failed = 0) => ({
  dry_run: true as const,
  imported: Array.from({ length: n }, (_, i) => ({ index: i + 1, name: `${i + 1} Main St` })),
  skipped: [{ index: 9, reason: 'duplicate of existing evaluation' }],
  failed: Array.from({ length: failed }, (_, i) => ({ index: 100 + i, error: 'invalid fields: monthly_rent' })),
})

describe('CrmImport CSV preview', () => {
  it('previews without importing, then commits the held file without the flag', async () => {
    impCsv.mockResolvedValueOnce(prev(2, 1))
    const w = await pick(json(), 'csv')
    const t = w.get('[data-testid="import-preview"]').text()
    expect(t).toContain('Preview, nothing imported yet')
    expect(t).toContain('Would import 2, skip 1, fail 1.')
    expect(t).toContain('Would fail row 100: invalid fields: monthly_rent')
    expect(w.get('[data-testid="import-preview"]').attributes('role')).toBe('status')
    expect(w.emitted('imported')).toBeUndefined()
    expect(impCsv.mock.calls[0]![1]).toEqual({ dryRun: true })
    impCsv.mockResolvedValueOnce({ imported: [{ index: 1, id: 'n1', name: '1 Main St' }], skipped: [], failed: [] })
    await commit(w)
    expect(impCsv).toHaveBeenCalledTimes(2)
    expect(impCsv.mock.calls[1]![0]).toBe(impCsv.mock.calls[0]![0])
    expect(impCsv.mock.calls[1]![1]).toBeUndefined()
    expect(w.get('[data-testid="import-report"]').text()).toContain('Imported 1, skipped 0, failed 0.')
    expect(w.find('[data-testid="import-preview"]').exists()).toBe(false)
    expect(w.emitted('imported')).toHaveLength(1)
  })

  it('disables commit when nothing would import', async () => {
    impCsv.mockResolvedValueOnce(prev(0, 2))
    const w = await pick(json(), 'csv')
    expect(w.get('[data-testid="import-commit"]').attributes('disabled')).toBeDefined()
  })

  it('caps listed failures at 200 with an "and N more" line', async () => {
    impCsv.mockResolvedValueOnce(prev(1, 205))
    const w = await pick(json(), 'csv')
    expect(w.findAll('ul[aria-label="Rows that would fail"] li')).toHaveLength(200)
    expect(w.get('[data-testid="preview-more"]').text()).toBe('and 5 more')
  })

  it('choosing a different file or switching format clears the preview', async () => {
    impCsv.mockResolvedValue(prev(1))
    const w = await pick(json(), 'csv')
    await w.get('[data-testid="import-choose-other"]').trigger('click')
    expect(w.find('[data-testid="import-preview"]').exists()).toBe(false)
    const input = w.get('input[type=file]')
    Object.defineProperty(input.element, 'files', { value: [json()], configurable: true })
    await input.trigger('change')
    await flushPromises()
    expect(w.find('[data-testid="import-preview"]').exists()).toBe(true)
    await w.get('input[type=radio][value=crm]').setValue(true)
    expect(w.find('[data-testid="import-preview"]').exists()).toBe(false)
  })

  it('a failed commit shows the error and keeps the preview', async () => {
    impCsv.mockResolvedValueOnce(prev(1))
    const w = await pick(json(), 'csv')
    impCsv.mockRejectedValueOnce(new ApiError(413, 'HTTP_413', 'big'))
    await commit(w)
    expect(w.get('[data-testid="import-error"]').text()).toContain('5 MB limit')
    expect(w.emitted('imported')).toBeUndefined()
  })
})

describe('CrmImport', () => {
  it('states the source is preserved and never imports without a chosen file', () => {
    const w = mount(CrmImport, { global: { plugins: [createRouter({ history: createMemoryHistory(), routes: [] }), PrimeVue] } })
    expect(w.text()).toContain('original file is preserved locally')
    expect(imp).not.toHaveBeenCalled()
  })

  it('renders imported, skipped (with existing link) and failed, and emits imported', async () => {
    imp.mockResolvedValue({
      imported: [{ index: 0, id: 'n1', name: '1 Main St' }],
      skipped: [{ index: 1, reason: 'duplicate of existing evaluation', existing_id: 'ex9' }, { index: 2, reason: 'duplicate of record 0 in this file' }],
      failed: [{ index: 3, error: 'record has no usable address' }],
    })
    const w = await pick(json())
    const t = w.get('[data-testid="import-report"]').text()
    expect(t).toContain('Imported 1, skipped 2, failed 1.')
    expect(t).toContain('Imported: 1 Main St')
    expect(t).toContain('Skipped record 2: duplicate of existing evaluation')
    expect(t).toContain('Failed record 4: record has no usable address')
    expect(w.findAll('a').map((a) => a.attributes('href'))).toEqual(['/app/deals/ex9/history'])
    expect(w.emitted('imported')).toHaveLength(1)
    expect(imp.mock.calls[0]![0].name).toBe('deals.json')
  })

  it.each([[413, '5 MB limit'], [422, 'JSON array of objects'], [401, 'not authorized']])('whole-file error %i', async (status, text) => {
    imp.mockRejectedValueOnce(new ApiError(status, `HTTP_${status}`, 'server said no'))
    const w = await pick(json())
    expect(w.get('[data-testid="import-error"]').text()).toContain(text)
    expect(w.get('[data-testid="import-error"]').text()).toContain('Nothing was imported')
    expect(w.find('[data-testid="import-report"]').exists()).toBe(false)
    expect(w.emitted('imported')).toBeUndefined()
  })

  it('blocks an oversize file client-side and sends nothing', async () => {
    const w = await pick(json(5 * 1024 * 1024 + 1))
    expect(imp).not.toHaveBeenCalled()
    expect(w.get('[data-testid="import-error"]').text()).toContain('5 MB limit')
  })

  it('format switch changes accept, help text and endpoint', async () => {
    const w = mount(CrmImport, { global: { plugins: [createRouter({ history: createMemoryHistory(), routes: [] }), PrimeVue] } })
    expect(w.get('input[type=file]').attributes('accept')).toContain('.json')
    await w.get('input[type=radio][value=csv]').setValue(true)
    expect(w.get('input[type=file]').attributes('accept')).toContain('.csv')
    expect(w.text()).toContain('purchase_price')
    expect(w.text()).toContain('Blank cells stay unknown')
    impCsv.mockResolvedValue({ imported: [], skipped: [], failed: [], dry_run: true })
    const input = w.get('input[type=file]')
    Object.defineProperty(input.element, 'files', { value: [new File(['address\n1 A'], 'p.csv')], configurable: true })
    await input.trigger('change')
    await flushPromises()
    expect(impCsv).toHaveBeenCalledOnce()
    expect(imp).not.toHaveBeenCalled()
  })

  it('shows ignored columns in the CSV report', async () => {
    impCsv.mockResolvedValue({
      imported: [{ index: 1, id: 'n1', name: '1 Main St' }],
      skipped: [],
      failed: [{ index: 2, error: 'invalid fields: purchase_price' }],
      ignored_columns: ['Owner Name', 'APN'],
    })
    const w = await pick(json(), 'csv')
    await commit(w)
    expect(w.get('[data-testid="ignored-columns"]').text()).toContain('Owner Name, APN')
    expect(w.get('[data-testid="import-report"]').text()).toContain('Imported: 1 Main St (row 1)')
    expect(w.get('[data-testid="import-report"]').text()).toContain('Failed row 2: invalid fields: purchase_price')
    expect(w.emitted('imported')).toHaveLength(1)
  })

  it('CSV 422 shows a CSV-specific message and nothing imported', async () => {
    impCsv.mockRejectedValueOnce(new ApiError(422, 'HTTP_422', 'No address column found'))
    const w = await pick(json(), 'csv')
    const t = w.get('[data-testid="import-error"]').text()
    expect(t).toContain('property CSV')
    expect(t).toContain('Nothing was imported')
    expect(w.emitted('imported')).toBeUndefined()
  })

  it('radios share one group name', () => {
    const w = mount(CrmImport, { global: { plugins: [createRouter({ history: createMemoryHistory(), routes: [] }), PrimeVue] } })
    expect(w.findAll('input[type=radio]').map((r) => r.attributes('name'))).toEqual(['import-format', 'import-format'])
  })
})
