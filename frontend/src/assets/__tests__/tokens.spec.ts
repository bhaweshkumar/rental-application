import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'

const read = (rel: string) => readFileSync(new URL(rel, import.meta.url), 'utf8')
const tokens = read('../tokens.css')
const base = read('../base.css')
const main = read('../../main.ts')

const lum = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!
}
const ratio = (a: string, b: string) => {
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x)
  return (hi! + 0.05) / (lo! + 0.05)
}
const token = (name: string) => new RegExp(`--${name}:\\s*(#[0-9a-f]{6})`, 'i').exec(tokens)?.[1] as string

describe('design tokens', () => {
  it.each(['success', 'warning', 'danger', 'info'])('status %s text meets 4.5:1 on its surface', (s) => {
    expect(ratio(token(`status-${s}-text`), token(`status-${s}-surface`))).toBeGreaterThanOrEqual(4.5)
  })

  it('defines the spacing and type scales', () => {
    for (const [n, px] of [[1, 4], [2, 8], [3, 12], [4, 16], [5, 24], [6, 32]]) expect(tokens).toContain(`--space-${n}: ${px}px;`)
    for (const [n, rem] of [['xs', 0.75], ['sm', 0.875], ['md', 1], ['lg', 1.2], ['xl', 1.44], ['2xl', 1.728]]) expect(tokens).toContain(`--text-${n}: ${rem}rem;`)
  })

  it('runs every transition and animation inside the no-preference query', () => {
    const marker = '@media (prefers-reduced-motion: no-preference) {'
    const start = base.indexOf(marker)
    expect(start).toBeGreaterThan(-1)
    let depth = 0
    let end = start
    for (let i = start; i < base.length; i++) {
      if (base[i] === '{') depth++
      if (base[i] === '}' && --depth === 0) {
        end = i
        break
      }
    }
    const outside = base.slice(0, start) + base.slice(end + 1) + tokens
    expect(outside).not.toMatch(/\b(transition|animation)\s*:/)
  })

  it('requests no webfont and imports tokens before base', () => {
    expect(base + tokens).not.toMatch(/@font-face|fonts\.googleapis|@import\s+url/i)
    expect(main.indexOf('tokens.css')).toBeGreaterThan(-1)
    expect(main.indexOf('tokens.css')).toBeLessThan(main.indexOf('base.css'))
  })
})
