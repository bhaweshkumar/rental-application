import { ref, watch, type Ref } from 'vue'

import { getEvaluation } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'

interface Label { id: string; name: string; strategy: string }
const fetched = ref<Label | null>(null)

// Name and strategy for the header and crumb: the loaded store wins, else the read-only fetch.
export function dealLabel(id: string, store: ReturnType<typeof useEvaluationStore>): Label | null {
  if (store.id === id && store.name) return { id, name: store.name, strategy: store.strategy }
  return fetched.value?.id === id ? fetched.value : null
}

// Read-only: never touches the evaluation store (autosave and revision state). Failures keep the "Deal" fallback.
export function useDealLabelFetch(routeId: Ref<string | null>) {
  const store = useEvaluationStore()
  watch(
    routeId,
    async (id) => {
      if (!id || (store.id === id && store.name) || fetched.value?.id === id) return
      try {
        const d = await getEvaluation(id)
        if (routeId.value === id) fetched.value = { id, name: d.name, strategy: d.strategy ?? 'ltr' }
      } catch {
        // Keep the "Deal" fallback.
      }
    },
    { immediate: true },
  )
}
export const resetDealLabel = () => (fetched.value = null)
