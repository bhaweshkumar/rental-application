import { afterEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter, type RouteRecordRaw } from 'vue-router'

import { helpOpen, paletteOpen } from '@/composables/useShortcuts'
import { useLeadNotificationsStore } from '@/stores/leadNotifications'
import { routes } from '@/router'
import TopBar from '../TopBar.vue'

const mounted: { unmount: () => void }[] = []
const Stub = { template: '<p>view</p>' }

async function render(unread = 0) {
  const router = createRouter({ history: createMemoryHistory(), routes: routes.map((r) => ('component' in r ? { ...r, component: Stub } : r)) as RouteRecordRaw[] })
  await router.push('/app')
  const pinia = createPinia()
  setActivePinia(pinia)
  useLeadNotificationsStore().unread = unread
  const w = mount(TopBar, { props: { menuOpen: false }, attachTo: document.body, global: { plugins: [router, pinia, PrimeVue], stubs: { transition: false } } })
  await flushPromises()
  mounted.push(w)
  return { w, router }
}
const items = () => [...document.querySelectorAll('[role="menuitem"]')].map((e) => e.textContent?.trim())
afterEach(() => {
  mounted.splice(0).forEach((w) => w.unmount())
  paletteOpen.value = false
  helpOpen.value = false
})

describe('TopBar (REQ-804)', () => {
  it('keeps full accessible names beside the short visible labels (REQ-1402, D2)', async () => {
    const { w } = await render(5)
    expect(w.get('[data-testid="topbar-search"] .lbl-long').text()).toBe('Search or jump…')
    expect(w.get('[data-testid="topbar-search"] .lbl-short').attributes('aria-hidden')).toBe('true')
    expect(w.get('[data-testid="topbar-bell"]').attributes('aria-label')).toBe('Notifications, 5 new leads')
    expect(w.get('[data-testid="topbar-new"]').text()).toBe('+ New')
    expect(w.get('[data-testid="topbar-account"]').text()).toBe('Account')
  })

  it('has named controls in order', async () => {
    const { w } = await render()
    expect(w.findAll('button, a').map((e) => e.attributes('aria-label') ?? (e.findAll(':scope > span:not([aria-hidden])').map((x) => x.text()).join('') || e.text()))).toEqual([
      'Menu', 'Search or jump…', '+ New', 'Notifications, no new leads', 'Account',
    ])
  })

  it('search opens the command palette', async () => {
    const { w } = await render()
    await w.get('[data-testid="topbar-search"]').trigger('click')
    expect(paletteOpen.value).toBe(true)
  })

  it('+ New lists Deal analysis and navigates; Escape closes the menu', async () => {
    const { w, router } = await render()
    const btn = w.get('[data-testid="topbar-new"]')
    await btn.trigger('click')
    await flushPromises()
    expect(btn.attributes('aria-expanded')).toBe('true')
    expect(items()).toEqual(['Deal analysis'])
    document.querySelector('[role="menu"]')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true }))
    await new Promise((r) => setTimeout(r, 100))
    await flushPromises()
    expect(btn.attributes('aria-expanded')).toBe('false')
    await btn.trigger('click')
    await flushPromises()
    ;(document.querySelector('[role="menuitem"] a, [role="menuitem"] [data-pc-section="itemlink"]') as HTMLElement).click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/app/deals/new')
  })

  it('account menu lists Settings and Keyboard shortcuts, with no sign-in or sign-out', async () => {
    const { w } = await render()
    await w.get('[data-testid="topbar-account"]').trigger('click')
    await flushPromises()
    expect(items()).toEqual(['Settings', 'Keyboard shortcuts'])
    ;[...document.querySelectorAll<HTMLElement>('[role="menuitem"] [data-pc-section="itemlink"]')][1]!.click()
    expect(helpOpen.value).toBe(true)
  })

  it('bell shows no badge at zero and links to new leads with the count in its name', async () => {
    const zero = await render(0)
    expect(zero.w.find('[data-testid="bell-badge"]').exists()).toBe(false)
    const { w } = await render(3)
    const bell = w.get('[data-testid="topbar-bell"]')
    expect(bell.attributes('aria-label')).toBe('Notifications, 3 new leads')
    expect(bell.attributes('href')).toBe('/app/deals?leads=new')
    expect(w.get('[data-testid="bell-badge"]').text()).toBe('3')
  })

  it('bell uses the singular and caps at 99+', async () => {
    expect((await render(1)).w.get('[data-testid="topbar-bell"]').attributes('aria-label')).toBe('Notifications, 1 new lead')
    expect((await render(120)).w.get('[data-testid="bell-badge"]').text()).toBe('99+')
  })
})
