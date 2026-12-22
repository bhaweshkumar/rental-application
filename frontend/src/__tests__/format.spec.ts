import { describe, expect, it } from 'vitest'

import { formatCurrency, formatPercent, formatRatio } from '@/format'

describe('format', () => {
  it('currency: zero, negative, rounding, large, null', () => {
    expect(formatCurrency(0)).toBe('$0.00')
    expect(formatCurrency(-630.046)).toBe('-$630.05')
    expect(formatCurrency(-0.001)).toBe('$0.00')
    expect(formatCurrency(630.0462572312266)).toBe('$630.05')
    expect(formatCurrency(1e12)).toBe('$1,000,000,000,000.00')
    expect(formatCurrency(19536)).toBe('$19,536.00')
    expect(formatCurrency(null)).toBeNull()
    expect(formatCurrency(undefined)).toBeNull()
    expect(formatCurrency(Number.NaN)).toBeNull()
  })
  it('percent: value is already in percent units', () => {
    expect(formatPercent(9.768)).toBe('9.77%')
    expect(formatPercent(0)).toBe('0.00%')
    expect(formatPercent(-2.5)).toBe('-2.50%')
    expect(formatPercent(-0.004)).toBe('0.00%')
    expect(formatPercent(1234.5)).toBe('1,234.50%')
    expect(formatPercent(null)).toBeNull()
  })
  it('ratio uses x suffix', () => {
    expect(formatRatio(1.631338137460354)).toBe('1.63x')
    expect(formatRatio(0)).toBe('0.00x')
    expect(formatRatio(-0.5)).toBe('-0.50x')
    expect(formatRatio(1e6)).toBe('1,000,000.00x')
    expect(formatRatio(null)).toBeNull()
  })
})
