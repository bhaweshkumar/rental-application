// NFR-DEC-05: money math lives in the backend. Vue code may format values, never compute them.
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import { describe, expect, it } from 'vitest'

const SRC = join(__dirname, '..')
// A money-looking identifier followed by an arithmetic operator (x * 12, rent - expenses, a / b).
const MONEY_ARITHMETIC =
  /\w*(rent|price|cash|noi|payment|loan|expense|debt|income|closing|repairs?|dscr|cap_rate|egi|opex)\w*\s*[-+*/]\s*[\w(]/i

const ALLOWED = [/format\.ts$/, /api\/schema\.d\.ts$/, /__tests__\//]

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) return sourceFiles(path)
    return /\.(vue|ts)$/.test(name) ? [path] : []
  })
}

// String literals are prose (labels, help text), not arithmetic: strip them before matching.
const stripStrings = (line: string) => line.replace(/'[^']*'/g, "''").replace(/"[^"]*"/g, '""')

function violations(text: string): string[] {
  return text
    .split('\n')
    .filter((line) => !/^\s*(\/\/|\*)/.test(line) && MONEY_ARITHMETIC.test(stripStrings(line)))
}

describe('money arithmetic gate', () => {
  it('flags a planted money expression', () => {
    expect(violations('const annual = monthly_rent * 12')).toHaveLength(1)
    expect(violations('const cf = noi - annual_debt_service')).toHaveLength(1)
  })

  it('finds no money arithmetic in Vue source outside format.ts', () => {
    const found = sourceFiles(SRC)
      .filter((file) => !ALLOWED.some((rule) => rule.test(file)))
      .flatMap((file) => violations(readFileSync(file, 'utf8')).map((line) => `${relative(SRC, file)}: ${line.trim()}`))
    expect(found).toEqual([])
  })
})
