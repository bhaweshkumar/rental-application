import { describe, expect, it } from 'vitest'
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const read = (rel: string) => readFileSync(new URL(rel, import.meta.url), 'utf8')
const tokens = read('../tokens.css')
const base = read('../base.css')
const main = read('../../main.ts')

// Removes every `marker { ... }` block (balanced braces) from css.
function stripBlocks(css: string, marker: string): string {
  let out = css
  for (let at = out.indexOf(marker); at !== -1; at = out.indexOf(marker)) {
    let depth = 0
    let end = out.length - 1
    for (let i = out.indexOf('{', at); i < out.length; i++) {
      if (out[i] === '{') depth++
      if (out[i] === '}' && --depth === 0) {
        end = i
        break
      }
    }
    out = out.slice(0, at) + out.slice(end + 1)
  }
  return out
}

const walk = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? (e.name === '__tests__' ? [] : walk(join(dir, e.name))) : [join(dir, e.name)]))
// Every .css file and every .vue style block under src.
function allStyles(): [string, string][] {
  return walk(`${process.cwd()}/src`).flatMap((f): [string, string][] => {
    if (f.endsWith('.css')) return [[f, readFileSync(f, 'utf8')]]
    if (!f.endsWith('.vue')) return []
    return [...readFileSync(f, 'utf8').matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map((m): [string, string] => [f, m[1]!])
  })
}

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

  it('defines the Phase 30 enterprise density tokens', () => {
    for (const d of ['--radius: 6px;', '--radius-card: 8px;', '--control-height: 40px;', '--target-min: 24px;', '--space-7: 40px;', '--space-8: 48px;', '--card-padding: 24px;']) expect(tokens).toContain(d)
    expect(tokens).toMatch(/--shadow-card-hover:/)
  })

  it('neutralizes transitions and animations under reduced motion', () => {
    expect(base).toMatch(/@media \(prefers-reduced-motion: reduce\) \{[^@]*transition: none !important;[^@]*animation: none !important;/)
  })

  it('keeps every transition and animation in every stylesheet inside the no-preference gate', () => {
    const offenders: string[] = []
    for (const [file, css] of allStyles()) {
      const outside = stripBlocks(stripBlocks(css, '@media (prefers-reduced-motion: no-preference)'), '@media (prefers-reduced-motion: reduce)')
      if (/\b(transition|animation)(-[a-z-]+)?\s*:|@keyframes/.test(outside)) offenders.push(file)
    }
    expect(offenders).toEqual([])
  })

  it('has a no-preference gate in base.css', () => {
    expect(base).toContain('@media (prefers-reduced-motion: no-preference)')
  })

  it('requests no webfont and imports tokens before base', () => {
    expect(base + tokens).not.toMatch(/@font-face|fonts\.googleapis|@import\s+url/i)
    expect(main.indexOf('tokens.css')).toBeGreaterThan(-1)
    expect(main.indexOf('tokens.css')).toBeLessThan(main.indexOf('base.css'))
  })
})
