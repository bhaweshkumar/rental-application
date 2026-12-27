// Input handling, not money math (ADR-6): the suffix is applied by moving the decimal point in the
// digit string, so 1.1m is exactly "1100000" and never goes through float multiplication.
const SHIFT: Record<string, number> = { k: 3, m: 6 }

/** "250k" -> "250000". Returns null when the text has no single k/m suffix on a plain number. */
export function parseShorthand(text: string): string | null {
  const m = /^(-?)(\d*)\.?(\d*)([km])$/i.exec(text.replace(/[,\s$]/g, ''))
  if (!m) return null
  const [, sign = '', int = '', frac = '', suffix = ''] = m
  if (!int && !frac) return null
  const shift = SHIFT[suffix.toLowerCase()] ?? 0
  const padded = frac.padEnd(shift, '0')
  const whole = (int + padded.slice(0, shift)).replace(/^0+(?=\d)/, '') || '0'
  const rest = padded.slice(shift).replace(/0+$/, '')
  return `${whole === '0' ? '' : sign}${whole}${rest ? `.${rest}` : ''}`
}
