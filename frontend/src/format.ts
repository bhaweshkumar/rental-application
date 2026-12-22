// Display formatting only. All money math happens in the backend (ADR-6).
const fmt = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

type Num = number | null | undefined

function fixed(n: Num, wrap: (s: string) => string): string | null {
  if (typeof n !== 'number' || !Number.isFinite(n)) return null
  const s = fmt.format(Math.abs(n))
  // A value that rounds to zero is shown unsigned.
  return (n < 0 && Number(s.replace(/,/g, '')) !== 0 ? '-' : '') + wrap(s)
}

export const formatCurrency = (n: Num) => fixed(n, (s) => `$${s}`)
/** Input is already in percent units (9.768 means 9.77%). */
export const formatPercent = (n: Num) => fixed(n, (s) => `${s}%`)
export const formatRatio = (n: Num) => fixed(n, (s) => `${s}x`)
