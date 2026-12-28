import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { Attachment, Inspection } from '@/api/client'
import AttachmentsView from '../AttachmentsView.vue'
import InspectionView from '../InspectionView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getEvaluation: vi.fn<typeof import('@/api/client').getEvaluation>(),
  listAttachments: vi.fn<typeof import('@/api/client').listAttachments>(),
  uploadAttachment: vi.fn<typeof import('@/api/client').uploadAttachment>(),
  deleteAttachment: vi.fn<typeof import('@/api/client').deleteAttachment>(),
  deleteDealFiles: vi.fn<typeof import('@/api/client').deleteDealFiles>(),
  patchAttachment: vi.fn<typeof import('@/api/client').patchAttachment>(),
  fetchAttachmentBlob: vi.fn<typeof import('@/api/client').fetchAttachmentBlob>(),
  getInspection: vi.fn<typeof import('@/api/client').getInspection>(),
  patchInspectionItem: vi.fn<typeof import('@/api/client').patchInspectionItem>(),
}))
import * as api from '@/api/client'

const att = (n: number, over: Partial<Attachment> = {}): Attachment => ({
  id: `a${n}`, deal_id: 'e1', original_name: `p${n}.jpg`, content_type: 'image/jpeg', kind: 'photo', size_bytes: 2048,
  caption: null, alt_text: null, effective_alt_text: `Photo of 1 Oak St, p${n}.jpg`, orientation: n === 1 ? 6 : null,
  metadata_stripped: true, created_at: '2026-01-01T00:00:00', ...over,
})
const checklist = (over: Partial<Inspection['items'][number]> = {}): Inspection => ({
  id: 'c1', deal_id: 'e1', template_version: '1', summary: { pass: 0, fail: 1, unknown: 1 },
  items: [
    { id: 'i1', group_name: 'Roof', label: 'Shingles', position: 0, state: 'fail', note: null, attachment_ids: [], is_custom: false, ...over },
    { id: 'i2', group_name: 'Roof', label: 'Gutters', position: 1, state: 'unknown', note: null, attachment_ids: [], is_custom: false },
  ],
})

const created: string[] = []
const revoked: string[] = []
beforeEach(() => {
  vi.resetAllMocks()
  created.length = revoked.length = 0
  let n = 0
  URL.createObjectURL = vi.fn<(b: Blob) => string>(() => { const u = `blob:x${n++}`; created.push(u); return u })
  URL.revokeObjectURL = vi.fn<(u: string) => void>((u: string) => { revoked.push(u) })
  vi.mocked(api.getEvaluation).mockResolvedValue({ id: 'e1', name: 'Oak', current_step: 'property', revision: 1, inputs: {}, results: {} })
  vi.mocked(api.fetchAttachmentBlob).mockResolvedValue(new Blob(['x']))
})

async function mountView(view: unknown) {
  const Stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/app/deals/:id/attachments', name: 'deal-attachments', component: view as never },
      { path: '/app/deals/:id/inspection', name: 'deal-inspection', component: view as never },
      { path: '/app/deals/:id/history', name: 'deal-history', component: Stub },
      { path: '/app/deals/:id/activity', name: 'deal-activity', component: Stub },
      { path: '/app/deals/:id/actuals', name: 'deal-actuals', component: Stub },
      { path: '/app/deals/:id/:step', name: 'deal-step', component: Stub },
    ],
  })
  await router.push(view === AttachmentsView ? '/app/deals/e1/attachments' : '/app/deals/e1/inspection')
  const w = mount({ template: '<RouterView />' }, { global: { plugins: [router, PrimeVue] }, attachTo: document.body })
  await flushPromises()
  return w
}

