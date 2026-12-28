// REQ-2105: the only code that touches the rental.deals.* keys. Reads never write; bad data reads as empty.
export const VIEWS_KEY = 'rental.deals.views'
export const STARS_KEY = 'rental.deals.stars'
export const LAYOUT_KEY = 'rental.deals.layout'
export const MAX_VIEWS = 20
export const MAX_NAME = 40
export const MAX_STARS = 500

export type Layout = 'list' | 'board'
export interface SavedView {
  name: string
  search: string
  strategy: string
  newOnly: boolean
  starredOnly: boolean
  archived: boolean
  layout: Layout
}

function read(key: string): Record<string, unknown> | null {
  try {
    const raw = localStorage.getItem(key)
    if (raw === null) return null
    const v: unknown = JSON.parse(raw)
    return v && typeof v === 'object' && (v as { version?: unknown }).version === 1 ? (v as Record<string, unknown>) : null
  } catch {
    return null
  }
}

function write(key: string, value: object): boolean {
  try {
    localStorage.setItem(key, JSON.stringify({ version: 1, ...value }))
    return true
  } catch {
    return false
  }
}

const isView = (v: unknown): v is SavedView => {
  const o = v as Record<string, unknown>
  return (
    !!o && typeof o === 'object' && typeof o.name === 'string' && typeof o.search === 'string' && typeof o.strategy === 'string' &&
    typeof o.newOnly === 'boolean' && typeof o.starredOnly === 'boolean' && typeof o.archived === 'boolean' &&
    (o.layout === 'list' || o.layout === 'board')
  )
}

export function readViews(): SavedView[] {
  const v = read(VIEWS_KEY)?.views
  return Array.isArray(v) && v.every(isView) ? v : []
}
export const writeViews = (views: SavedView[]) => write(VIEWS_KEY, { views })

export function readStars(): string[] {
  const ids = read(STARS_KEY)?.ids
  return Array.isArray(ids) && ids.every((i) => typeof i === 'string') ? ids : []
}
export const writeStars = (ids: string[]) => write(STARS_KEY, { ids })

export function readLayout(): Layout {
  return read(LAYOUT_KEY)?.layout === 'board' ? 'board' : 'list'
}
export const writeLayout = (layout: Layout) => write(LAYOUT_KEY, { layout })

/** D8: returns an error message, or null when the name is usable (ignoreName lets a rename keep its own name). */
export function nameError(raw: string, views: SavedView[], ignoreName?: string): string | null {
  const name = raw.trim()
  if (!name) return 'Enter a view name.'
  if (name.length > MAX_NAME) return `View names are at most ${MAX_NAME} characters.`
  if (views.some((v) => v.name !== ignoreName && v.name.toLowerCase() === name.toLowerCase())) return 'A view with that name already exists.'
  return null
}
