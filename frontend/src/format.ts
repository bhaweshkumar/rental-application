// Display formatting only. All money math happens in the backend (ADR-6).
const fmt = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

type Num = number | null | undefined

function fixed(n: Num, wrap: (s: string) => string): string | null {
  if (typeof n !== 'number' || !Number.isFinite(n)) return null
  const s = fmt.format(Math.abs(n))
  // A value that rounds to zero is shown unsigned.
  return (n < 0 && Number(s.replace(/,/g, '')) !== 0 ? '-' : '') + wrap(s)
}

export const formatCurrency = (n: Num) => fixed(n, (s) => `$${s}`)
/** Input is already in percent units (9.768 means 9.77%). */
export const formatPercent = (n: Num) => fixed(n, (s) => `${s}%`)
export const formatRatio = (n: Num) => fixed(n, (s) => `${s}x`)

const whole = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 })
const plain = new Intl.NumberFormat('en-US')
const finite = (n: Num): n is number => typeof n === 'number' && Number.isFinite(n)
export const formatCurrencyWhole = (n: Num) => (finite(n) ? whole.format(n) : null)
export const formatNumber = (n: Num) => (finite(n) ? plain.format(n) : null)

// Assessment labels (Q-3): API values stay lowercase; display text comes from this one map.
export const ASSESSMENT_LABELS: Record<string, string> = {
  pass: 'Meets criteria',
  fail: 'Fails criteria',
  investigate: 'Needs review',
  // Flip verdicts (Phase 8, REQ-905)
  incomplete: 'Incomplete',
  misses_criteria: 'Misses criteria',
  near: 'Near criteria',
  meets_criteria: 'Meets criteria',
}
export const DECISION_LABELS: Record<string, string> = {
  pursue: 'Pursue',
  pass: 'Pass',
  investigate_further: 'Investigate further',
}
export const WARNING_LABELS: Record<string, string> = {
  RENT_ZERO: 'Monthly rent is 0',
  VACANCY_ZERO: 'Vacancy is 0%',
  REPAIRS_ZERO: 'Rent-ready repairs are 0',
  REQUIRED_EXPENSE_ZERO: 'A required expense is 0',
  OPTIONAL_EXPENSES_ZERO: 'HOA, utilities, and other expenses are all 0',
  FLIP_REHAB_ZERO: 'Rehab cost is 0',
  FLIP_HOLDING_COSTS_ZERO: 'Monthly holding costs are 0',
  FLIP_SELLING_COSTS_ZERO: 'Selling costs are 0%',
  WHOLESALE_REPAIRS_ZERO: 'Repair estimate is 0',
  WHOLESALE_COSTS_ZERO: 'Marketing or closing costs are 0',
  STR_REVENUE_ZERO: 'Average daily rate or occupancy is 0',
  STR_COSTS_ZERO: 'Platform fee, management, cleaning, supplies or utilities are 0',
  MF_RENT_ZERO: 'Monthly rent is 0 for a unit type',
  MF_VACANCY_ZERO: 'Vacancy is 0%',
  MF_EXPENSES_ZERO: 'Operating expenses are 0',
  MF_VACANCY_HIGH: 'Vacancy is above 30%',
}
export const assessmentLabel = (status: string | null | undefined) =>
  (status && ASSESSMENT_LABELS[status]) || 'Not available yet'
export const formatTimestamp = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : ''

// Pipeline labels (A1 D-A1-3): API values stay snake_case; display text comes from this one map.
export const STATUS_LABELS: Record<string, string> = {
  analysis: 'Analysis',
  under_contract: 'Under Contract',
  closed: 'Closed',
  rejected: 'Rejected',
}
export const statusLabel = (s: string | null | undefined) => STATUS_LABELS[s ?? 'analysis'] ?? 'Analysis'

// Chip tone for a verdict status; the label text always accompanies the color.
export const verdictTone = (status: string | null | undefined) =>
  status === 'pass' || status === 'meets_criteria' ? 'success' : status === 'fail' || status === 'misses_criteria' ? 'danger' : status ? 'warning' : 'neutral'
