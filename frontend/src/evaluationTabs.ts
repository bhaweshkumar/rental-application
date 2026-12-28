import { reactive } from 'vue'

export interface EvaluationTab {
  key: string
  label: string
  routeName: string
  /** Extra route params besides the evaluation id. */
  params?: Record<string, string>
  /** Show the tab only for these strategies; absent means every strategy. */
  strategies?: string[]
}

// Later specs (Flip, Wholesale, STR) add entries here instead of editing the tab bar.
export const EVALUATION_TABS = reactive<EvaluationTab[]>([
  { key: 'steps', label: 'Steps', routeName: 'deal-step', params: { step: 'property' } },
  { key: 'history', label: 'History', routeName: 'deal-history' },
  { key: 'activity', label: 'Activity', routeName: 'deal-activity' },
  { key: 'actuals', label: 'Actuals', routeName: 'deal-actuals' },
])

export const registerEvaluationTab = (tab: EvaluationTab) => {
  if (!EVALUATION_TABS.some((t) => t.key === tab.key)) EVALUATION_TABS.push(tab)
}