describe('AttachmentsView', () => {
  it('names the file input and every image has non-empty alt from the server (REQ-3015, REQ-3016)', async () => {
    vi.mocked(api.listAttachments).mockResolvedValue([att(1), att(2), att(3, { kind: 'document', content_type: 'application/pdf', original_name: 'r.pdf' })])
    const w = await mountView(AttachmentsView)
    const input = w.get('#att-file')
    expect(w.get('label[for="att-file"]').text()).toContain('Add photos or documents')
    expect(input.attributes('accept')).toBe('image/jpeg,image/png,application/pdf')
    const imgs = w.findAll('img')
    expect(imgs).toHaveLength(2)
    for (const img of imgs) expect(img.attributes('alt')).toMatch(/\S/)
    expect(imgs[0]!.attributes('alt')).toBe('Photo of 1 Oak St, p1.jpg')
    expect(w.get('[data-testid="metadata-notice"]').text()).toContain('PDF metadata is not removed')
    expect(w.findAll('[data-testid="document-row"]')).toHaveLength(1)
  })

  it('rotates by orientation and revokes every object URL on unmount (REQ-3017)', async () => {
    vi.mocked(api.listAttachments).mockResolvedValue([att(1), att(2)])
    const w = await mountView(AttachmentsView)
    expect((w.findAll('img')[0]!.element as HTMLElement).style.transform).toBe('rotate(90deg)')
    expect(created).toHaveLength(2)
    w.unmount()
    expect([...revoked].sort()).toEqual([...created].sort())
  })

  it('maps an upload error code to its message', async () => {
    vi.mocked(api.listAttachments).mockResolvedValue([])
    vi.mocked(api.uploadAttachment).mockRejectedValue(new api.ApiError(415, 'unsupported_type', 'raw'))
    const w = await mountView(AttachmentsView)
    const input = w.get('#att-file').element as HTMLInputElement
    Object.defineProperty(input, 'files', { value: [new File(['x'], 'bad.txt')], configurable: true })
    await w.get('#att-file').trigger('change')
    await flushPromises()
    expect(w.get('[data-testid="attachments-error"]').text()).toBe('bad.txt: Only JPEG, PNG and PDF files are accepted.')
  })

  it('compare: disabled with a reason below two photos, same photo twice shows a message, two photos show both labels', async () => {
    vi.mocked(api.listAttachments).mockResolvedValue([att(1)])
    let w = await mountView(AttachmentsView)
    expect((w.get('#cmp-before').element as HTMLSelectElement).disabled).toBe(true)
    expect(w.get('#cmp-before').attributes('aria-describedby')).toBe('cmp-reason')
    expect(w.get('[data-testid="compare-reason"]').text()).toContain('at least two')
    w.unmount()

    vi.mocked(api.listAttachments).mockResolvedValue([att(1, { caption: 'Kitchen before' }), att(2)])
    w = await mountView(AttachmentsView)
    expect(w.findAll('#cmp-before option').map((o) => o.text())).toEqual(['Choose a photo', 'Kitchen before', 'p2.jpg'])
    await w.get('#cmp-before').setValue('a1')
    await w.get('#cmp-after').setValue('a1')
    expect(w.get('[data-testid="compare-message"]').text()).toBe('Choose two different photos.')
    expect(w.find('[data-testid="compare"]').exists()).toBe(false)
    await w.get('#cmp-after').setValue('a2')
    const cmp = w.get('[data-testid="compare"]')
    expect(cmp.findAll('figcaption').map((f) => f.text())).toEqual(['Before', 'After'])
    expect(cmp.findAll('img').every((i) => /\S/.test(i.attributes('alt') ?? ''))).toBe(true)
  })

  it('delete asks for confirmation and sends nothing until confirmed', async () => {
    vi.mocked(api.listAttachments).mockResolvedValue([att(1)])
    vi.mocked(api.deleteAttachment).mockResolvedValue(undefined)
    const w = await mountView(AttachmentsView)
    await w.get('button[aria-label="Delete p1.jpg"]').trigger('click')
    expect(w.get('[role="dialog"]').text()).toContain('p1.jpg')
    expect(api.deleteAttachment).not.toHaveBeenCalled()
    await w.get('[data-testid="confirm-delete"]').trigger('click')
    await flushPromises()
    expect(api.deleteAttachment).toHaveBeenCalledWith('e1', 'a1')
  })

  it('archived deal disables every write control', async () => {
    vi.mocked(api.getEvaluation).mockResolvedValue({ id: 'e1', name: 'Oak', current_step: 'property', revision: 1, archived: true, inputs: {}, results: {} })
    vi.mocked(api.listAttachments).mockResolvedValue([att(1)])
    const w = await mountView(AttachmentsView)
    expect(w.get('[data-testid="archived-banner"]').text()).toContain('archived')
    expect((w.get('#att-file').element as HTMLInputElement).disabled).toBe(true)
    expect((w.get('button[aria-label="Delete p1.jpg"]').element as HTMLButtonElement).disabled).toBe(true)
  })
})

