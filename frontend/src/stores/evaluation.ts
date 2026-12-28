import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { ApiError, getEvaluation, updateEvaluation, type EvaluationDetail, type EvaluationUpdate } from '@/api/client'
import { isStep, type Step } from '@/steps'

export type SaveState = 'idle' | 'dirty' | 'saving' | 'saved' | 'failed' | 'conflict'
export type Inputs = Record<string, unknown>

export const DEBOUNCE_MS = 800

type StrategyName = NonNullable<EvaluationUpdate['strategy']>
const isStrategyName = (v: string): v is StrategyName => ['ltr', 'flip', 'wholesale', 'str', 'multifamily'].includes(v)

const isObj = (v: unknown): v is Inputs => typeof v === 'object' && v !== null && !Array.isArray(v)

// Groups are one level deep (property, income, ...): merge objects one level, replace scalars.
const merge = (base: Inputs, patch: Inputs): Inputs => {
  const out = { ...base }
  for (const [k, v] of Object.entries(patch)) out[k] = isObj(v) && isObj(out[k]) ? { ...out[k], ...v } : v
  return out
}

export const SOURCE_GROUP: Record<string, string> = {
  sq_ft: 'property', year_built: 'property', asset_type: 'property', monthly_rent: 'income', annual_property_taxes: 'expenses', arv: 'value_add',
}

// A provenance entry for a value the user has since changed would 422 forever; drop it from unsent edits.
const dropStaleSources = (p: Inputs): Inputs => {
  const ps = p.provider_sources
  if (!isObj(ps)) return p
  const keep = Object.fromEntries(
    Object.entries(ps).filter(([k, e]) => {
      const g = p[SOURCE_GROUP[k] ?? '']
      return !isObj(g) || !(k in g) || (isObj(e) && g[k] === e.value)
    }),
  )
  const { provider_sources: _drop, ...rest } = p
  return Object.keys(keep).length ? { ...rest, provider_sources: keep } : rest
}

