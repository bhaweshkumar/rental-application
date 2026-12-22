import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import {
  ApiError,
  createEvaluation,
  duplicateEvaluation,
  listEvaluations,
  type EvaluationCreate,
  type EvaluationDetail,
  type EvaluationSummary,
} from '@/api/client'

const message = (e: unknown) => (e instanceof ApiError ? e.message : 'Something went wrong.')

export const useEvaluationsStore = defineStore('evaluations', () => {
  const items = ref<EvaluationSummary[]>([])
  const counts = ref({ total: 0, incomplete: 0 })
  const loading = ref(false)
  const loaded = ref(false)
  const error = ref<string | null>(null)

  // Items arrive sorted by most recently updated.
  const complete = computed(() => counts.value.total - counts.value.incomplete)
  const resumable = computed(() => items.value.find((i) => !i.complete) ?? null)

  async function load() {
    loading.value = true
    error.value = null
    try {
      const data = await listEvaluations()
      items.value = data.items
      counts.value = data.counts
      loaded.value = true
    } catch (e) {
      error.value = message(e)
    } finally {
      loading.value = false
    }
  }

  // create/duplicate throw so the calling view can show field or action errors.
  async function create(body: EvaluationCreate): Promise<EvaluationDetail> {
    return createEvaluation(body)
  }
  async function duplicate(id: string): Promise<EvaluationDetail> {
    const copy = await duplicateEvaluation(id)
    await load()
    return copy
  }

  return { items, counts, complete, resumable, loading, loaded, error, load, create, duplicate }
})
