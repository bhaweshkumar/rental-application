import { readFileSync, writeFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

import { vueFiles, violations, violationsIn } from './tokenScan'

// Legacy files keep their existing violations frozen in tokenUse.baseline.json. Any new violation fails,
// and so does a baseline file that gets worse. Fix a file, then lower or delete its entry.
// Regenerate with UPDATE_TOKEN_BASELINE=1 only after a deliberate review.
const BASELINE_PATH = `${process.cwd()}/src/__tests__/tokenUse.baseline.json`
const baseline = JSON.parse(readFileSync(BASELINE_PATH, 'utf8')) as Record<string, number>

if (process.env.UPDATE_TOKEN_BASELINE) {
  const next = Object.fromEntries(vueFiles().map((f) => [f, violations(f).length] as const).filter(([, n]) => n > 0))
  writeFileSync(BASELINE_PATH, `${JSON.stringify(next, null, 2)}\n`)
}

describe('token use in every .vue style block', () => {
  it.each(vueFiles())('%s has no new violations', (file) => {
    const found = violations(file)
    expect(found.slice(baseline[file] ?? 0)).toEqual([]) // lists the violations beyond the frozen count
  })

  it.each([
    ['hex', '.a { color: #fff; }'],
    ['rgb', '.a { background: rgb(15 23 42 / 0.5); }'],
    ['rgba', '.a { background: rgba(0, 0, 0, .5); }'],
    ['font-size px', '.a { font-size: 14px; }'],
    ['font shorthand', '.a { font: 600 14px system-ui; }'],
    ['off-scale spacing', '.a { padding: 0.5rem 1rem; }'],
    ['last declaration without a semicolon', '.a { margin: 10px }'],
    ['second style block', '.ok { color: var(--p-primary-color); }\n</style>\n<style scoped>\n.b { gap: 6px; }'],
  ])('scanner flags %s', (_name, css) => {
    expect(violationsIn(`<style scoped>\n${css}\n</style>`)).not.toEqual([])
  })

  it('scanner accepts token-based styles', () => {
    const css = '.a { color: var(--p-primary-color); padding: var(--space-2) 0; margin: 0 0 var(--space-4); font-size: var(--text-sm); font: inherit; gap: 8px }'
    expect(violationsIn(`<style scoped>${css}</style>`)).toEqual([])
  })
})
