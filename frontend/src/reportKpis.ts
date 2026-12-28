// Phase 14 D6: the report's KPI rows. Display only: values come from the saved backend payload (ADR-6).
import { formatCurrency, formatNumber, formatPercent, formatRatio } from '@/format'

export type KpiFormat = 'money' | 'percent' | 'ratio' | 'count' | 'bool' | 'text'
export interface Kpi { label: string; path: string; format: KpiFormat }

const m = (label: string, key: string, format: KpiFormat): Kpi => ({ label, path: `evaluation.metrics.${key}.value`, format })
const at = (strategy: string, label: string, key: string, format: KpiFormat): Kpi => ({ label, path: `${strategy}.${key}`, format })

export const KPI_REGISTRY: Record<string, readonly Kpi[]> = {
  ltr: [
    m('Net operating income (per year)', 'noi', 'money'), m('Effective gross income (per year)', 'effective_gross_income', 'money'),
    m('Monthly cash flow (per month)', 'monthly_cash_flow', 'money'), m('DSCR', 'dscr', 'ratio'),
    m('Cap rate', 'cap_rate', 'percent'), m('Cash on cash', 'cash_on_cash', 'percent'), m('Total cash required', 'total_cash_required', 'money'),
  ],
  flip: [
    at('flip', 'Net profit', 'net_profit', 'money'), at('flip', 'ROI', 'roi_pct', 'percent'),
    at('flip', 'Annualized ROI (per year)', 'annualized_roi_pct', 'percent'), at('flip', 'Max allowable offer', 'max_allowable_offer', 'money'),
    at('flip', 'Total cash needed', 'total_cash_needed', 'money'), at('flip', 'All-in cost', 'costs.all_in', 'money'),
    at('flip', 'Hold period (months)', 'hold_months', 'count'),
  ],
  wholesale: [
    at('wholesale', 'Net wholesale profit', 'net_wholesale_profit', 'money'), at('wholesale', 'End buyer max price', 'end_buyer_max_price', 'money'),
    at('wholesale', 'Max contract price', 'max_contract_price', 'money'), at('wholesale', 'End buyer price', 'end_buyer_price', 'money'),
    at('wholesale', 'Spread', 'spread', 'money'), at('wholesale', 'End buyer profit estimate', 'end_buyer_profit_estimate', 'money'),
    at('wholesale', 'Fee achievable', 'fee_achievable', 'bool'),
  ],
  str: [
    at('str', 'Revenue (per year)', 'revenue', 'money'), at('str', 'NOI (per year)', 'noi', 'money'),
    at('str', 'Annual cash flow (per year)', 'annual_cash_flow', 'money'), at('str', 'Monthly cash flow (per month)', 'monthly_cash_flow', 'money'),
    at('str', 'Total cash needed', 'total_cash_needed', 'money'), at('str', 'Cash on cash', 'cash_on_cash_pct', 'percent'),
    at('str', 'Cap rate', 'cap_rate_pct', 'percent'), at('str', 'DSCR', 'dscr', 'ratio'),
    at('str', 'Break-even occupancy', 'break_even_occupancy_pct', 'percent'), at('str', 'Nights booked (per year)', 'nights_booked', 'count'),
  ],
}

export const NOT_PROVIDED = 'Not provided'

/** Reads a dotted path; a missing key reads as null. */
export function readPath(obj: unknown, path: string): unknown {
  let cur: unknown = obj
  for (const key of path.split('.')) {
    if (cur === null || typeof cur !== 'object') return null
    cur = (cur as Record<string, unknown>)[key]
  }
  return cur ?? null
}

/** Null is "Not provided"; an explicit 0 is formatted like any number. */
export function formatKpi(value: unknown, format: KpiFormat): string {
  if (value === null || value === undefined) return NOT_PROVIDED
  const out =
    format === 'money' ? formatCurrency(value as number)
    : format === 'percent' ? formatPercent(value as number)
    : format === 'ratio' ? formatRatio(value as number)
    : format === 'count' ? formatNumber(value as number)
    : format === 'bool' ? (typeof value === 'boolean' ? (value ? 'Yes' : 'No') : null)
    : String(value)
  return out ?? NOT_PROVIDED
}

export const kpiRows = (strategy: string, results: unknown) =>
  (KPI_REGISTRY[strategy] ?? []).map((k) => ({ label: k.label, value: formatKpi(readPath(results, k.path), k.format) }))
