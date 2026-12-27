import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { ASSESSMENT_LABELS, verdictTone } from '@/format'

const base = readFileSync(`${process.cwd()}/src/assets/base.css`, 'utf8')
const EXPECTED: Record<string, string> = {
  pass: 'success', meets_criteria: 'success',
  fail: 'danger', misses_criteria: 'danger',
  investigate: 'warning', near: 'warning', incomplete: 'warning',
}

describe('verdictTone', () => {
  it('has an expected tone for every LTR and Flip verdict state', () => {
    expect(Object.keys(EXPECTED).sort()).toEqual(Object.keys(ASSESSMENT_LABELS).sort())
    for (const [status, tone] of Object.entries(EXPECTED)) expect(`${status}:${verdictTone(status)}`).toBe(`${status}:${tone}`)
  })

  it('is neutral when there is no verdict', () => {
    expect(verdictTone(undefined)).toBe('neutral')
    expect(verdictTone(null)).toBe('neutral')
  })

  it('has a chip class for every status tone', () => {
    for (const t of ['success', 'warning', 'danger', 'info']) expect(base).toContain(`.chip-${t} {`)
  })
})
