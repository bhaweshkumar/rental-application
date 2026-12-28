import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { expect, it } from 'vitest'

// jsdom does not apply scoped CSS, so the rule is read from the source (REQ-2304).
it('.kpi-value never breaks inside a value', () => {
  const src = readFileSync(resolve(__dirname, '../KpiTile.vue'), 'utf8')
  const rule = src.match(/\.kpi-value\s*\{([^}]*)\}/)?.[1] ?? ''
  expect(rule).toContain('white-space: nowrap')
  expect(rule).not.toContain('overflow-wrap')
})
