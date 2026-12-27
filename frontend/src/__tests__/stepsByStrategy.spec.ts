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
  it('falls back to ltr for a strategy without its own list yet', () => {
    expect(stepsFor('str')).toEqual(STEPS)
  })
  it('knows the flip and wholesale step keys and keeps unknown keys out', () => {
    expect(isStep('flip')).toBe(true)
    expect(isStep('wholesale')).toBe(true)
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
  it('keeps the LTR labels', () => {
    expect(stepLabel('ltr', 'financing')).toBe('Financing')
    expect(stepLabel('ltr', 'value_add')).toBe('Value-add')
  })
  it('value-add is optional for ltr and required for flip', () => {
    expect(isOptionalStep('ltr', 'value_add')).toBe(true)
    expect(isOptionalStep('flip', 'value_add')).toBe(false)
  })
})
