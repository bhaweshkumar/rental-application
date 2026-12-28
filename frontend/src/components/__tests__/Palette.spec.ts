import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { defineComponent, h } from 'vue'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'

import type { EvaluationSummary } from '@/api/client'
import { helpOpen, paletteOpen, setShortcutsEnabled, SHORTCUTS_KEY, shortcutsEnabled, useShortcuts } from '@/composables/useShortcuts'
import SettingsView from '@/views/SettingsView.vue'
import CommandPalette from '../CommandPalette.vue'
import ShortcutHelp from '../ShortcutHelp.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  getProviderState: vi.fn<typeof import('@/api/client').getProviderState>(),
  getWebhookState: vi.fn<typeof import('@/api/client').getWebhookState>(),
}))
import { ApiError, getProviderState, getWebhookState, listEvaluations } from '@/api/client'

const ev = (id: string, name: string): EvaluationSummary => ({ id, name, address: null, current_step: 'income', complete: false, updated_at: null, revision: 1, archived: false })
const list = (...items: EvaluationSummary[]) => ({ items, counts: { total: items.length, incomplete: items.length } })

let w: VueWrapper
let router: Router
const Host = defineComponent({
  setup() {
    useShortcuts()
    return () => h('div', [h('button', { id: 'opener' }, 'open'), h('input', { id: 'field' }), h(CommandPalette), h(ShortcutHelp)])
  },
})
async function boot() {
  setActivePinia(createPinia())
  const Stub = { template: '<p>x</p>' }
  router = createRouter({ history: createMemoryHistory(), routes: ['/', '/app/deals/new', '/app/deals', '/app/deals/compare', '/app/settings/integrations', '/app/deals/:id/:step'].map((path) => ({ path, component: Stub })) })
  await router.push('/')
  w = mount(Host, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
}
const press = (key: string, init: KeyboardEventInit = {}, target: EventTarget = document.body) =>
  target.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...init }))
const inPalette = (key: string) => press(key, {}, document.querySelector('[data-testid="command-palette"] input')!)
const options = () => [...document.querySelectorAll('[role=option]')].map((o) => o.textContent)

beforeEach(async () => {
  localStorage.clear()
  setShortcutsEnabled(true)
  vi.mocked(listEvaluations).mockReset().mockResolvedValue(list(ev('a', 'Maple St'), ev('b', 'Oak Ave')))
  await boot()
})
afterEach(() => {
  w.unmount()
  paletteOpen.value = false
  helpOpen.value = false
  vi.useRealTimers()
  document.body.innerHTML = ''
})

describe('command palette (REQ-605)', () => {
  it('Ctrl+K and Cmd+K open and close it, even while a field has focus', async () => {
    const field = document.getElementById('field')!
    field.focus()
    press('k', { ctrlKey: true }, field)
    await flushPromises()
    expect(document.querySelector('[role=dialog][aria-label="Command palette"]')).not.toBeNull()
    expect(document.activeElement).toBe(document.querySelector('[role=combobox]'))
    press('k', { metaKey: true })
    await flushPromises()
    expect(document.querySelector('[role=dialog]')).toBeNull()
  })

  it('lists commands then active evaluations, filters by substring, shows No matches', async () => {
    press('k', { ctrlKey: true })
    await flushPromises()
    expect(options()).toEqual(['New evaluation', 'Home', 'Deals', 'Compare', 'Settings', 'Keyboard shortcuts', 'Maple St', 'Oak Ave'])
    const input = document.querySelector<HTMLInputElement>('[role=combobox]')!
    input.value = 'MAP'
    input.dispatchEvent(new Event('input'))
    await flushPromises()
    expect(options()).toEqual(['Maple St'])
    input.value = 'zzz'
    input.dispatchEvent(new Event('input'))
    await flushPromises()
    expect(document.body.textContent).toContain('No matches')
  })

  it('arrow keys move, Enter runs a navigation command', async () => {
    press('k', { ctrlKey: true })
    await flushPromises()
    inPalette('ArrowDown')
    await flushPromises()
    expect(document.querySelector('[aria-selected=true]')?.textContent).toBe('Home')
    inPalette('ArrowDown')
    await flushPromises()
    inPalette('Enter')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/app/deals')
    expect(paletteOpen.value).toBe(false)
  })

  it('running an evaluation entry opens its current step', async () => {
    press('k', { ctrlKey: true })
    await flushPromises()
    ;[...document.querySelectorAll<HTMLElement>('[role=option]')].find((o) => o.textContent === 'Oak Ave')!.click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/app/deals/b/income')
  })

  it('Escape closes and focus returns to the opener', async () => {
    const opener = document.getElementById('opener')!
    opener.focus()
    press('k', { ctrlKey: true })
    await flushPromises()
    inPalette('Escape')
    await flushPromises()
    expect(document.querySelector('[role=dialog]')).toBeNull()
    expect(document.activeElement).toBe(opener)
  })

  it('Tab keeps focus inside the dialog', async () => {
    press('k', { ctrlKey: true })
    await flushPromises()
    const input = document.querySelector<HTMLInputElement>('[role=combobox]')!
    const ev = new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true })
    input.dispatchEvent(ev)
    expect(ev.defaultPrevented).toBe(true)
  })

  it('a store load failure keeps commands working and shows an error line', async () => {
    vi.mocked(listEvaluations).mockRejectedValue(new ApiError(500, 'X', 'boom'))
    press('k', { ctrlKey: true })
    await flushPromises()
    expect(document.body.textContent).toContain('Could not load evaluations: boom')
    expect(options()).toContain('Settings')
    ;[...document.querySelectorAll<HTMLElement>('[role=option]')].find((o) => o.textContent === 'Settings')!.click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/app/settings/integrations')
  })

  it('caps evaluations at 50', async () => {
    vi.mocked(listEvaluations).mockResolvedValue(list(...Array.from({ length: 60 }, (_, i) => ev(`id${i}`, `Deal ${i}`))))
    press('k', { ctrlKey: true })
    await flushPromises()
    expect(options().filter((o) => o?.startsWith('Deal '))).toHaveLength(50)
  })

  it('has "Keyboard shortcuts" command that opens the help dialog', async () => {
    press('k', { ctrlKey: true })
    await flushPromises()
    ;[...document.querySelectorAll<HTMLElement>('[role=option]')].find((o) => o.textContent === 'Keyboard shortcuts')!.click()
    await flushPromises()
    expect(document.querySelector('[data-testid="shortcut-help"]')?.textContent).toContain('Cmd+K')
  })
})

