import { describe, expect, it } from 'vitest'

import { formatKpi, KPI_REGISTRY, kpiRows, readPath } from '@/reportKpis'

// Sample results per strategy, shaped like the saved payload (Phase 14 field map).
const metric = (value: number | null) => ({ state: 'available', value })
export const SAMPLE_RESULTS: Record<string, Record<string, unknown>> = {
  ltr: { evaluation: { metrics: { noi: metric(18000), effective_gross_income: metric(30000), monthly_cash_flow: metric(0), dscr: metric(1.25), cap_rate: metric(12.5), cash_on_cash: metric(null), total_cash_required: metric(55000) } } },
  flip: { flip: { net_profit: 40000, roi_pct: 12.5, annualized_roi_pct: 25, max_allowable_offer: 180000, total_cash_needed: 90000, costs: { all_in: 250000 }, hold_months: 6 } },
  wholesale: { wholesale: { net_wholesale_profit: 9000, end_buyer_max_price: 1, max_contract_price: 2, end_buyer_price: 3, spread: 4, end_buyer_profit_estimate: 5, fee_achievable: true } },
  str: { str: { revenue: 1, noi: 2, annual_cash_flow: 3, monthly_cash_flow: 4, total_cash_needed: 5, cash_on_cash_pct: 6, cap_rate_pct: 7, dscr: 1.1, break_even_occupancy_pct: 50, nights_booked: 200 } },
}

describe('report KPI registry (D6)', () => {
  it.each(Object.keys(KPI_REGISTRY))('%s: every registered path exists in the sample payload', (strategy) => {
    for (const k of KPI_REGISTRY[strategy]!) {
      expect(readPath(SAMPLE_RESULTS[strategy], k.path), `${strategy} ${k.path}`).not.toBeUndefined()
    }
  })

  it('formats each kind', () => {
    expect(formatKpi(18000, 'money')).toBe('$18,000.00')
    expect(formatKpi(1.25, 'ratio')).toBe('1.25x')
    expect(formatKpi(6, 'count')).toBe('6')
    expect(formatKpi(true, 'bool')).toBe('Yes')
    expect(formatKpi(false, 'bool')).toBe('No')
  })

  it('percent keeps the backend scale', () => {
    expect(formatKpi(12.5, 'percent')).toBe('12.50%')
  })

  it('null is Not provided and an explicit 0 stays 0', () => {
    const rows = Object.fromEntries(kpiRows('ltr', SAMPLE_RESULTS.ltr).map((r) => [r.label, r.value]))
    expect(rows['Cash on cash']).toBe('Not provided')
    expect(rows['Monthly cash flow (per month)']).toBe('$0.00')
    expect(formatKpi(0, 'count')).toBe('0')
    expect(formatKpi(undefined, 'money')).toBe('Not provided')
  })

  it('a strategy with no registered KPIs gives no rows', () => {
    expect(kpiRows('multifamily', {})).toEqual([])
  })
})
