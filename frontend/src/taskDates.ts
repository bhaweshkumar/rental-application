// REQ-2716: due dates are calendar dates. Never new Date('YYYY-MM-DD') (that is UTC midnight).
const pad = (n: number) => String(n).padStart(2, '0')
const fmt = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium' })

export function parseLocalDate(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number) as [number, number, number]
  return new Date(y, m - 1, d)
}
export const toIsoDate = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
/** The browser's local calendar date, sent as `today` (D3). */
export const localToday = (now: Date = new Date()) => toIsoDate(now)
export function addDays(iso: string, n: number): string {
  const d = parseLocalDate(iso)
  d.setDate(d.getDate() + n)
  return toIsoDate(d)
}
export const formatDueDate = (iso: string | null) => (iso ? fmt.format(parseLocalDate(iso)) : 'No due date')
/** D4: local start of the chosen day, as a UTC instant with Z. */
export const localStartOfDayUtc = (iso: string) => parseLocalDate(iso).toISOString()
