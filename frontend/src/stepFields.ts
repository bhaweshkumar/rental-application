// Field definitions for workspace steps 1-4. Bounds mirror backend/app/models/schemas/evaluations.py
// (asserted by src/__tests__/stepFields.spec.ts). Only fields in spec Appendix A are listed.
import { formatNumber } from './format'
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
export const MARKET_PHASES = ['Recovery', 'Expansion', 'Hyper-Supply', 'Recession'] as const
export const FINANCING_MODES = ['LTV %', 'Down Payment $'] as const

export type Unit = 'usd' | 'pct' | 'years' | 'months' | 'sqft' | 'year' | 'units' | 'nights' | 'ratio'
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
  suggestedText?: string // overrides the default suggestion wording
  arvCompsLink?: boolean // Phase 17: shows the comps link and accepted-comps label (REQ-1805)
  suggested?: number // domain default shown as a suggestion; never sent until the user confirms it
}

const money = (group: string | null, key: string, label: string, period?: string, clearable = false): FieldDef => ({
  group, key, label, kind: 'number', unit: 'usd', period, min: 0, max: () => MONEY_MAX, clearable,
})
const pct = (group: string, key: string, label: string, integer = false, min = 0): FieldDef => ({
  group, key, label, kind: 'number', unit: 'pct', min, max: () => 100, integer,
})

// Phase 28 financing extras: blank means not set (sent as null), a typed 0 is a real value. Bounds mirror FinancingInputs.
const extra = (key: string, label: string, max: number, unit: Unit = 'pct', period?: string): FieldDef =>
  ({ group: 'financing', key, label, kind: 'number', unit, period, min: 0, max: () => max, clearable: true })
export const FINANCING_EXTRAS: FieldDef[] = [
  extra('pmi_rate_pct', 'Mortgage insurance (PMI) rate', 5, 'pct', 'per year; applies above 80% LTV'),
  extra('points_pct', 'Loan points', 5, 'pct', 'of the loan, paid at closing'),
  extra('heloc_amount', 'HELOC amount', MONEY_MAX, 'usd', 'drawn at purchase'),
  extra('heloc_rate_pct', 'HELOC interest rate', 25),
  extra('capex_reserve_pct', 'CapEx reserve', 30, 'pct', 'of effective gross income'),
]

export const FLIP_LOAN_MODES = ['LTV %', 'Loan amount $'] as const

