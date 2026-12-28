import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const src = (n: string) => readFileSync(`${process.cwd()}/src/components/${n}.vue`, 'utf8')
const template = (s: string) => /<template>([\s\S]*)<\/template>\s*(<style|$)/.exec(s)![1]!

describe('Phase 30b: native buttons and inputs become PrimeVue', () => {
  it.each(['ChangeStrategy', 'CriteriaPanel', 'FieldInput'])('%s template has no native <button>', (n) => {
    expect(template(src(n))).not.toMatch(/<button\b/)
  })

  it('CriteriaPanel uses InputText and no literal colors', () => {
    const s = src('CriteriaPanel')
    expect(template(s)).not.toMatch(/<input\b/)
    expect(/<style[^>]*>([\s\S]*?)<\/style>/.exec(s)![1]).not.toMatch(/#[0-9a-fA-F]{3,6}\b/)
  })

  it('ChangeStrategy dialog uses the card tokens and no literal colors', () => {
    const style = /<style[^>]*>([\s\S]*?)<\/style>/.exec(src('ChangeStrategy'))![1]!
    expect(style).not.toMatch(/#[0-9a-fA-F]{3,6}\b/)
    expect(style).toContain('var(--radius-card)')
  })
})
