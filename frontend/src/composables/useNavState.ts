import { ref } from 'vue'

import { NAV } from '@/workspaceNav'

// REQ-1101, REQ-1103: sidebar rail and per-section open state, saved under one key.
export const NAV_KEY = 'rental.nav'

const sections = new Set(NAV.filter((e) => e.children?.length).map((e) => e.id))

function read(): { collapsed: boolean; closed: string[] } {
  try {
    const v: unknown = JSON.parse(localStorage.getItem(NAV_KEY) ?? 'null')
    if (v && typeof v === 'object') {
      const { collapsed: c, closed: cl } = v as Record<string, unknown>
      return {
        collapsed: c === true,
        closed: Array.isArray(cl) ? cl.filter((id): id is string => typeof id === 'string' && sections.has(id)) : [],
      }
    }
  } catch {
    // Corrupt or blocked storage: use defaults.
  }
  return { collapsed: false, closed: [] }
}

export const collapsed = ref(false)
export const closed = ref<string[]>([])

export function loadNavState() {
  const s = read()
  collapsed.value = s.collapsed
  closed.value = s.closed
}
loadNavState()

function save() {
  try {
    localStorage.setItem(NAV_KEY, JSON.stringify({ collapsed: collapsed.value, closed: closed.value }))
  } catch {
    // Session-only when storage is unavailable.
  }
}

export function toggleSidebar() {
  collapsed.value = !collapsed.value
  save()
}

export const isOpen = (id: string) => !closed.value.includes(id)

export function toggleSection(id: string) {
  closed.value = isOpen(id) ? [...closed.value, id] : closed.value.filter((x) => x !== id)
  save()
}

export function openSection(id: string) {
  if (isOpen(id)) return
  closed.value = closed.value.filter((x) => x !== id)
  save()
}

// Another tab saved new nav state: follow it.
window.addEventListener('storage', (e) => {
  if (e.key === NAV_KEY || e.key === null) loadNavState()
})