describe('InspectionView', () => {
  it('radio group per item with text state, live region, and failing items linked from the summary (REQ-3018)', async () => {
    vi.mocked(api.listAttachments).mockResolvedValue([])
    vi.mocked(api.getInspection).mockResolvedValue(checklist())
    vi.mocked(api.patchInspectionItem).mockResolvedValue({ ...checklist(), summary: { pass: 1, fail: 0, unknown: 1 }, items: checklist().items.map((i) => (i.id === 'i2' ? { ...i, state: 'pass' as const } : i)) })
    const w = await mountView(InspectionView)
    expect(w.findAll('h2').map((h) => h.text())).toContain('Roof')
    expect(w.get('[data-testid="summary"]').text()).toBe('Pass 0, Fail 1, Unknown (not yet checked) 1.')
    const groupsRadios = w.findAll('[role="radiogroup"]')
    expect(groupsRadios).toHaveLength(2)
    expect(groupsRadios[0]!.attributes('aria-label')).toBe('State of Shingles')
    expect(groupsRadios[0]!.findAll('input[type="radio"]')).toHaveLength(3)
    expect(new Set(groupsRadios[0]!.findAll('input').map((i) => i.attributes('name'))).size).toBe(1) // native radios give arrow-key movement
    expect(w.findAll('.muted').some((p) => p.text() === 'State: Fail')).toBe(true) // never color alone
    const link = w.get('[data-testid="failing-list"] a')
    expect(link.text()).toBe('Shingles')
    await link.trigger('click')
    await flushPromises()
    expect(document.activeElement?.id).toBe('item-i1')
    await w.findAll('[role="radiogroup"]')[1]!.findAll('input')[0]!.setValue(true)
    await flushPromises()
    expect(api.patchInspectionItem).toHaveBeenCalledWith('e1', 'i2', { state: 'pass' })
    expect(w.get('[data-testid="inspection-status"]').attributes('aria-live')).toBe('polite')
    expect(w.get('[data-testid="inspection-status"]').text()).toBe('Gutters: Pass')
  })

  it('link dialog: accessible names, five-photo limit with reason, keyboard unlink (REQ-3020)', async () => {
    const photos = [1, 2, 3, 4, 5, 6].map((n) => att(n))
    vi.mocked(api.listAttachments).mockResolvedValue(photos)
    vi.mocked(api.getInspection).mockResolvedValue(checklist({ attachment_ids: ['a1'], state: 'unknown' }))
    vi.mocked(api.patchInspectionItem).mockResolvedValue(checklist())
    const w = await mountView(InspectionView)
    const linked = w.get('.linked img')
    expect(linked.attributes('alt')).toBe('Photo of 1 Oak St, p1.jpg')
    expect(w.find('button[aria-label="Unlink photo Photo of 1 Oak St, p1.jpg"]').exists()).toBe(true)

    await w.get('button[aria-label="Link photos to Shingles"]').trigger('click')
    await flushPromises()
    const dialog = w.get('[role="dialog"]')
    expect(dialog.attributes('aria-modal')).toBe('true')
    const boxes = dialog.findAll('input[type="checkbox"]')
    expect(boxes).toHaveLength(6)
    expect(boxes[1]!.element.closest('label')!.textContent).toContain('Photo of 1 Oak St, p2.jpg')
    for (const b of boxes.slice(1, 5)) await b.setValue(true)
    const sixth = boxes[5]!.element as HTMLInputElement
    expect(sixth.disabled).toBe(true)
    expect(sixth.getAttribute('aria-describedby')).toBe('limit-reason')
    expect(dialog.get('#limit-reason').text()).toContain('at most 5')
    expect(dialog.element.contains(document.activeElement)).toBe(true) // focus moved into the dialog
    await dialog.trigger('keydown', { key: 'Escape' })
    expect(w.find('[role="dialog"]').exists()).toBe(false)
    expect(api.patchInspectionItem).not.toHaveBeenCalled()

    await w.get('button[aria-label="Unlink photo Photo of 1 Oak St, p1.jpg"]').trigger('click')
    await flushPromises()
    expect(api.patchInspectionItem).toHaveBeenCalledWith('e1', 'i1', { attachment_ids: [] })
  })

  it('dialog traps Tab inside the panel', async () => {
    vi.mocked(api.listAttachments).mockResolvedValue([att(1)])
    vi.mocked(api.getInspection).mockResolvedValue(checklist())
    const w = await mountView(InspectionView)
    await w.get('button[aria-label="Link photos to Shingles"]').trigger('click')
    await flushPromises()
    const dialog = w.get('[role="dialog"]')
    const last = dialog.findAll('button').at(-1)!.element as HTMLElement
    last.focus()
    await dialog.trigger('keydown', { key: 'Tab' })
    expect(document.activeElement).toBe(dialog.find('input,button').element)
  })
})
