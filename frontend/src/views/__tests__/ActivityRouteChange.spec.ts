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

describe('ActivityView route reuse', () => {
  it('reloads when the route id changes (same component, new deal)', async () => {
    vi.mocked(listActivity).mockResolvedValue({ items: [], next_offset: null } as never)
    mount(ActivityView as never, { global: { stubs: { EvaluationTabs: { template: '<nav />' } }, plugins: [PrimeVue] } })
    await flushPromises()
    route.params.id = 'e2'
    await flushPromises()
    expect(listActivity).toHaveBeenLastCalledWith('e2', 0)
  })
})
