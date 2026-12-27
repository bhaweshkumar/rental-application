import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// Files edited in Phase 10 so far; extend this list as each screen is converted (REQ-1101).
const FILES = [
  'components/AppShell.vue',
  'components/TopBar.vue',
  'components/PageHeader.vue',
  'components/FieldInput.vue',
  'components/steps/PropertyStep.vue',
  'views/DealsView.vue',
  'components/MetricCard.vue',
  'views/HomeView.vue',
  'views/HistoryView.vue',
  'views/ActivityView.vue',
  'views/ModulePlaceholderView.vue',
  'views/CompareView.vue',
  'views/SettingsView.vue',
  'components/CommandPalette.vue',
  'components/ShortcutHelp.vue',
  'components/UndoToast.vue',
  'components/EvaluationTabs.vue',
  'components/steps/IncomeStep.vue',
  'components/steps/ExpensesStep.vue',
  'components/steps/FinancingStep.vue',
  'components/steps/FlipPlanStep.vue',
  'components/steps/ValueAddStep.vue',
  'components/steps/AnalysisStep.vue',
  'components/steps/FlipAnalysisStep.vue',
  ...['CardGrid', 'KpiGrid', 'FieldRow', 'PageSection', 'KpiTile'].map((n) => `components/ui/${n}.vue`),
]
const SCALE = new Set(['0', '4px', '8px', '12px', '16px', '24px', '32px'])

const styleOf = (file: string) => /<style[^>]*>([\s\S]*?)<\/style>/.exec(readFileSync(`${process.cwd()}/src/${file}`, 'utf8'))?.[1] ?? ''
const decls = (css: string) => [...css.matchAll(/([a-z-]+)\s*:\s*([^;{}]+);/g)].map((m) => ({ prop: m[1]!, value: m[2]!.trim() }))

describe.each(FILES)('token use in %s', (file) => {
  const css = styleOf(file)

  it('has no hex colors', () => {
    expect(css).not.toMatch(/#[0-9a-fA-F]{3,8}\b/)
  })

  it('takes font sizes from the type scale', () => {
    for (const d of decls(css).filter((x) => x.prop === 'font-size')) expect(d.value).toMatch(/^(var\(--text-(xs|sm|md|lg|xl|2xl)\)|inherit)$/)
  })

  it('takes spacing from the 4/8/12/16/24/32 scale', () => {
    for (const d of decls(css).filter((x) => /^(margin|padding|gap|row-gap|column-gap)(-|$)/.test(x.prop))) {
      const literals = d.value.replace(/var\([^)]*\)/g, ' ').split(/\s+/).filter((t) => /\d/.test(t))
      for (const t of literals) expect(SCALE.has(t), `${file}: ${d.prop}: ${d.value}`).toBe(true)
    }
  })
})
