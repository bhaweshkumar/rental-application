import { ref } from 'vue'
import { defineStore } from 'pinia'

import { ApiError, saveAnalysis } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'

export type AnalysisSaveState = 'idle' | 'saving' | 'saved' | 'failed' | 'conflict' | 'archived'

// Save analysis: flush pending edits, refuse while the save chain is unsettled, then POST.
// The operation id is reused on retry and regenerated only after success (REQ-DEC-09, REQ-DEC-14).
export const useAnalysisStore = defineStore('analysis', () => {
  const status = ref<AnalysisSaveState>('idle')
  const snapshotId = ref<string | null>(null)
  const message = ref('')
  let operationId: string | null = null

  async function save(): Promise<void> {
    const evaluation = useEvaluationStore()
    if (evaluation.id === null || status.value === 'saving') return
    status.value = 'saving'
    message.value = ''
    if (evaluation.status === 'dirty') await evaluation.flush()
    if (['dirty', 'saving', 'failed', 'conflict'].includes(evaluation.status)) {
      status.value = 'failed'
      message.value = 'Your latest changes are not saved yet. Fix the save first, then save the analysis.'
      return
    }
    operationId ??= crypto.randomUUID()
    try {
      const snapshot = await saveAnalysis(evaluation.id, evaluation.revision, operationId)
      snapshotId.value = snapshot.id
      operationId = null
      status.value = 'saved'
      message.value = 'Analysis saved.'
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError(0, 'UNKNOWN', 'Unexpected error.')
      if (err.code === 'REVISION_CONFLICT') {
        status.value = 'conflict'
        message.value = 'The evaluation changed in another window. Reload it, then save again.'
      } else if (err.code === 'EVALUATION_ARCHIVED') {
        status.value = 'archived'
        message.value = 'This evaluation is archived. It cannot be saved.'
      } else {
        status.value = 'failed'
        message.value = 'The analysis was not saved. Try again.'
      }
    }
  }

  return { status, snapshotId, message, save }
})
