// Field definitions for workspace steps 1-4. Bounds mirror backend/app/models/schemas/evaluations.py
// (asserted by src/__tests__/stepFields.spec.ts). Only fields in spec Appendix A are listed.
import type { Step } from './steps'

export const MONEY_MAX = 1e12
export const nextYear = () => new Date().getFullYear() + 1

export const ASSET_TYPES = ['Single-Family', 'Condo', 'Townhome', '2-Unit', '4-Unit', 'Commercial Multifamily'] as const
export const US_STATES = [
  'Alabama', 'Alaska', 'Arizona', 'Arkansas', 'California', 'Colorado', 'Connecticut', 'Delaware', 'Florida',
  'Georgia', 'Hawaii', 'Idaho', 'Illinois', 'Indiana', 'Iowa', 'Kansas', 'Kentucky', 'Louisiana', 'Maine',
  'Maryland', 'Massachusetts', 'Michigan', 'Minnesota', 'Mississippi', 'Missouri', 'Montana', 'Nebraska',
  'Nevada', 'New Hampshire', 'New Jersey', 'New Mexico', 'New York', 'North Carolina', 'North Dakota', 'Ohio',
  'Oklahoma', 'Oregon', 'Pennsylvania', 'Rhode Island', 'South Carolina', 'South Dakota', 'Tennessee', 'Texas',
  'Utah', 'Vermont', 'Virginia', 'Washington', 'West Virginia', 'Wisconsin', 'Wyoming',
] as const
export const FINANCING_MODES = ['LTV %', 'Down Payment $'] as const

export type Unit = 'usd' | 'pct' | 'years' | 'sqft' | 'year'
export interface FieldDef {
  group: string | null // null = top-level key of inputs
  key: string
  label: string
  kind: 'text' | 'number' | 'select'
  unit?: Unit
  period?: string // "per month", "per year"
  min?: number
  max?: () => number
  integer?: boolean
  maxLength?: number
  options?: readonly string[]
  clearable?: boolean // backend accepts an explicit null for this field
}

const money = (group: string | null, key: string, label: string, period?: string, clearable = false): FieldDef => ({
  group, key, label, kind: 'number', unit: 'usd', period, min: 0, max: () => MONEY_MAX, clearable,
})
const pct = (group: string, key: string, label: string, integer = false, min = 0): FieldDef => ({
  group, key, label, kind: 'number', unit: 'pct', min, max: () => 100, integer,
})

export const FIELDS: Record<Exclude<Step, 'analysis' | 'decision'>, FieldDef[]> = {
  property: [
    { group: 'property', key: 'address', label: 'Property address', kind: 'text', maxLength: 300 },
    { group: 'property', key: 'asset_type', label: 'Asset type', kind: 'select', options: ASSET_TYPES },
    { group: 'property', key: 'state', label: 'State', kind: 'select', options: US_STATES },
    { group: 'property', key: 'sq_ft', label: 'Square feet', kind: 'number', unit: 'sqft', min: 0, max: () => 10_000_000, integer: true },
    { group: 'property', key: 'year_built', label: 'Year built', kind: 'number', unit: 'year', min: 1800, max: nextYear, integer: true },
    money(null, 'purchase_price', 'Purchase price', undefined, true),
    money(null, 'rent_ready_repairs', 'Rent-ready repairs', 'one time', true),
  ],
  income: [
    money('income', 'monthly_rent', 'Monthly rent', 'per month'),
    money('income', 'monthly_other_income', 'Other monthly income', 'per month'),
    pct('income', 'vacancy_pct', 'Vacancy'),
  ],
  expenses: [
    money('expenses', 'annual_property_taxes', 'Property taxes', 'per year'),
    money('expenses', 'annual_insurance', 'Insurance', 'per year'),
    money('expenses', 'monthly_hoa', 'HOA dues', 'per month'),
    money('expenses', 'monthly_property_management', 'Property management', 'per month'),
    money('expenses', 'monthly_maintenance_reserve', 'Maintenance reserve', 'per month'),
    money('expenses', 'monthly_owner_paid_utilities', 'Owner-paid utilities', 'per month'),
    money('expenses', 'monthly_other_expenses', 'Other expenses', 'per month'),
  ],
  financing: [
    { group: 'financing', key: 'mode', label: 'Down payment entry', kind: 'select', options: FINANCING_MODES },
    pct('financing', 'ltv_pct', 'Loan-to-value (LTV)', true, 1),
    money('financing', 'down_payment', 'Down payment'),
    pct('financing', 'interest_rate_pct', 'Interest rate'),
    { group: 'financing', key: 'term_years', label: 'Loan term', kind: 'number', unit: 'years', min: 1, max: () => 100, integer: true },
    pct('financing', 'closing_costs_pct', 'Closing costs', true),
  ],
}

const nf = new Intl.NumberFormat('en-US')
const UNIT_TEXT: Record<Unit, string> = { usd: 'US dollars', pct: 'percent', years: 'years', sqft: 'square feet', year: 'four-digit year' }
const num = (f: FieldDef, n: number) => (f.unit === 'year' ? String(n) : nf.format(n))

export function helpText(f: FieldDef): string {
  if (f.kind === 'select') return ''
  if (f.kind === 'text') return `Up to ${f.maxLength} characters.`
  const [lo, hi] = [f.min!, f.max!()]
  const range = f.unit === 'usd' ? `$${num(f, lo)} to $${num(f, hi)}` : `${num(f, lo)} to ${num(f, hi)}`
  return `${UNIT_TEXT[f.unit!]}${f.period ? ` ${f.period}` : ''}; ${range}${f.integer ? ', whole numbers' : ''}.`
}

export function parseNumber(text: string): number | null {
  const t = text.replace(/[,\s$%]/g, '')
  return t === '' ? null : Number(t)
}

/** Error message for raw text, or null when acceptable. Empty number text is the caller's concern. */
export function validateText(f: FieldDef, text: string): string | null {
  if (f.kind === 'text') {
    const t = text.trim()
    if (!t) return 'Enter a value.'
    return t.length > f.maxLength! ? `Use at most ${f.maxLength} characters.` : null
  }
  const n = parseNumber(text)
  if (n === null) return null
  if (!Number.isFinite(n)) return 'Enter a number.'
  if (f.integer && !Number.isInteger(n)) return 'Enter a whole number.'
  if (n < f.min! || n > f.max!()) return `Enter a value from ${num(f, f.min!)} to ${num(f, f.max!())}.`
  return null
}
