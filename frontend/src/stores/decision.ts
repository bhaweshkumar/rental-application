import { ref } from 'vue'
import { defineStore } from 'pinia'

import {
  ApiError,
  getDecisionReadiness,
  recordDecision,
  type DecisionReadiness,
  type DecisionSummary,
} from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'

export type DecisionType = DecisionSummary['decision_type']
export type DecisionPhase = 'idle' | 'saving' | 'recorded' | 'blocked' | 'conflict' | 'archived' | 'failed'
export const NOTES_MAX = 2000

export const useDecisionStore = defineStore('decision', () => {
  const readiness = ref<DecisionReadiness | null>(null)
  const loadError = ref('')
  const notes = ref('')
  const acknowledged = ref<string[]>([])
  const phase = ref<DecisionPhase>('idle')
  const message = ref('')
  const recorded = ref<DecisionSummary | null>(null)
  let operationId: string | null = null

  async function load(id: string) {
    loadError.value = ''
    try {
      readiness.value = await getDecisionReadiness(id)
    } catch (e) {
      loadError.value = e instanceof ApiError ? e.message : 'Could not load decision readiness.'
    }
  }

  // Pursue and pass need no missing fields and every current warning acknowledged (REQ-DEC-03).
  function blockedReason(type: DecisionType): string | null {
    if (type === 'investigate_further' || !readiness.value) return null
    const r = readiness.value
    if (r.missing_fields.length) return `Fill in the missing fields first: ${r.missing_fields.length} still missing.`
    const unacked = r.warnings.filter((w) => !acknowledged.value.includes(w.code))
    if (unacked.length) return 'Acknowledge the warnings below first.'
    return null
  }

  function toggleAcknowledged(code: string, on: boolean) {
    acknowledged.value = on ? [...new Set([...acknowledged.value, code])] : acknowledged.value.filter((c) => c !== code)
  }

  async function submit(id: string, type: DecisionType) {
    const evaluation = useEvaluationStore()
    phase.value = 'saving'
    message.value = ''
    if (evaluation.status === 'dirty') await evaluation.flush()
    if (['dirty', 'saving', 'failed', 'conflict'].includes(evaluation.status)) {
      phase.value = 'failed'
      message.value = 'Your latest changes are not saved yet. Fix the save first, then record the decision.'
      return
    }
    operationId ??= crypto.randomUUID()
    try {
      recorded.value = await recordDecision(id, {
        decision_type: type,
        expected_revision: evaluation.revision,
        operation_id: operationId,
        notes: notes.value.trim() || null,
        acknowledged_warnings: acknowledged.value,
      })
      operationId = null
      phase.value = 'recorded'
      message.value = `Recorded: ${type}.`
      notes.value = ''
      acknowledged.value = []
      await load(id)
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError(0, 'UNKNOWN', 'Unexpected error.')
      if (err.code === 'INCOMPLETE_DECISION' || err.code === 'WARNINGS_NOT_ACKNOWLEDGED') {
        phase.value = 'blocked'
        message.value = err.code === 'INCOMPLETE_DECISION' ? 'Required fields are missing. The decision was not recorded.' : 'Acknowledge the warnings. The decision was not recorded.'
        await load(id)
      } else if (err.code === 'REVISION_CONFLICT') {
        phase.value = 'conflict'
        message.value = 'The evaluation changed in another window. Reload it, then record again.'
      } else if (err.code === 'EVALUATION_ARCHIVED') {
        phase.value = 'archived'
        message.value = 'This evaluation is archived. Decisions cannot be recorded.'
      } else {
        phase.value = 'failed'
        message.value = 'The decision was not recorded. Try again.'
      }
    }
  }

  return { readiness, loadError, notes, acknowledged, phase, message, recorded, load, blockedReason, toggleAcknowledged, submit }
})
