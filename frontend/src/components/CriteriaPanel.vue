<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'

import { formatCurrency, formatNumber, formatRatio } from '@/format'
import { parseNumber } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

type Key = 'monthly_cash_flow' | 'dscr'
interface Def { key: Key; field: 'monthly_cash_flow_target' | 'dscr_target'; label: string; max: number; fmt: (n: number) => string }
const DEFS: Def[] = [
  { key: 'monthly_cash_flow', field: 'monthly_cash_flow_target', label: 'Monthly cash flow target (US dollars per month)', max: 1e12, fmt: (n) => formatCurrency(n) ?? '' },
  { key: 'dscr', field: 'dscr_target', label: 'DSCR target (ratio)', max: 100, fmt: (n) => formatRatio(n) ?? '' },
]
const STATUS: Record<string, { icon: string; text: string }> = {
  met: { icon: '✓', text: 'Met' },
  not_met: { icon: '✗', text: 'Not met' },
  not_applicable: { icon: '–', text: 'Not applicable' },
  cannot_evaluate: { icon: '?', text: 'Cannot evaluate' },
}

interface Result { criterion: string; status: string; reason: string }
const store = useEvaluationStore()
const criteria = computed(() => (store.results.criteria ?? {}) as Record<string, number | boolean | string>)
const results = computed(() => (store.results.criteria_results ?? []) as Result[])
const isDefault = (d: Def) => criteria.value[`${d.field}_is_default`] !== false
// REQ-2606: the suggestion is the server-resolved value; no number is hard-coded here (ADR-6).
const hasValue = (d: Def) => typeof criteria.value[d.field] === 'number'
const shown = (d: Def) => Number(criteria.value[d.field])
const sourceOf = (d: Def): 'default' | 'built_in' | 'deal' =>
  criteria.value[`${d.field}_source`] === 'default' ? 'default' : isDefault(d) ? 'built_in' : 'deal'
const hint = (d: Def) => `${sourceOf(d) === 'default' ? 'Your default' : 'Built-in'}: ${d.fmt(shown(d))}`
const stored = (d: Def) => (isDefault(d) ? '' : String(criteria.value[d.field] ?? ''))

const text = ref<Record<Key, string>>({ monthly_cash_flow: '', dscr: '' })
const errors = ref<Record<Key, string>>({ monthly_cash_flow: '', dscr: '' })
for (const d of DEFS) text.value[d.key] = stored(d)
// A server echo or reload replaces the text only when it differs from what is typed.
watch(() => DEFS.map(stored), (vals) => {
  DEFS.forEach((d, i) => {
    if (parseNumber(text.value[d.key]) !== parseNumber(vals[i] ?? '')) text.value[d.key] = vals[i] ?? ''
  })
})

function commit(d: Def, value: number | null) {
  store.patchInputs({ criteria: { [d.field]: value } })
}
function onInput(d: Def, v: string) {
  text.value[d.key] = v
  const n = parseNumber(v)
  if (n === null) { errors.value[d.key] = ''; return } // clearing never sends; use "Reset to default"
  if (!Number.isFinite(n) || n < 0 || n > d.max) { errors.value[d.key] = `Enter a value from 0 to ${formatNumber(d.max)}.`; return }
  errors.value[d.key] = ''
  commit(d, n)
}
const onBlur = () => { if (store.status === 'dirty') void store.flush() }
function useSuggested(d: Def) {
  const n = shown(d)
  text.value[d.key] = String(n)
  errors.value[d.key] = ''
  commit(d, n)
  void store.flush()
}
function reset(d: Def) {
  text.value[d.key] = ''
  errors.value[d.key] = ''
  commit(d, null)
  void store.flush()
}
const resultFor = (d: Def) => results.value.find((r) => r.criterion === d.key)
const statusOf = (d: Def) => STATUS[resultFor(d)?.status ?? ''] ?? { icon: '', text: 'Not available yet' }
</script>

<template>
  <section aria-labelledby="criteria-h" data-testid="criteria">
    <h2 id="criteria-h">Your criteria</h2>
    <p>Targets the verdict is checked against. Changing a target updates the results below.</p>
    <ul class="criteria-list" aria-live="polite">
      <li v-for="d in DEFS" :key="d.key" :data-testid="`criterion-${d.key}`">
        <div class="field">
          <label :for="`crit-${d.key}`">{{ d.label }}</label>
          <InputText
            :id="`crit-${d.key}`"
            :model-value="text[d.key]"
            inputmode="decimal"
            autocomplete="off"
            :placeholder="isDefault(d) && hasValue(d) ? String(shown(d)) : undefined"
            :aria-describedby="`crit-${d.key}-help`"
            :invalid="!!errors[d.key]"
            :aria-invalid="errors[d.key] ? 'true' : undefined"
            @update:model-value="(v) => onInput(d, String(v ?? ''))"
            @blur="onBlur"
          />
          <small :id="`crit-${d.key}-help`" class="field-help">
            <template v-if="isDefault(d)">
              <template v-if="hasValue(d)">
                <span :data-testid="`source-${d.key}`">{{ hint(d) }}</span> (in use until you set a value).
                <Button type="button" label="Use this value" size="small" severity="secondary" :data-testid="`use-suggested-${d.key}`" @click="useSuggested(d)" />
              </template>
            </template>
            <template v-else>
              Your value: {{ d.fmt(Number(criteria[d.field])) }}.
              <Button type="button" label="Reset to default" size="small" severity="secondary" :data-testid="`reset-${d.key}`" @click="reset(d)" />
            </template>
          </small>
          <small v-if="errors[d.key]" class="field-error">{{ errors[d.key] }}</small>
        </div>
        <p :data-testid="`status-${d.key}`" class="status">
          <strong><span aria-hidden="true">{{ statusOf(d).icon }}</span> {{ statusOf(d).text }}</strong>
          <span v-if="resultFor(d)"> — {{ resultFor(d)!.reason }}</span>
        </p>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.criteria-list { list-style: none; padding: 0; margin: 0; display: grid; gap: var(--space-4); }
.field { display: grid; gap: var(--space-1); max-width: 32rem; }
label { font-weight: 500; font-size: var(--text-sm); }
.field-help { color: var(--color-text-muted); }
.field-error { color: var(--status-danger-text); font-weight: 600; }
.field-error::before { content: 'Error: '; }
.status { margin: var(--space-1) 0 0; }
</style>
