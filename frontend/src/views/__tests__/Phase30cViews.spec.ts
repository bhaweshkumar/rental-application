import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const view = (n: string) => readFileSync(`${process.cwd()}/src/views/${n}.vue`, 'utf8')
const base = readFileSync(`${process.cwd()}/src/assets/base.css`, 'utf8')
const tpl = (s: string) => /<template>([\s\S]*)<\/template>\s*(<style|$)/.exec(s)![1]!

describe('Phase 30c analysis pages (REQ-3005)', () => {
  it.each(['CompareView', 'SensitivityView', 'CompsView', 'ScenariosView', 'ActualsView', 'AttachmentsView', 'InspectionView', 'ReportsView'])('%s has a page lede', (n) => {
    expect(tpl(view(n))).toContain('page-lede')
  })

  it.each(['CompareView', 'CompsView', 'ActualsView', 'HistoryView', 'ActivityView', 'ReportsView', 'AttachmentsView'])('%s shows EmptyState when empty', (n) => {
    expect(tpl(view(n))).toContain('<EmptyState')
  })

  it.each(['ReportsView', 'ReportView'])('%s uses PrimeVue buttons, not native', (n) => {
    expect(tpl(view(n))).not.toMatch(/<button\b/)
  })

  it('base.css styles every native select, file input and top-level section card', () => {
    expect(base).toMatch(/(^|\n)select,\s*\n?\.ui-select\s*\{/)
    expect(base).toContain("input[type='file']::file-selector-button")
    expect(base).toMatch(/main > section:not\([^)]*\)[^{]*\{[^}]*border-radius:\s*var\(--radius-card\)/)
  })

  it('disabled selects look disabled, and no view overrides the global select padding or height', () => {
    expect(base).toMatch(/select:disabled,\s*\n?\.ui-select:disabled\s*\{[^}]*opacity/)
    for (const n of ['CompsView', 'AttachmentsView', 'SensitivityView']) {
      expect(`${n}: ${/<style[^>]*>([\s\S]*?)<\/style>/.exec(view(n))![1]}`).not.toMatch(/select\s*\{[^}]*(padding|min-height)/)
    }
  })

  it('the section card rule sets only margin-bottom so a panel keeps its own margin-top', () => {
    const rule = /main > section:not\(\.page-section\):not\(\.import-card\):has\(\*\)\s*\{([^}]*)\}/.exec(base)![1]!
    expect(rule).toContain('margin-bottom: var(--space-5)')
    expect(rule).not.toMatch(/margin:\s/)
  })
})
