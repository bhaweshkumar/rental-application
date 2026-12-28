// Mirrors backend STEPS (backend/app/models/schemas/evaluations.py).
export const ALL_STEPS = ['property', 'income', 'expenses', 'financing', 'value_add', 'flip', 'wholesale', 'str', 'multifamily', 'analysis', 'decision'] as const
export type Step = (typeof ALL_STEPS)[number]

// The long-term rental list: the seven steps that existed before Flip.
export const STEPS = ['property', 'income', 'expenses', 'financing', 'value_add', 'analysis', 'decision'] as const

export const STEP_LABELS: Record<Step, string> = {
  property: 'Property',
  income: 'Income',
  expenses: 'Expenses',
  financing: 'Financing',
  value_add: 'Value-add',
  flip: 'Flip plan',
  wholesale: 'Wholesale plan',
  str: 'STR plan',
  multifamily: 'Unit mix',
  analysis: 'Analysis',
  decision: 'Decision',
}

export const isStep = (value: unknown): value is Step => ALL_STEPS.includes(value as Step)

// Optional steps never gate Analysis or Decision and are not part of completion.
// Value-add is optional for long-term rentals only; Flip holds rehab and ARV there (REQ-907).
export const OPTIONAL_STEPS: readonly Step[] = ['value_add']
export const isOptionalStep = (strategy: string, step: Step) => strategy !== 'flip' && OPTIONAL_STEPS.includes(step)

// Steps per strategy. Each strategy spec adds its own list; `ltr` is the default.
const STEPS_BY_STRATEGY: Record<string, readonly Step[]> = {
  ltr: STEPS,
  flip: ['property', 'financing', 'value_add', 'flip', 'analysis', 'decision'],
  wholesale: ['property', 'wholesale', 'analysis', 'decision'],
  str: ['property', 'financing', 'str', 'analysis', 'decision'],
  multifamily: ['property', 'financing', 'multifamily', 'analysis', 'decision'],
}
export const stepsFor = (strategy: string): readonly Step[] => STEPS_BY_STRATEGY[strategy] ?? STEPS

const LABEL_OVERRIDES: Record<string, Partial<Record<Step, string>>> = {
  flip: { financing: 'Purchase and loan', value_add: 'Rehab and ARV', flip: 'Flip plan' },
}
export const stepLabel = (strategy: string, step: Step): string => LABEL_OVERRIDES[strategy]?.[step] ?? STEP_LABELS[step]

export const STRATEGY_LABELS: Record<string, string> = {
  ltr: 'Long-term rental',
  flip: 'Flip',
  wholesale: 'Wholesale',
  str: 'Short-term rental',
  multifamily: 'Multifamily',
}