export const FIELDS: Record<Exclude<Step, 'analysis' | 'decision'>, FieldDef[]> = {
  property: [
    { group: 'property', key: 'address', label: 'Property address', kind: 'text', maxLength: 300 },
    { group: 'property', key: 'asset_type', label: 'Asset type', kind: 'select', options: ASSET_TYPES },
    { group: 'property', key: 'state', label: 'State', kind: 'select', options: US_STATES },
    { group: 'property', key: 'market_phase', label: 'Market phase', kind: 'select', options: MARKET_PHASES },
    { group: 'property', key: 'sq_ft', label: 'Square feet', kind: 'number', unit: 'sqft', min: 0, max: () => 10_000_000, integer: true },
    { group: 'property', key: 'year_built', label: 'Year built', kind: 'number', unit: 'year', min: 1800, max: nextYear, integer: true },
    { group: 'property', key: 'unit_count', label: 'Unit count (optional)', kind: 'number', min: 1, max: () => 10_000, integer: true, unit: 'units' },
    money(null, 'purchase_price', 'Purchase price', undefined, true),
    money(null, 'rent_ready_repairs', 'Rent-ready repairs', 'one time', true),
  ],
  income: [
    money('income', 'monthly_rent', 'Monthly rent', 'per month'),
    money('income', 'monthly_other_income', 'Other monthly income', 'per month'),
    pct('income', 'vacancy_pct', 'Vacancy'),
  ],
  expenses: [
    money('expenses', 'total_amount', 'Total operating expenses', undefined, false),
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
    { ...pct('financing', 'interest_rate_pct', 'Interest rate'), suggested: 7.5 },
    { group: 'financing', key: 'term_years', label: 'Loan term', kind: 'number', unit: 'years', min: 1, max: () => 100, integer: true, suggested: 30 },
    { ...pct('financing', 'closing_costs_pct', 'Closing costs', true), suggested: 3 },
  ],
  value_add: [
    { group: 'value_add', key: 'rehab_rate_per_sqft', label: 'Rehab rate per square foot', kind: 'number', unit: 'usd', period: 'per sq ft', min: 0, max: () => MONEY_MAX, clearable: true },
    { ...pct('value_add', 'contingency_pct', 'Contingency'), suggested: 15, clearable: true },
    { ...money('value_add', 'arv', 'After-repair value (ARV)', undefined, true), arvCompsLink: true },
    { ...pct('value_add', 'refinance_ltv_pct', 'Refinance loan-to-value (LTV)'), clearable: true },
  ],
  // Phase 8 Flip plan (REQ-902). Hard-money loan fields show only for a financed purchase.
  flip: [
    { group: 'flip', key: 'hold_months', label: 'Hold period', kind: 'number', unit: 'months', min: 1, max: () => 60, integer: true, clearable: true },
    money('flip', 'monthly_holding_costs', 'Holding costs', 'per month', true),
    { ...pct('flip', 'selling_costs_pct', 'Selling costs (percent of ARV)'), clearable: true },
    { group: 'flip', key: 'loan_mode', label: 'Hard-money loan entry', kind: 'select', options: FLIP_LOAN_MODES, clearable: true },
    { ...pct('flip', 'loan_ltv_pct', 'Hard-money loan-to-value (LTV)', false, 1), clearable: true },
    money('flip', 'loan_amount', 'Hard-money loan amount', undefined, true),
    { ...pct('flip', 'loan_rate_pct', 'Hard-money interest rate'), clearable: true },
    { ...pct('flip', 'points_pct', 'Points (percent of loan)'), clearable: true },
  ],
  // Phase 9 Wholesale plan (REQ-1008). ARV is the shared value_add.arv, so it round-trips with Flip.
  wholesale: [
    { ...money('value_add', 'arv', 'After-repair value (ARV)', undefined, true), arvCompsLink: true },
    money('wholesale', 'repair_estimate', 'Repair estimate', undefined, true),
    money('wholesale', 'assignment_fee', 'Assignment fee', undefined, true),
    money('wholesale', 'marketing_cost', 'Marketing cost', undefined, true),
    money('wholesale', 'closing_costs', 'Closing costs', undefined, true),
  ],
  // Phase 11 STR plan (REQ-1208). The two 12-month tables are rendered by StrPlanStep, not listed here.
  str: [
    money('str', 'adr', 'Average daily rate (ADR)', 'per night', true),
    { ...pct('str', 'occupancy_pct', 'Occupancy'), clearable: true },
    { group: 'str', key: 'avg_stay_nights', label: 'Average stay', kind: 'number', unit: 'nights', min: 0.5, max: () => 365, clearable: true },
    money('str', 'cleaning_cost_per_turn', 'Cleaning cost (your net cost)', 'per turnover', true),
    { ...pct('str', 'platform_fee_pct', 'Platform fee (percent of revenue)'), clearable: true },
    { ...pct('str', 'management_pct', 'Management (percent of revenue)'), clearable: true },
    { ...pct('str', 'str_tax_pct', 'STR tax (percent of revenue, assumption)'), clearable: true },
    money('str', 'monthly_supplies', 'Supplies', 'per month', true),
    money('str', 'monthly_utilities', 'Utilities', 'per month', true),
    money('str', 'monthly_insurance', 'Insurance', 'per month', true),
    money('str', 'monthly_property_taxes', 'Property taxes', 'per month', true),
    money('str', 'monthly_hoa', 'HOA dues', 'per month', true),
    money('str', 'monthly_software', 'Software and subscriptions', 'per month', true),
    money('str', 'monthly_other_fixed', 'Other fixed costs', 'per month', true),
    money('str', 'furnishing_cost', 'Furnishing and setup', 'one time', true),
  ],
  // Phase 18 Multifamily (REQ-1908). The unit-mix table and the expense method choice are rendered by UnitMixStep.
  multifamily: [
    money('multifamily', 'other_monthly_income', 'Other monthly income (laundry, parking)', 'per month', true),
    { ...pct('multifamily', 'vacancy_pct', 'Flat vacancy (used for unit types without their own)'), clearable: true },
    { ...pct('multifamily', 'expense_ratio_pct', 'Expense ratio (percent of effective gross income)'), clearable: true },
    money('multifamily', 'monthly_operating_expenses', 'Total operating expenses', 'per month', true),
  ],
}

