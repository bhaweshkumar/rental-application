import { describe, expect, it } from 'vitest'

import { STEPS, stepsFor } from '@/steps'

describe('stepsFor', () => {
  it('returns the current seven steps for ltr', () => {
    expect(stepsFor('ltr')).toEqual(['property', 'income', 'expenses', 'financing', 'value_add', 'analysis', 'decision'])
    expect(stepsFor('ltr')).toEqual(STEPS)
  })
  it('falls back to ltr for a strategy without its own list yet', () => {
    expect(stepsFor('flip')).toEqual(STEPS)
  })
})
