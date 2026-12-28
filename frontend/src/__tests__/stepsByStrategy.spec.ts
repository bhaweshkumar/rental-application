import { describe, expect, it } from 'vitest'

import { isOptionalStep, isStep, STEPS, stepLabel, stepsFor } from '@/steps'

describe('stepsFor', () => {
  it('returns the current seven steps for ltr', () => {
    expect(stepsFor('ltr')).toEqual(['property', 'income', 'expenses', 'financing', 'value_add', 'analysis', 'decision'])
    expect(stepsFor('ltr')).toEqual(STEPS)
  })
  it('returns the Flip list: no income or expenses, with the flip step (REQ-907)', () => {
    expect(stepsFor('flip')).toEqual(['property', 'financing', 'value_add', 'flip', 'analysis', 'decision'])
  })
  it('returns the Wholesale list: property, wholesale plan, analysis, decision (REQ-1007)', () => {
    expect(stepsFor('wholesale')).toEqual(['property', 'wholesale', 'analysis', 'decision'])
  })
  it('returns the STR list: property, financing, STR plan, analysis, decision (REQ-1207)', () => {
    expect(stepsFor('str')).toEqual(['property', 'financing', 'str', 'analysis', 'decision'])
  })
  it('returns the Multifamily list with the Unit mix label (REQ-1907)', () => {
    expect(stepsFor('multifamily')).toEqual(['property', 'financing', 'multifamily', 'analysis', 'decision'])
    expect(stepsFor('multifamily').map((s) => stepLabel('multifamily', s))).toEqual(['Property', 'Financing', 'Unit mix', 'Analysis', 'Decision'])
    expect(isStep('multifamily')).toBe(true)
  })
  it('falls back to ltr for a strategy without its own list', () => {
    expect(stepsFor('unknown')).toEqual(STEPS)
  })
  it('knows the flip, wholesale and str step keys and keeps unknown keys out', () => {
    expect(isStep('flip')).toBe(true)
    expect(isStep('wholesale')).toBe(true)
    expect(isStep('str')).toBe(true)
    expect(isStep('nope')).toBe(false)
  })
})

describe('step labels per strategy', () => {
  it('uses the Flip labels', () => {
    expect(stepsFor('flip').map((s) => stepLabel('flip', s))).toEqual([
      'Property', 'Purchase and loan', 'Rehab and ARV', 'Flip plan', 'Analysis', 'Decision',
    ])
  })
  it('uses the Wholesale labels', () => {
    expect(stepsFor('wholesale').map((s) => stepLabel('wholesale', s))).toEqual(['Property', 'Wholesale plan', 'Analysis', 'Decision'])
  })
  it('uses the STR labels', () => {
    expect(stepsFor('str').map((s) => stepLabel('str', s))).toEqual(['Property', 'Financing', 'STR plan', 'Analysis', 'Decision'])
  })
  it('keeps the LTR labels', () => {
    expect(stepLabel('ltr', 'financing')).toBe('Financing')
    expect(stepLabel('ltr', 'value_add')).toBe('Value-add')
  })
  it('value-add is optional for ltr and required for flip', () => {
    expect(isOptionalStep('ltr', 'value_add')).toBe(true)
    expect(isOptionalStep('flip', 'value_add')).toBe(false)
  })
})