describe('keyboard shortcuts (REQ-606)', () => {
  it.each([['h', '/app'], ['p', '/app/deals'], ['c', '/app/deals/compare'], ['s', '/app/settings/integrations']])('g then %s goes to %s', async (key, path) => {
    await router.push('/app/deals/new')
    press('g')
    press(key)
    await flushPromises()
    expect(router.currentRoute.value.path).toBe(path)
  })

  it('n opens New evaluation; ? opens help', async () => {
    press('n')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/app/deals/new')
    press('?', { shiftKey: true })
    await flushPromises()
    expect(helpOpen.value).toBe(true)
    expect(document.querySelector('[role=dialog]')?.textContent).toContain('Ctrl+K')
  })

  it('the g sequence times out after 1.5 seconds', async () => {
    vi.useFakeTimers()
    press('g')
    vi.advanceTimersByTime(1499)
    press('s')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/app/settings/integrations')
    await router.push('/')
    press('g')
    vi.advanceTimersByTime(1501)
    press('s')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/')
  })

  it('is ignored in fields, with a modifier, and with a dialog open', async () => {
    press('n', {}, document.getElementById('field')!)
    press('n', { ctrlKey: true })
    press('n', { altKey: true })
    paletteOpen.value = true
    await flushPromises()
    press('n')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/')
  })

  it('toggle off disables single keys, persists, and Ctrl+K still works', async () => {
    setShortcutsEnabled(false)
    expect(localStorage.getItem(SHORTCUTS_KEY)).toBe('off')
    press('n')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/')
    press('k', { ctrlKey: true })
    await flushPromises()
    expect(paletteOpen.value).toBe(true)
  })

  it('survives storage that throws', () => {
    const spy = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('denied')
    })
    expect(() => setShortcutsEnabled(false)).not.toThrow()
    expect(shortcutsEnabled.value).toBe(false)
    spy.mockRestore()
  })

  it('Settings checkbox reflects and changes the setting', async () => {
    vi.mocked(getProviderState).mockResolvedValue({ configured: false, key_hint: null, consent: false, consent_updated_at: null })
    vi.mocked(getWebhookState).mockResolvedValue({ configured: false, key_hint: null, endpoint: '/x' })
    const s = mount(SettingsView, { global: { plugins: [PrimeVue] } })
    await flushPromises()
    const box = s.get('[data-testid="shortcuts-toggle"]')
    expect((box.element as HTMLInputElement).checked).toBe(true)
    await box.setValue(false)
    expect(shortcutsEnabled.value).toBe(false)
    expect(localStorage.getItem(SHORTCUTS_KEY)).toBe('off')
    s.unmount()
  })
})

describe('palette fix wave', () => {
  it('reuses loaded items instead of reloading on each open', async () => {
    press('k', { ctrlKey: true })
    await flushPromises()
    press('k', { ctrlKey: true })
    await flushPromises()
    press('k', { ctrlKey: true })
    await flushPromises()
    expect(listEvaluations).toHaveBeenCalledTimes(1)
  })

  it('a stale load response cannot land after a newer one', async () => {
    const { useEvaluationsStore } = await import('@/stores/evaluations')
    const store = useEvaluationsStore()
    let first!: (v: ReturnType<typeof list>) => void
    vi.mocked(listEvaluations).mockReset()
    vi.mocked(listEvaluations).mockImplementationOnce(() => new Promise((r) => (first = r)))
    vi.mocked(listEvaluations).mockResolvedValueOnce(list(ev('n', 'Newer')))
    const slow = store.load()
    await store.load()
    first(list(ev('o', 'Older')))
    await slow
    expect(store.items.map((i) => i.name)).toEqual(['Newer'])
  })

  it('says commands only while archived evaluations are open', async () => {
    const { useEvaluationsStore } = await import('@/stores/evaluations')
    useEvaluationsStore().archived = true
    press('k', { ctrlKey: true })
    await flushPromises()
    expect(document.body.textContent).toContain('Showing commands only while archived evaluations are open.')
    expect(options()).toEqual(['New evaluation', 'Home', 'Deals', 'Compare', 'Settings', 'Keyboard shortcuts'])
  })

  it('removes its key listener on unmount', async () => {
    w.unmount()
    press('n')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/')
    await boot() // afterEach unmounts this one
  })
})
