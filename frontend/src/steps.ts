// Mirrors backend STEPS (backend/app/models/schemas/evaluations.py).
export const STEPS = ['property', 'income', 'expenses', 'financing', 'value_add', 'analysis', 'decision'] as const
export type Step = (typeof STEPS)[number]

export const STEP_LABELS: Record<Step, string> = {
  property: 'Property',
  income: 'Income',
  expenses: 'Expenses',
  financing: 'Financing',
  value_add: 'Value-add',
  analysis: 'Analysis',
  decision: 'Decision',
}

export const isStep = (value: unknown): value is Step => STEPS.includes(value as Step)

// Optional steps never gate Analysis or Decision and are not part of completion.
export const OPTIONAL_STEPS: readonly Step[] = ['value_add']
