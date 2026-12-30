import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'

import { getAnalysis } from '@/api/client'
import SnapshotView from '../SnapshotView.vue'

const route = reactive({ params: { id: 'e1', kind: 'analysis', recordId: 'r1' } })
vi.mock('vue-router', () => ({ useRoute: () => route }))
vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getAnalysis: vi.fn<typeof import('@/api/client').getAnalysis>(),
  getDecision: vi.fn<typeof import('@/api/client').getDecision>(),
}))

const rec = (created_at: string) => ({ created_at, payload: { results: { evaluation: { status: 'ok', reasons: [], missing_fields: [], metrics: {} } }, warnings: [] } })
const mountIt = () => mount(SnapshotView as never, { global: { stubs: { EvaluationTabs: { template: '<nav />' }, 'router-link': true } } })

describe('SnapshotView route reuse', () => {
  it('reloads when route params change and ignores the slow stale response', async () => {
    let resolveOld!: (v: never) => void
    vi.mocked(getAnalysis)
      .mockImplementationOnce(() => new Promise((r) => { resolveOld = r as never }))
      .mockResolvedValueOnce(rec('NEW') as never)
    const w = mountIt()
    route.params.recordId = 'r2'
    await flushPromises()
    expect(getAnalysis).toHaveBeenLastCalledWith('e1', 'r2')
    resolveOld(rec('OLD') as never)
    await flushPromises()
    const vm = w.vm as unknown as { analysis: { created_at: string } | null; loading: boolean }
    expect(vm.analysis?.created_at).toBe('NEW')
    expect(vm.loading).toBe(false)
    w.unmount()
  })

  it('hides the old record and its report link, showing Loading, while the next one loads', async () => {
    route.params.recordId = 'r1'
    vi.mocked(getAnalysis).mockResolvedValueOnce(rec('A') as never)
    const w = mountIt()
    await flushPromises()
    vi.mocked(getAnalysis).mockImplementationOnce(() => new Promise(() => {}))
    expect(w.find('[data-testid="open-report"]').exists()).toBe(true)
    route.params.recordId = 'r3'
    await flushPromises()
    expect(w.find('[data-testid="open-report"]').exists()).toBe(false)
    expect(w.text()).not.toContain('Recorded')
    expect(w.text()).toContain('Loading')
  })
})
