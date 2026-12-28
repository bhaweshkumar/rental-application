import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const view = (n: string) => readFileSync(`${process.cwd()}/src/views/${n}.vue`, 'utf8')
const tpl = (s: string) => /<template>([\s\S]*)<\/template>\s*(<style|$)/.exec(s)![1]!

describe('Phase 30d Settings, Market and Inbox (REQ-3002, REQ-3005)', () => {
  it.each(['SettingsView', 'MarketView', 'InboxView'])('%s has a page lede', (n) => {
    expect(tpl(view(n))).toContain('page-lede')
  })

  it.each(['SettingsView', 'MarketView'])('%s uses PrimeVue buttons and text inputs (checkboxes stay native)', (n) => {
    const t = tpl(view(n))
    expect(t).not.toMatch(/<button\b/)
    expect(t.match(/<input\b[^>]*>/g)?.filter((i) => !/type="checkbox"/.test(i)) ?? []).toEqual([])
  })

  it('Inbox shows EmptyState and card sections', () => {
    const t = tpl(view('InboxView'))
    expect(t).toContain('<EmptyState')
    expect(t).toContain('surface-card')
  })

  it('the token baseline is empty: no literal color, px font size or off-scale spacing remains in any .vue (REQ-3001)', () => {
    expect(JSON.parse(readFileSync(`${process.cwd()}/src/__tests__/tokenUse.baseline.json`, 'utf8'))).toEqual({})
  })
})
