import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { paletteOpen } from '@/composables/useShortcuts'
import CommandPalette from '../CommandPalette.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>().mockResolvedValue({ items: [{ id: 'a/b?c', name: 'Odd id', address: null, current_step: 'income', complete: false, updated_at: null, revision: 1, archived: false }], counts: { total: 1, incomplete: 1 } }),
}))

afterEach(() => {
  paletteOpen.value = false
  document.body.innerHTML = ''
})

describe('H6 palette deep link', () => {
  it('encodes the deal id when opening an evaluation', async () => {
    setActivePinia(createPinia())
    const Stub = { template: '<p>x</p>' }
    const router = createRouter({ history: createMemoryHistory(), routes: ['/', '/app/deals/:id/:step'].map((path) => ({ path, component: Stub })) })
    await router.push('/')
    const w = mount(CommandPalette, { global: { plugins: [router] }, attachTo: document.body })
    paletteOpen.value = true
    await flushPromises()
    const opt = [...document.querySelectorAll<HTMLElement>('[role=option]')].find((o) => o.textContent === 'Odd id')!
    opt.click()
    await flushPromises()
    expect(router.currentRoute.value.params.id).toBe('a/b?c')
    w.unmount()
  })
})
