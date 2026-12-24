import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError } from '@/api/client'
import CrmImport from '../CrmImport.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  importCrmDeals: vi.fn<typeof import('@/api/client').importCrmDeals>(),
}))
import { importCrmDeals } from '@/api/client'
const imp = vi.mocked(importCrmDeals)

async function pick(file: File) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/evaluations/:id/history', component: { template: '<i />' } }] })
  const w = mount(CrmImport, { global: { plugins: [router] } })
  const input = w.get('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
  await input.trigger('change')
  await flushPromises()
  return w
}
const json = (size = 10) => new File(['x'.repeat(size)], 'deals.json', { type: 'application/json' })
beforeEach(() => imp.mockReset())

describe('CrmImport', () => {
  it('states the source is preserved and never imports without a chosen file', () => {
    const w = mount(CrmImport, { global: { plugins: [createRouter({ history: createMemoryHistory(), routes: [] })] } })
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
    expect(w.findAll('a').map((a) => a.attributes('href'))).toEqual(['/evaluations/ex9/history'])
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
})
