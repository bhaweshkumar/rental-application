import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter, type RouteRecordRaw } from 'vue-router'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getLeadNotifications: vi.fn<typeof import('@/api/client').getLeadNotifications>(),
}))
import { getLeadNotifications } from '@/api/client'
import { collapsed, loadNavState, toggleSection } from '@/composables/useNavState'
import { helpOpen, paletteOpen, setShortcutsEnabled } from '@/composables/useShortcuts'
import { routes } from '@/router'
import AppShell from '../AppShell.vue'

let w: VueWrapper
async function boot() {
  localStorage.clear()
  loadNavState()
  setShortcutsEnabled(true)
  vi.mocked(getLeadNotifications).mockResolvedValue({ unread: 0 })
  const router = createRouter({ history: createMemoryHistory(), routes: routes.map((r) => ('component' in r ? { ...r, component: { template: '<p><input id="field" /></p>' } } : r)) as RouteRecordRaw[] })
  await router.push('/app/deals')
  await router.isReady()
  setActivePinia(createPinia())
  w = mount(AppShell, { global: { plugins: [router, PrimeVue] }, slots: { default: '<input id="field" />' }, attachTo: document.body })
  await flushPromises()
}
const press = (key: string, init: KeyboardEventInit = {}, target: EventTarget = document.body) => {
  const e = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...init })
  target.dispatchEvent(e)
  return e
}

beforeEach(boot)
afterEach(() => {
  w.unmount()
  paletteOpen.value = false
  helpOpen.value = false
  document.body.innerHTML = ''
})

describe('sidebar chord (REQ-1106)', () => {
  it('Ctrl+B and Cmd+B toggle and persist, even with single-key shortcuts off', async () => {
    setShortcutsEnabled(false)
    press('b', { ctrlKey: true })
    expect(collapsed.value).toBe(true)
    expect(JSON.parse(localStorage.getItem('rental.nav')!).collapsed).toBe(true)
    press('b', { metaKey: true })
    expect(collapsed.value).toBe(false)
  })

  it('is ignored while typing in a field or when a dialog is open', async () => {
    press('b', { ctrlKey: true }, document.getElementById('field')!)
    expect(collapsed.value).toBe(false)
    const d = document.createElement('div')
    d.setAttribute('role', 'dialog')
    document.body.append(d)
    press('b', { ctrlKey: true })
    expect(collapsed.value).toBe(false)
  })

  it('does not flip saved state on a mobile viewport', async () => {
    const mm = vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: true, addEventListener() {}, removeEventListener() {} } as never)
    press('b', { ctrlKey: true })
    expect(collapsed.value).toBe(false)
    mm.mockRestore()
  })

  it('shortcut help is a ModalDialog that closes on Escape', async () => {
    helpOpen.value = true
    await flushPromises()
    const dlg = document.querySelector('[data-testid="shortcut-help"] [role="dialog"]')!
    expect(dlg.textContent).toContain('Keyboard shortcuts')
    dlg.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    await flushPromises()
    expect(helpOpen.value).toBe(false)
  })

  it('shortcut help closes on a backdrop click but not a panel click', async () => {
    helpOpen.value = true
    await flushPromises()
    document.querySelector<HTMLElement>('[data-testid="shortcut-help"] [role="dialog"]')!.click()
    await flushPromises()
    expect(helpOpen.value).toBe(true)
    document.querySelector<HTMLElement>('[data-testid="shortcut-help"]')!.click()
    await flushPromises()
    expect(helpOpen.value).toBe(false)
  })

  it('is listed in the shortcut help', async () => {
    helpOpen.value = true
    await flushPromises()
    expect(document.querySelector('[data-testid="shortcut-help"]')!.textContent).toMatch(/Cmd\+B.*Ctrl\+B/)
  })
})

describe('arrow-key navigation inside the nav (REQ-1106)', () => {
  const focusables = () => [...document.querySelectorAll<HTMLElement>('#primary-nav a.nav-item, #primary-nav button')]
  const send = (key: string, from: HTMLElement) => {
    from.focus()
    return press(key, {}, from)
  }

  it('moves focus down, up, to first and to last, and prevents page scroll', () => {
    const all = focusables()
    const e = send('ArrowDown', all[0]!)
    expect(e.defaultPrevented).toBe(true)
    expect(document.activeElement).toBe(all[1])
    send('ArrowUp', all[1]!)
    expect(document.activeElement).toBe(all[0])
    send('End', all[0]!)
    expect(document.activeElement).toBe(all.at(-1))
    send('Home', all.at(-1)!)
    expect(document.activeElement).toBe(all[0])
  })

  it('skips links inside a closed sub-menu', async () => {
    toggleSection('deals')
    await flushPromises()
    const names = focusables().map((el) => el.textContent?.trim())
    expect(names).not.toContain('Pipeline')
    const toggle = document.querySelector<HTMLElement>('button[aria-label="Deals pages"]')!
    send('ArrowDown', toggle)
    expect(document.activeElement?.textContent).toContain('Portfolio')
  })

  it('does not stop keys typed in the page content', () => {
    const e = press('ArrowDown', {}, document.getElementById('field')!)
    expect(e.defaultPrevented).toBe(false)
  })
})

describe('review fixes (Phase 34)', () => {
  it('moves focus to the rail toggle when a focused nav link disappears on collapse', async () => {
    const link = [...document.querySelectorAll<HTMLElement>('#primary-nav a.sub-item')].find((a) => a.textContent?.includes('Pipeline'))!
    link.focus()
    press('b', { ctrlKey: true }, link)
    await flushPromises()
    expect(document.activeElement).toBe(document.querySelector('[data-testid="sidebar-toggle"]'))
  })

  it('ignores a held key and an open menu or listbox popup', () => {
    press('b', { ctrlKey: true, repeat: true })
    expect(collapsed.value).toBe(false)
    const m = document.createElement('div')
    m.setAttribute('role', 'listbox')
    document.body.append(m)
    press('b', { ctrlKey: true })
    expect(collapsed.value).toBe(false)
  })

  it('Escape anywhere dismisses rail tooltips; leaving the nav re-enables them', async () => {
    press('b', { ctrlKey: true })
    await flushPromises()
    const nav = document.getElementById('primary-nav')!
    press('Escape')
    await flushPromises()
    expect(nav.classList.contains('tip-dismissed')).toBe(true)
    nav.dispatchEvent(new MouseEvent('mouseover', { bubbles: true }))
    await flushPromises()
    expect(nav.classList.contains('tip-dismissed')).toBe(true)
    nav.dispatchEvent(new MouseEvent('mouseleave'))
    await flushPromises()
    expect(nav.classList.contains('tip-dismissed')).toBe(false)
  })
})
