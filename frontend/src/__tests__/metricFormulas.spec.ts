import { describe, expect, it } from 'vitest'

import { METRIC_FORMULAS } from '@/metricFormulas'

// Strings are checked by hand against financing_service.py and verdict_service.py; these pin them.
describe('metric formulas', () => {
  it('financing formulas cover both entry modes and the cash case', () => {
    expect(METRIC_FORMULAS.loan_amount).toContain('loan-to-value: purchase price times that percent divided by 100')
    expect(METRIC_FORMULAS.loan_amount).toContain('purchase price minus the down payment')
    expect(METRIC_FORMULAS.down_payment).toContain('The amount you entered')
    expect(METRIC_FORMULAS.down_payment).toContain('full purchase price for cash')
    expect(METRIC_FORMULAS.closing_costs).toBe('Purchase price times the closing cost percent divided by 100, in dollars, one time.')
    expect(METRIC_FORMULAS.monthly_payment).toContain('0% rate')
    expect(METRIC_FORMULAS.annual_debt_service).toBe('Monthly loan payment times 12, in dollars per year. 0 for cash purchases.')
    expect(METRIC_FORMULAS.monthly_cash_flow).toBe('NOI minus annual debt service, divided by 12, in dollars per month.')
  })
})