export const useEvaluationStore = defineStore('evaluation', () => {
  const id = ref<string | null>(null)
  const name = ref<string | null>(null)
  const strategy = ref<string>('ltr')
  const currentStep = ref<Step | null>(null)
  const revision = ref(0)
  const inputs = ref<Inputs>({})
  const results = ref<Record<string, unknown>>({})
  const draft = ref<Inputs>({})
  const status = ref<SaveState>('idle')
  const error = ref<{ code: string; message: string; detail: ApiError['detail'] } | null>(null)
  const conflict = ref<{ currentRevision: number } | null>(null)
  const archived = ref(false) // archived evaluations are read-only: nothing is sent
  const savedAt = ref('')
  const markSaved = () => {
    savedAt.value = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    status.value = 'saved'
  }

  let pending: Inputs = {} // edits not yet acknowledged by the server
  let running: Promise<void> | null = null // the whole save chain, including follow-up saves
  let timer: ReturnType<typeof setTimeout> | undefined

  const clearTimer = () => {
    clearTimeout(timer)
    timer = undefined
  }

  function load(d: EvaluationDetail) {
    clearTimer()
    id.value = d.id
    name.value = d.name
    strategy.value = d.strategy ?? 'ltr'
    currentStep.value = isStep(d.current_step) ? d.current_step : null
    revision.value = d.revision
    archived.value = d.archived === true
    inputs.value = d.inputs
    results.value = d.results
    draft.value = d.inputs
    pending = {}
    error.value = null
    conflict.value = null
    status.value = 'idle'
  }

  function markDirty() {
    if (archived.value) return
    if (status.value === 'conflict') return // wait for the user's choice
    status.value = 'dirty'
    if (running) return // saved right after the in-flight request returns
    clearTimer()
    timer = setTimeout(() => void save(), DEBOUNCE_MS)
  }

  function patchInputs(patch: Inputs) {
    if (archived.value) return
    pending = dropStaleSources(merge(pending, patch))
    draft.value = merge(draft.value, patch)
    markDirty()
  }

  const setInput = (group: string, field: string, value: unknown) => patchInputs({ [group]: { [field]: value } })

  function setStep(step: Step) {
    currentStep.value = step
    markDirty()
    return flush()
  }

  // Callers during a save await that same chain, so they see its real outcome.
  function save(): Promise<void> {
    clearTimer()
    if (running) return running
    if (id.value === null || archived.value) return Promise.resolve()
    running = run().finally(() => (running = null))
    return running
  }

  async function run(): Promise<void> {
    const sent = pending
    const sentStep = currentStep.value
    pending = {}
    status.value = 'saving'
    error.value = null
    try {
      const res = await updateEvaluation(id.value!, {
        expected_revision: revision.value,
        ...(currentStep.value ? { current_step: currentStep.value } : {}),
        inputs: sent,
      })
      revision.value = res.revision
      results.value = res.results
      inputs.value = res.inputs
      draft.value = merge(res.inputs, pending) // keep edits made while saving
      if (Object.keys(pending).length || currentStep.value !== sentStep) await run()
      else markSaved()
    } catch (e) {
      pending = dropStaleSources(merge(sent, pending)) // draft untouched; retry re-sends everything
      if (e instanceof ApiError && e.code === 'EVALUATION_ARCHIVED') archived.value = true // archived elsewhere
      const err = e instanceof ApiError ? e : new ApiError(0, 'UNKNOWN', 'Unexpected error.')
      if (err.code === 'PROVIDER_SOURCE_MISMATCH') delete pending.provider_sources // retry saves the value without a stale source note
      error.value = { code: err.code, message: err.message, detail: err.detail }
      const current = err.status === 409 ? err.detail[0]?.current_revision : undefined
      if (typeof current === 'number') {
        conflict.value = { currentRevision: current }
        status.value = 'conflict'
      } else {
        status.value = 'failed'
      }
    }
  }

  const flush = () => save()

  // REQ-911: PUT the new strategy with the current revision; all inputs stay stored on the server.
  // Returns true on success. A stale revision leaves the store in the usual conflict state.
  async function changeStrategy(next: string): Promise<boolean> {
    if (id.value === null || archived.value || !isStrategyName(next)) return false
    if (status.value === 'dirty' || status.value === 'saving') await flush() // unsaved edits first, so the revision is current
    if (status.value === 'failed' || status.value === 'conflict') return false
    try {
      const res = await updateEvaluation(id.value, { expected_revision: revision.value, strategy: next, inputs: {} })
      load(res)
      markSaved()
      return true
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError(0, 'UNKNOWN', 'Unexpected error.')
      if (err.code === 'EVALUATION_ARCHIVED') archived.value = true
      error.value = { code: err.code, message: err.message, detail: err.detail }
      const current = err.status === 409 ? err.detail[0]?.current_revision : undefined
      if (typeof current === 'number') {
        conflict.value = { currentRevision: current }
        status.value = 'conflict'
      } else {
        status.value = 'failed'
      }
      return false
    }
  }

  async function retry() {
    await save()
  }

  async function reloadFromServer() {
    if (id.value === null) return
    clearTimer()
    try {
      load(await getEvaluation(id.value))
      markSaved()
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError(0, 'UNKNOWN', 'Unexpected error.')
      error.value = { code: err.code, message: err.message, detail: err.detail }
      status.value = 'failed'
    }
  }

  async function overwrite() {
    if (!conflict.value) return
    revision.value = conflict.value.currentRevision
    conflict.value = null
    await save()
  }

  const statusText = computed(() => {
    if (archived.value) return 'This evaluation is archived and read-only. Changes are not saved.'
    switch (status.value) {
      case 'dirty':
        return 'Unsaved changes'
      case 'saving':
        return 'Saving…'
      case 'saved':
        return savedAt.value ? `Saved at ${savedAt.value}` : 'Saved'
      case 'failed':
        if (error.value?.code === 'PROVIDER_SOURCE_MISMATCH') return 'The provider value no longer matches the field, so its source note was dropped. Retry to save your value.'
        return 'Not saved — retry. Your changes are kept.'
      case 'conflict':
        return 'This evaluation changed elsewhere. Reload the latest version or overwrite it with your changes.'
      default:
        return ''
    }
  })

  return {
    id, name, strategy, archived, currentStep, revision, inputs, results, draft, status, error, conflict, statusText,
    load, patchInputs, setInput, setStep, flush, changeStrategy, retry, reloadFromServer, overwrite,
  }
})
