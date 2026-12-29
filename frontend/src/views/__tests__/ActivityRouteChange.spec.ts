import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { reactive } from 'vue'

import { listActivity } from '@/api/client'
import ActivityView from '../ActivityView.vue'

const route = reactive({ params: { id: 'e1' } })
vi.mock('vue-router', () => ({ useRoute: () => route }))
vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listActivity: vi.fn<typeof import('@/api/client').listActivity>(),
}))

const ev = (id: string) => ({ id, event_type: 'analysis_saved', source_record_id: null, created_at: '2026-01-01T00:00:00Z' })
const mountIt = () => mount(ActivityView as never, { global: { stubs: { EvaluationTabs: { template: '<nav />' } }, plugins: [PrimeVue] } })

describe('ActivityView route reuse', () => {
  it('reloads when the route id changes (same component, new deal)', async () => {
    route.params.id = 'e1'
    vi.mocked(listActivity).mockResolvedValue({ items: [], next_offset: null } as never)
    mountIt()
    await flushPromises()
    route.params.id = 'e2'
    await flushPromises()
    expect(listActivity).toHaveBeenLastCalledWith('e2', 0)
  })

  it('drops a slow stale response for the old id and resets filter', async () => {
    route.params.id = 'e1'
    let resolveOld!: (v: never) => void
    vi.mocked(listActivity).mockReset()
    vi.mocked(listActivity)
      .mockImplementationOnce(() => new Promise((r) => { resolveOld = r as never }))
      .mockResolvedValueOnce({ items: [], next_offset: null } as never)
    const w = mountIt()
    ;(w.vm as unknown as { filter: string }).filter = 'x'
    route.params.id = 'e2'
    await flushPromises()
    expect((w.vm as unknown as { filter: string }).filter).toBe('')
    resolveOld({ items: [ev('old')], next_offset: 5 } as never)
    await flushPromises()
    const vm = w.vm as unknown as { items: unknown[]; next: number | null; loading: boolean; error: string }
    expect(vm.items).toEqual([])
    expect(vm.next).toBeNull()
    expect(vm.loading).toBe(false)
    expect(vm.error).toBe('')
  })

  it('stale failure for the old id sets no error and keeps loading for the new id', async () => {
    route.params.id = 'e1'
    let rejectOld!: (e: Error) => void
    let resolveNew!: (v: never) => void
    vi.mocked(listActivity).mockReset()
    vi.mocked(listActivity)
      .mockImplementationOnce(() => new Promise((_, r) => { rejectOld = r }))
      .mockImplementationOnce(() => new Promise((r) => { resolveNew = r as never }))
    const w = mountIt()
    route.params.id = 'e2'
    await flushPromises()
    rejectOld(new Error('boom'))
    await flushPromises()
    const vm = w.vm as unknown as { loading: boolean; error: string }
    expect(vm.error).toBe('')
    expect(vm.loading).toBe(true)
    resolveNew({ items: [], next_offset: null } as never)
    await flushPromises()
    expect(vm.loading).toBe(false)
  })
})
