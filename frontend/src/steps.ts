// Mirrors backend STEPS (backend/app/models/schemas/evaluations.py).
export const STEPS = ['property', 'income', 'expenses', 'financing', 'analysis', 'decision'] as const
export type Step = (typeof STEPS)[number]

export const STEP_LABELS: Record<Step, string> = {
  property: 'Property',
  income: 'Income',
  expenses: 'Expenses',
  financing: 'Financing',
  analysis: 'Analysis',
  decision: 'Decision',
}

export const isStep = (value: unknown): value is Step => STEPS.includes(value as Step)
