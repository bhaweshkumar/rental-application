/** Case-insensitive match of a search box against any of the given text fields. Empty search matches everything. */
export const matchesText = (search: string, ...fields: (string | null | undefined)[]): boolean => {
  const q = search.trim().toLowerCase()
  return q === '' || fields.some((f) => (f ?? '').toLowerCase().includes(q))
}

/**
 * Sorted copy by a numeric key; null keys stay last in both directions (D4).
 * PrimeVue's nullSortOrder flips nulls with the direction, so a lazy DataTable calls this from @sort.
 */
export function sortNullsLast<T>(rows: readonly T[], key: (row: T) => number | null, order: 1 | -1 | null | undefined): T[] {
  if (!order) return [...rows]
  const known = rows.filter((r) => key(r) !== null).sort((a, b) => order * (key(a)! - key(b)!))
  return [...known, ...rows.filter((r) => key(r) === null)]
}

/** Epoch milliseconds of an ISO timestamp, so mixed formats (Z, +00:00, fractions) order by instant; unparsable sorts as 0. */
export const sortTime = (iso: string | null | undefined): number => {
  const t = Date.parse(iso ?? '')
  return Number.isNaN(t) ? 0 : t
}
