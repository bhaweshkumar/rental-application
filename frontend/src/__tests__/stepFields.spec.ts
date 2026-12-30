import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

import { ASSET_TYPES, FIELDS, FINANCING_MODES, FLIP_CRITERIA_FIELDS, FLIP_LOAN_MODES, MARKET_PHASES, US_STATES, WHOLESALE_CRITERIA_FIELDS, STR_CRITERIA_FIELDS, MULTIFAMILY_CRITERIA_FIELDS, helpText, nextYear, validateText, type FieldDef } from '../stepFields'

const read = (rel: string) => readFileSync(resolve(process.cwd(), '..', rel), 'utf8') // vitest root is frontend/
const schema = read('backend/app/models/schemas/evaluations.py')
const constants = read('backend/app/constants/real_estate.py')

const num = (s: string) => Number(s.replaceAll('_', ''))
const CLASS_OF: Record<string, string> = {
  property: 'PropertyInputs', income: 'IncomeInputs', expenses: 'ExpenseInputs', financing: 'FinancingInputs', value_add: 'ValueAddInputs', flip: 'FlipInputs', flip_criteria: 'FlipCriteriaInputs', wholesale: 'WholesaleInputs', wholesale_criteria: 'WholesaleCriteriaInputs', str: 'StrInputs', str_criteria: 'StrCriteriaInputs', multifamily: 'MultifamilyInputs', multifamily_criteria: 'MultifamilyCriteriaInputs', top: 'EvaluationInputs',
}
const group1 = (re: RegExp, s: string) => re.exec(s)?.[1] ?? ''
const opt = (v: string) => (v === '' ? undefined : num(v))

function aliasOf(name: string) {
  const m = new RegExp(`^${name} = Annotated\\[(\\w+), Field\\(([^)]*)\\)`, 'm').exec(schema)
  return { type: m?.[1] ?? '', args: m?.[2] ?? '' }
}

function backendBounds(f: FieldDef) {
  const cls = CLASS_OF[f.group ?? 'top'] ?? ''
  const block = schema.split(/^class /m).find((b) => b.startsWith(cls)) ?? ''
  const line = block.split('\n').find((l) => l.trim().startsWith(`${f.key}:`)) ?? ''
  let args = line
  let type = group1(/Optional\[(\w+)\]/, line)
  if (/^[A-Z]/.test(type)) ({ type, args } = aliasOf(type)) // Money, Pct, IntPct, LtvPct
  return {
    min: opt(group1(/\bge=(-?[\d_.e+]+)/, args)),
    max: opt(group1(/\ble=([\d_.e+]+)/, args)),
    integer: type === 'int',
    maxLength: opt(group1(/max_length=(\d+)/, args) || group1(/non_blank_str\((\d+)\)/, args)),
  }
}

