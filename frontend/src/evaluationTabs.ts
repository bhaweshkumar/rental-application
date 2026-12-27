import { reactive } from 'vue'

export interface EvaluationTab {
  key: string
  label: string
  routeName: string
  /** Extra route params besides the evaluation id. */
  params?: Record<string, string>
}

// Later specs (Flip, Wholesale, STR) add entries here instead of editing the tab bar.
export const EVALUATION_TABS = reactive<EvaluationTab[]>([
  { key: 'steps', label: 'Steps', routeName: 'evaluation', params: { step: 'property' } },
  { key: 'history', label: 'History', routeName: 'evaluation-history' },
  { key: 'activity', label: 'Activity', routeName: 'evaluation-activity' },
])

export const registerEvaluationTab = (tab: EvaluationTab) => {
  if (!EVALUATION_TABS.some((t) => t.key === tab.key)) EVALUATION_TABS.push(tab)
}
