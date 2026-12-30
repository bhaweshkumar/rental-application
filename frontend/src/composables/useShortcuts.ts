import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { toggleSidebar } from '@/composables/useNavState'

export const SHORTCUTS_KEY = 'rental.shortcuts'
export const G_TIMEOUT_MS = 1500

export const NAV_COMMANDS = [
  { label: 'New evaluation', to: '/app/deals/new', keys: 'n' },
  { label: 'Home', to: '/app', keys: 'g then h' },
  { label: 'Deals', to: '/app/deals', keys: 'g then p' },
  { label: 'Compare', to: '/app/deals/compare', keys: 'g then c' },
  { label: 'Settings', to: '/app/settings/integrations', keys: 'g then s' },
] as const
const G_TARGETS: Record<string, string> = { h: '/app', p: '/app/deals', c: '/app/deals/compare', s: '/app/settings/integrations' }

// Storage can throw (private mode, blocked cookies): default on, and the toggle still works for the session.
function readEnabled(): boolean {
  try {
    return localStorage.getItem(SHORTCUTS_KEY) !== 'off'
  } catch {
    return true
  }
}

export const paletteOpen = ref(false)
export const helpOpen = ref(false)
export const shortcutsEnabled = ref(readEnabled())

export function setShortcutsEnabled(on: boolean) {
  shortcutsEnabled.value = on
  try {
    localStorage.setItem(SHORTCUTS_KEY, on ? 'on' : 'off')
  } catch {
    // Session-only when storage is unavailable.
  }
}

const dialogOpen = () => document.querySelector('[role="dialog"], dialog[open]') !== null
const typing = (t: EventTarget | null) =>
  t instanceof HTMLElement &&
  (['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName) || t.isContentEditable || t.closest('[contenteditable]:not([contenteditable="false"])') !== null)

export function useShortcuts() {
  const router = useRouter()
  let pendingG: ReturnType<typeof setTimeout> | undefined
  const clearG = () => {
    clearTimeout(pendingG)
    pendingG = undefined
  }

  function onKey(e: KeyboardEvent) {
    // Cmd/Ctrl+K is a modifier chord, so it stays on when single-key shortcuts are off.
    if ((e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'k') {
      e.preventDefault()
      helpOpen.value = false
      paletteOpen.value = !paletteOpen.value
      return
    }
    // Cmd/Ctrl+B (REQ-1106) is also a modifier chord; it must not steal the key from a field or dialog.
    if ((e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'b') {
      // Not on key repeat, and not behind an open dialog or a menu/listbox popup (e.g. PrimeVue Select, Menu).
      // The rail is desktop-only, so on mobile the chord would flip saved state with no visible effect.
      if (window.matchMedia?.('(max-width: 768px)').matches) return
      if (e.repeat || e.defaultPrevented || typing(e.target) || dialogOpen() || document.querySelector('[role="menu"], [role="listbox"]')) return
      e.preventDefault()
      toggleSidebar()
      return
    }
    if (!shortcutsEnabled.value || e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented) return
    if (typing(e.target) || dialogOpen()) return
    const wasG = pendingG !== undefined
    clearG()
    if (wasG) {
      const to = G_TARGETS[e.key]
      if (to) void router.push(to)
      return
    }
    if (e.key === 'g') pendingG = setTimeout(clearG, G_TIMEOUT_MS)
    else if (e.key === 'n') void router.push('/app/deals/new')
    else if (e.key === '?') helpOpen.value = true
  }

  onMounted(() => document.addEventListener('keydown', onKey))
  onBeforeUnmount(() => {
    document.removeEventListener('keydown', onKey)
    clearG()
  })
}
