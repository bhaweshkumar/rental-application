<script setup lang="ts">
import { computed, ref } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import { FIELDS, type FieldDef } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

type Method = 'itemized' | 'monthly_total' | 'annual_total'
const store = useEvaluationStore()
const [total, ...items] = FIELDS.expenses as [FieldDef, ...FieldDef[]]
const METHODS: { value: Method; label: string }[] = [
  { value: 'itemized', label: 'Itemized' },
  { value: 'monthly_total', label: 'Monthly total' },
  { value: 'annual_total', label: 'Annual total' },
]
const exp = computed(() => (store.draft.expenses ?? {}) as { mode?: Method; total_amount?: number })
const method = computed(() => exp.value.mode ?? '')
const totalField = computed<FieldDef>(() => ({
  ...total,
  label: method.value === 'annual_total' ? 'Annual total' : 'Monthly total',
  period: method.value === 'annual_total' ? 'per year' : 'per month',
}))

// The API keeps one total_amount for both total methods; remember each method's own figure locally
// so switching never reinterprets $/month as $/year (it can only be replaced, not cleared, server-side).
const stash = ref<Partial<Record<Method, number>>>({})
function choose(next: Method) {
  const prev = method.value as Method | ''
  const amount = exp.value.total_amount
  if (prev && prev !== 'itemized' && amount !== undefined && amount !== null) stash.value[prev] = amount
  const patch: Record<string, unknown> = { mode: next }
  if (next !== 'itemized') {
    const convertible = prev === 'monthly_total' || prev === 'annual_total'
    const conv = !convertible || amount === undefined || amount === null ? undefined : prev === 'monthly_total' ? amount * 12 : Math.round((amount / 12) * 100) / 100
    const value = stash.value[next] ?? conv
    if (value !== undefined && value !== amount) patch.total_amount = value
  }
  store.patchInputs({ expenses: patch })
}
</script>

<template>
  <section aria-labelledby="step-title">
    <p>Recurring operating expenses. Mortgage payments are not an operating expense.</p>
    <fieldset class="method">
      <legend>How do you want to enter expenses?</legend>
      <label v-for="m in METHODS" :key="m.value" class="radio">
        <input type="radio" name="expense_method" :value="m.value" :checked="method === m.value" @change="choose(m.value)" />
        {{ m.label }}
      </label>
      <small v-if="!method" class="hint">Required. Other methods keep their values when you switch.</small>
    </fieldset>
    <template v-if="method === 'itemized'">
      <FieldInput v-for="f in items" :key="f.key" :field="f" />
    </template>
    <template v-else-if="method">
      <p v-if="stash.monthly_total !== undefined || stash.annual_total !== undefined" class="hint">
        The amount was converted between monthly and annual when you switched; edit it if needed.
      </p>
      <FieldInput :key="method" :field="totalField" />
    </template>
  </section>
</template>

<style scoped>
.method { border: 0; padding: 0; margin: 0 0 1rem; }
legend { font-weight: 600; }
.radio { display: block; margin: 0.25rem 0; }
.hint { color: #475569; }
</style>
