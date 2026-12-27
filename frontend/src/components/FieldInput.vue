<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import InputText from 'primevue/inputtext'

import ProviderSourceLabel from '@/components/ProviderSourceLabel.vue'
import { parseShorthand } from '@/shorthand'
import { helpText, parseNumber, validateText, type FieldDef } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

const props = defineProps<{ field: FieldDef; alsoSet?: Record<string, unknown>; hint?: string }>()
const store = useEvaluationStore()

const id = `f-${props.field.group ?? 'top'}-${props.field.key}`
const stored = computed(() => {
  const d = store.draft as Record<string, unknown>
  const g = props.field.group ? (d[props.field.group] as Record<string, unknown> | undefined) : d
  return g?.[props.field.key] ?? null
})
const toText = (v: unknown) => (v === null || v === undefined ? '' : String(v))

const text = ref(toText(stored.value))
const localError = ref('')
// An outside change (reload, server echo) replaces the text only when it differs from what is typed.
watch(stored, (v) => {
  const typed = props.field.kind === 'number' ? parseNumber(text.value) : text.value
  if (v !== typed && !(v === null && text.value === '')) text.value = toText(v)
})

const apiError = computed(() => {
  if (store.status !== 'failed' || store.error?.code !== 'VALIDATION_ERROR') return ''
  const tail = props.field.group ? `${props.field.group} → ${props.field.key}` : `inputs → ${props.field.key}`
  return store.error.detail.find((d) => d.field?.endsWith(tail))?.message ?? ''
})
const error = computed(() => localError.value || apiError.value)
const help = computed(() => [props.hint, helpText(props.field)].filter(Boolean).join(' '))
const describedBy = computed(() => [help.value && `${id}-help`, error.value && `${id}-err`].filter(Boolean).join(' ') || undefined)

function commit(value: unknown) {
  const { group, key } = props.field
  if (group) store.patchInputs({ [group]: { [key]: value, ...props.alsoSet } })
  else store.patchInputs({ [key]: value })
}

// Invalid or unsupported values never reach the store, so one bad field cannot block saving the others.
function check(): string {
  const f = props.field
  const empty = f.kind === 'number' ? parseNumber(text.value) === null : text.value.trim() === ''
  if (empty) return f.clearable || stored.value === null || f.kind === 'select' ? '' : 'Enter a value. A saved value cannot be cleared.'
  return f.kind === 'select' ? '' : (validateText(f, text.value) ?? '')
}

function onInput() {
  const msg = check()
  if (!msg) localError.value = ''
  if (msg) return
  const f = props.field
  const empty = f.kind === 'number' ? parseNumber(text.value) === null : text.value.trim() === ''
  if (empty) return f.clearable && stored.value !== null ? commit(null) : undefined
  commit(f.kind === 'number' ? parseNumber(text.value) : f.kind === 'text' ? text.value.trim() : text.value)
}

const suggestion = computed(() => {
  const n = props.field.suggested
  if (n === undefined) return ''
  return `${n}${props.field.unit === 'pct' ? '%' : ` ${props.field.unit}`}`
})
const confirmed = computed(() => props.field.suggested !== undefined && stored.value !== null)
function useSuggested() {
  text.value = String(props.field.suggested)
  commit(props.field.suggested)
}

function onBlur() {
  // Only dollar fields take 250k / 1.2m; percent, rate, year and count fields keep strict validation.
  const full = props.field.kind === 'number' && props.field.unit === 'usd' ? parseShorthand(text.value) : null
  if (full !== null) {
    text.value = full
    onInput()
  }
  localError.value = check()
  if (store.status === 'dirty') void store.flush()
}
</script>

<template>
  <div class="field">
    <label :for="id">{{ field.label }}</label>
    <select
      v-if="field.kind === 'select'"
      :id="id"
      :value="text"
      :aria-describedby="describedBy"
      :aria-invalid="error ? 'true' : undefined"
      @change="(e) => ((text = (e.target as HTMLSelectElement).value), onInput())"
      @blur="onBlur"
    >
      <option value="">Select…</option>
      <option v-for="o in field.options" :key="o" :value="o">{{ o }}</option>
    </select>
    <InputText
      v-else
      :id="id"
      :model-value="text"
      :inputmode="field.kind === 'number' ? 'decimal' : undefined"
      :maxlength="field.kind === 'text' ? field.maxLength : undefined"
      :aria-describedby="describedBy"
      :aria-invalid="error ? 'true' : undefined"
      autocomplete="off"
      @update:model-value="(v) => ((text = String(v ?? '')), onInput())"
      @blur="onBlur"
    />
    <small v-if="help" :id="`${id}-help`" class="field-help">{{ help }}</small>
    <small v-if="suggestion && !confirmed" class="field-help">
      {{ field.suggestedText ?? `Suggested: ${suggestion}` }} (not yet confirmed)
      <button type="button" :data-testid="`use-suggested-${field.key}`" @click="useSuggested">Use suggested value</button>
    </small>
    <small v-else-if="confirmed" class="field-help">Confirmed</small>
    <ProviderSourceLabel :group="field.group" :field-key="field.key" />
    <small v-if="error" :id="`${id}-err`" class="field-error">{{ error }}</small>
  </div>
</template>

<style scoped>
.field { display: grid; gap: 0.25rem; margin-bottom: 1rem; max-width: 32rem; }
label { font-weight: 600; }
select, :deep(input) { font: inherit; padding: 0.5rem; }
select:focus-visible, :deep(input:focus-visible) { outline: 3px solid var(--p-primary-color, #0f766e); outline-offset: 2px; }
.field-help { color: #475569; }
/* Error text is prefixed with an icon-free "Error:" cue so status is not color-only. */
.field-error { color: #b91c1c; font-weight: 600; }
.field-error::before { content: 'Error: '; }
[aria-invalid='true'] { border: 2px solid #b91c1c; }
</style>