// Phase 8 Flip criteria (REQ-905). The defaults are labeled assumptions; they are never sent until the user confirms them.
const crit = (f: FieldDef, n: number, text: string, req = 'REQ-905'): FieldDef => ({ ...f, clearable: true, suggested: n, suggestedText: `Default (assumption, ${req}): ${text}` })
export const FLIP_CRITERIA_FIELDS: FieldDef[] = [
  crit({ ...pct('flip_criteria', 'mao_pct', 'Maximum allowable offer rule (percent of ARV)', false, 1) }, 70, '70% of ARV minus rehab'),
  crit(money('flip_criteria', 'min_net_profit', 'Minimum net profit'), 25000, '$25,000'),
  crit({ ...pct('flip_criteria', 'min_roi_pct', 'Minimum ROI', false, -100), max: () => 100_000 }, 15, '15%'),
]

// Phase 9 Wholesale criteria (REQ-1005). The defaults are labeled assumptions; they are never sent until the user confirms them.
export const WHOLESALE_CRITERIA_FIELDS: FieldDef[] = [
  crit(pct('wholesale_criteria', 'investor_target_pct', 'End-buyer target (percent of ARV)', false, 1), 70, '70% of ARV minus repairs', 'REQ-1005'),
  crit(money('wholesale_criteria', 'min_net_profit', 'Minimum net wholesale profit'), 10000, '$10,000', 'REQ-1005'),
]

// Phase 11 STR criteria (REQ-1205). The defaults match the LTR targets and are labeled assumptions; never sent until the user confirms them.
export const STR_CRITERIA_FIELDS: FieldDef[] = [
  crit(money('str_criteria', 'monthly_cash_flow_target', 'Monthly cash flow target', 'per month'), 300, '$300 per month', 'REQ-1205'),
  crit({ group: 'str_criteria', key: 'dscr_target', label: 'DSCR target', kind: 'number', unit: 'ratio', min: 0, max: () => 100 }, 1.2, '1.20 (financed purchases only)', 'REQ-1205'),
]

// Phase 18 Multifamily criteria (REQ-1905). The defaults match the LTR targets and are labeled assumptions; never sent until the user confirms them.
export const MULTIFAMILY_CRITERIA_FIELDS: FieldDef[] = [
  crit(money('multifamily_criteria', 'monthly_cash_flow_target', 'Monthly cash flow target (whole property)', 'per month'), 300, '$300 per month', 'REQ-1905'),
  crit({ group: 'multifamily_criteria', key: 'dscr_target', label: 'DSCR target', kind: 'number', unit: 'ratio', min: 0, max: () => 100 }, 1.2, '1.20 (financed purchases only)', 'REQ-1905'),
]

// Phase 3 projection inputs (spec A1 REQ-006). Defaults are suggestions only; never sent until the user confirms.
// Exit cap rate must be > 0; 0.01 is the smallest value the form accepts (the API accepts any value above 0).
const proj = (key: string, label: string, suggested: number, f: Partial<FieldDef> = {}): FieldDef =>
  ({ ...pct('projection', key, label), suggested, clearable: true, ...f })
export const PROJECTION_FIELDS: FieldDef[] = [
  proj('holding_period_years', 'Holding period', 5, { unit: 'years', min: 1, max: () => 30, integer: true }),
  proj('rent_growth_pct', 'Annual rent growth', 3),
  proj('expense_growth_pct', 'Annual expense growth', 2),
  proj('discount_rate_pct', 'Discount rate', 5),
  proj('exit_cap_rate_pct', 'Exit cap rate', 5, { min: 0.01 }),
]

// Phase 3 refinance and depreciation inputs (spec A1 REQ-006). No defaults except the cost segregation suggestions,
// which the backend never applies; closing costs and land percentage stay unknown until entered (explicit 0 is allowed).
const clr = (key: string, label: string, group: string, f: Partial<FieldDef> = {}): FieldDef => ({ ...pct(group, key, label), clearable: true, ...f })
export const REFINANCE_FIELDS: FieldDef[] = [
  clr('refinance_interest_rate_pct', 'Refinance interest rate', 'refinance'),
  clr('stabilization_months', 'Stabilization period', 'refinance', { unit: 'months', min: 0, max: () => 120, integer: true }),
  money('refinance', 'closing_costs', 'Refinance closing costs', undefined, true),
]
export const DEPRECIATION_FIELDS: FieldDef[] = [
  clr('land_value_pct', 'Land share of purchase price', 'depreciation'),
  clr('cost_seg_5_year_pct', 'Cost segregation: 5-year share', 'depreciation', { suggested: 15 }),
  clr('cost_seg_15_year_pct', 'Cost segregation: 15-year share', 'depreciation', { suggested: 10 }),
]