describe('frontend bounds mirror backend schema', () => {
  for (const [step, fields] of Object.entries(FIELDS)) {
    for (const f of fields.filter((x) => x.kind !== 'select')) {
      it(`${step}.${f.key}`, () => {
        const backend = backendBounds(f)
        const mine =
          f.kind === 'text'
            ? { min: undefined, max: undefined, integer: false, maxLength: f.maxLength }
            : { min: f.min, max: f.max?.(), integer: Boolean(f.integer), maxLength: undefined }
        // year_built's upper bound is computed server-side as next calendar year.
        const yearRule = f.key === 'year_built' && schema.includes('v > date.today().year + 1')
        expect(mine).toEqual(yearRule ? { ...backend, max: nextYear() } : backend)
      })
    }
  }

  for (const f of FLIP_CRITERIA_FIELDS) {
    it(`flip_criteria.${f.key}`, () => {
      expect({ min: f.min, max: f.max?.(), integer: Boolean(f.integer), maxLength: undefined }).toEqual(backendBounds(f))
    })
  }

  for (const f of WHOLESALE_CRITERIA_FIELDS) {
    it(`wholesale_criteria.${f.key}`, () => {
      expect({ min: f.min, max: f.max?.(), integer: Boolean(f.integer), maxLength: undefined }).toEqual(backendBounds(f))
    })
  }

  for (const f of STR_CRITERIA_FIELDS.filter((x) => x.key !== 'dscr_target')) { // dscr_target's bounds are inline Annotated; asserted below
    it(`str_criteria.${f.key}`, () => {
      expect({ min: f.min, max: f.max?.(), integer: Boolean(f.integer), maxLength: undefined }).toEqual(backendBounds(f))
    })
  }

  it('str_criteria.dscr_target mirrors the backend 0 to 100 range', () => {
    expect(schema).toMatch(/dscr_target: Optional\[Annotated\[float, Field\(ge=0, le=100/)
    expect(STR_CRITERIA_FIELDS.find((x) => x.key === 'dscr_target')).toMatchObject({ min: 0 })
  })

  for (const f of MULTIFAMILY_CRITERIA_FIELDS.filter((x) => x.key !== 'dscr_target')) {
    it(`multifamily_criteria.${f.key}`, () => {
      expect({ min: f.min, max: f.max?.(), integer: Boolean(f.integer), maxLength: undefined }).toEqual(backendBounds(f))
    })
  }

  it('every selectable list equals the backend list', () => {
    expect([...FLIP_LOAN_MODES]).toEqual([...group1(/\n    loan_mode: Optional\[Literal\[([^\]]*)\]\]/, schema).matchAll(/"([^"]*)"/g)].map((m) => m[1]))
    const list = (src: string, name: string) =>
      [...group1(new RegExp(`${name} = \\[([^\\]]*)\\]`), src).matchAll(/"([^"]*)"/g)].map((m) => m[1])
    expect([...ASSET_TYPES]).toEqual(list(constants, 'ASSET_TYPE_OPTIONS'))
    expect([...MARKET_PHASES]).toEqual(list(constants, 'MARKET_PHASE_OPTIONS'))
    expect([...US_STATES]).toEqual(list(constants, 'US_STATES').filter(Boolean))
    expect([...FINANCING_MODES]).toEqual([...group1(/\n    mode: Optional\[Literal\[([^\]]*)\]\]/, schema).matchAll(/"([^"]*)"/g)].map((m) => m[1]))
  })

  it('financing is mortgage-only: LTV starts at 1', () => {
    expect(FIELDS.financing.find((f) => f.key === 'ltv_pct')).toMatchObject({ min: 1 })
  })
})

describe('validateText and helpText', () => {
  const f = (key: string) => Object.values(FIELDS).flat().find((x) => x.key === key)!
  it('accepts boundaries and rejects outside', () => {
    expect(validateText(f('ltv_pct'), '1')).toBeNull()
    expect(validateText(f('ltv_pct'), '100')).toBeNull()
    expect(validateText(f('ltv_pct'), '0')).toMatch(/1 to 100/)
    expect(validateText(f('ltv_pct'), '101')).toMatch(/1 to 100/)
    expect(validateText(f('ltv_pct'), '50.5')).toMatch(/whole/)
    expect(validateText(f('vacancy_pct'), '7.5')).toBeNull()
    expect(validateText(f('monthly_rent'), '-1')).not.toBeNull()
    expect(validateText(f('monthly_rent'), '1,500.25')).toBeNull()
    expect(validateText(f('monthly_rent'), 'abc')).toMatch(/number/)
    expect(validateText(f('year_built'), '1799')).not.toBeNull()
    expect(validateText(f('year_built'), String(nextYear()))).toBeNull()
    expect(validateText(f('year_built'), String(nextYear() + 1))).not.toBeNull()
    expect(validateText(f('address'), '   ')).not.toBeNull()
  })
  it('help text names unit, period and bounds', () => {
    expect(helpText(f('ltv_pct'))).toBe('percent; 1 to 100, whole numbers.')
    expect(helpText(f('monthly_rent'))).toBe('US dollars per month; $0 to $1,000,000,000,000.')
  })
})
