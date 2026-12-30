import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter, type RouteRecordRaw } from 'vue-router'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getLeadNotifications: vi.fn<typeof import('@/api/client').getLeadNotifications>(),
}))
import { getLeadNotifications } from '@/api/client'
import { routes } from '@/router'
import { loadNavState, toggleSection } from '@/composables/useNavState'
import { NAV } from '@/workspaceNav'
import AppShell from '../AppShell.vue'

async function shell(path: string, unread = 0) {
  localStorage.clear()
  loadNavState()
  vi.mocked(getLeadNotifications).mockResolvedValue({ unread })
  const router = createRouter({ history: createMemoryHistory(), routes: routes.map((r) => ('component' in r ? { ...r, component: { template: '<p>v</p>' } } : r)) as RouteRecordRaw[] })
  await router.push(path)
  await router.isReady()
  const pinia = createPinia()
  setActivePinia(pinia)
  const w = mount(AppShell, { global: { plugins: [router, pinia, PrimeVue] } })
  await flushPromises()
  return w
}

describe('navigation icons and hierarchy (REQ-1104 amendment)', () => {
  it('gives every live and planned top-level entry an aria-hidden currentColor SVG', async () => {
    const w = await shell('/app')
    const top = NAV.filter((e) => e.status !== 'hidden')
    expect(top.every((e) => e.icon)).toBe(true)
    for (const e of top) {
      const svg = w.get(`#primary-nav > ul > li > .nav-row > a[href="${e.path}"]`).get('svg')
      expect(svg.attributes('aria-hidden')).toBe('true')
      expect(svg.attributes('focusable')).toBe('false')
      expect(svg.attributes('stroke')).toBe('currentColor')
    }
  })

  it('gives every sub-entry a decorative icon and indents them (REQ-1104, Phase 34)', async () => {
    const children = NAV.flatMap((e) => e.children ?? [])
    expect(children.length).toBeGreaterThan(0)
    expect(children.every((c) => c.icon)).toBe(true)
    const w = await shell('/app/deals')
    const sub = w.get('ul.sub')
    expect(sub.classes()).toContain('sub-indent')
    const links = sub.findAll('a')
    expect(links).toHaveLength(children.length)
    for (const a of links) {
      expect(a.classes()).toContain('sub-item')
      expect(a.get('svg').attributes('aria-hidden')).toBe('true')
    }
  })

  it('shows a decorative chevron on a parent and keeps its accessible name', async () => {
    const w = await shell('/app/deals', 2)
    const deals = w.get('a.parent')
    expect(w.get('button[aria-label="Deals pages"] svg.chevron').attributes('aria-hidden')).toBe('true')
    expect(deals.classes()).toContain('expanded')
    expect(deals.attributes('aria-label')).toBe('Deals, 2 new leads')
    const outside = await shell('/app')
    expect(outside.get('a.parent').classes()).toContain('expanded')
    toggleSection('deals')
    await outside.vm.$nextTick()
    expect(outside.get('a.parent').classes()).not.toContain('expanded')
  })
})