// Phase 3 Profit First TAPs (spec A1 REQ-008): whole percentages; defaults 5/15/10/70 are suggestions until saved.
const tap = (key: string, label: string, suggested: number): FieldDef =>
  ({ ...pct('profit_first', key, label, true), suggested, clearable: true })
export const PROFIT_FIRST_FIELDS: FieldDef[] = [
  tap('profit_tap_pct', 'Profit TAP', 5),
  tap('owners_pay_tap_pct', "Owner's pay TAP", 15),
  tap('tax_tap_pct', 'Tax TAP', 10),
  tap('opex_tap_pct', 'Operating expenses TAP', 70),
]

export const REHAB_LEVELS = ['None', 'Light', 'Medium', 'Heavy'] as const
// Suggested rehab rates in USD per sq ft; never saved until the user confirms.
export const REHAB_PRESETS: Record<(typeof REHAB_LEVELS)[number], number> = { None: 0, Light: 20, Medium: 37.5, Heavy: 65 }

// Labels for server-reported missing-field names that have no input of their own (engine names, spec FR-01 to FR-04).
export const MISSING_LABELS: Record<string, string> = {
  purchase_mode: 'Cash or financed',
  interest_rate_pct: 'Interest rate',
  annual_interest_rate_pct: 'Interest rate',
  term_years: 'Loan term',
  closing_costs: 'Closing costs',
  closing_costs_pct: 'Closing costs',
  expense_mode: 'Expense method',
  expense_items: 'Itemized expenses',
  monthly_expenses: 'Monthly total expenses',
  annual_expenses: 'Annual total expenses',
  total_amount: 'Total operating expenses',
  sq_ft: 'Square feet',
  rehab_level: 'Rehab level',
  rehab_rate_per_sqft: 'Rehab rate per square foot',
  contingency_pct: 'Contingency',
  arv: 'After-repair value (ARV)',
  refinance_ltv_pct: 'Refinance loan-to-value (LTV)',
  hold_months: 'Hold period',
  monthly_holding_costs: 'Holding costs',
  selling_costs_pct: 'Selling costs',
  loan_mode: 'Hard-money loan entry',
  loan_ltv_pct: 'Hard-money loan-to-value (LTV)',
  loan_amount: 'Loan amount',
  loan_rate_pct: 'Hard-money interest rate',
  points_pct: 'Points',
  repair_estimate: 'Repair estimate',
  assignment_fee: 'Assignment fee',
  marketing_cost: 'Marketing cost',
  adr: 'Average daily rate (ADR)',
  occupancy_pct: 'Occupancy',
  avg_stay_nights: 'Average stay',
  cleaning_cost_per_turn: 'Cleaning cost per turnover',
  platform_fee_pct: 'Platform fee',
  management_pct: 'Management',
  str_tax_pct: 'STR tax',
  monthly_supplies: 'Supplies',
  monthly_utilities: 'Utilities',
  monthly_insurance: 'Insurance',
  monthly_property_taxes: 'Property taxes',
  monthly_software: 'Software and subscriptions',
  monthly_other_fixed: 'Other fixed costs',
  furnishing_cost: 'Furnishing and setup',
  units: 'Unit mix',
  other_monthly_income: 'Other monthly income',
  expense_method: 'Expense method',
  expense_ratio_pct: 'Expense ratio',
  monthly_operating_expenses: 'Total operating expenses',
}

/** Label for a server missing-field name; `loan_amount` is the hard-money loan on Flip only. */
export const missingLabel = (strategy: string, k: string, fallback?: string) => {
  const row = /^units\[(\d+)\]\.(count|monthly_rent)$/.exec(k) // Multifamily row fields (REQ-1903)
  if (row) return `Unit type ${Number(row[1]) + 1} ${row[2] === 'count' ? 'count' : 'rent'}`
  return strategy === 'flip' && k === 'loan_amount' ? 'Hard-money loan amount' : (MISSING_LABELS[k] ?? fallback ?? k.replace(/_/g, ' '))
}

const UNIT_TEXT: Record<Unit, string> = { usd: 'US dollars', pct: 'percent', years: 'years', months: 'months', sqft: 'square feet', year: 'four-digit year', units: 'whole units', nights: 'nights', ratio: 'ratio' }
const num = (f: FieldDef, n: number) => (f.unit === 'year' ? String(n) : (formatNumber(n) ?? ''))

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
