import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import {
  ApiError,
  archiveEvaluation,
  createEvaluation,
  duplicateEvaluation,
  listEvaluations,
  setEvaluationStatus,
  unarchiveEvaluation,
  type EvaluationCreate,
  type EvaluationDetail,
  type EvaluationList,
  type EvaluationSummary,
  type PipelineStatus,
} from '@/api/client'

// randomUUID needs a secure context; fall back so a plain-http LAN install still works.
export const newOperationId = () =>
  typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
    ? crypto.randomUUID()
    : `op-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`

const message = (e: unknown) => (e instanceof ApiError ? e.message : 'Something went wrong.')

export const useEvaluationsStore = defineStore('evaluations', () => {
  const items = ref<EvaluationSummary[]>([])
  const counts = ref<EvaluationList['counts']>({ total: 0, incomplete: 0 })
  const loading = ref(false)
  const loaded = ref(false)
  const error = ref<string | null>(null)
  const archived = ref(false) // which set the list currently shows

  // Items arrive sorted by most recently updated.
  const complete = computed(() => counts.value.total - counts.value.incomplete)
  const resumable = computed(() => items.value.find((i) => !i.complete) ?? null)

  // Other callers (Home) call load() and so always get the active set.
  let latest = 0
  async function load(showArchived = false) {
    const mine = ++latest
    loading.value = true
    error.value = null
    archived.value = showArchived
    try {
      const data = await listEvaluations(showArchived)
      if (mine !== latest) return // a newer load owns the state
      items.value = data.items
      counts.value = data.counts
      loaded.value = true
    } catch (e) {
      if (mine === latest) error.value = message(e)
    } finally {
      if (mine === latest) loading.value = false
    }
  }

  // create/duplicate throw so the calling view can show field or action errors.
  async function create(body: EvaluationCreate): Promise<EvaluationDetail> {
    return createEvaluation(body)
  }
  async function duplicate(id: string): Promise<EvaluationDetail> {
    const copy = await duplicateEvaluation(id)
    await load(archived.value)
    return copy
  }

  // Both throw so the calling view can announce the failure; success reloads the current view.
  async function setArchived(id: string, value: boolean) {
    await (value ? archiveEvaluation(id) : unarchiveEvaluation(id))
    await load(archived.value)
  }

  // Throws on failure. A fresh operation_id per user action; success reloads the current view.
  async function setStatus(id: string, status: PipelineStatus) {
    await setEvaluationStatus(id, status, newOperationId()) // throws only when the PATCH fails
    await load(archived.value) // a failed reload sets `error` and does not throw
  }

  return { archived, setArchived, setStatus, items, counts, complete, resumable, loading, loaded, error, load, create, duplicate }
})
