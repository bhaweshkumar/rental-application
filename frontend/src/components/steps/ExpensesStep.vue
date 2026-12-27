<script setup lang="ts">
import PageSection from '@/components/ui/PageSection.vue'
import { computed } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import { formatCurrency } from '@/format'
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
const exp = computed(() => (store.draft.expenses ?? {}) as { mode?: Method; total_amount?: number | null; totals?: Partial<Record<Method, number>> })
const method = computed(() => exp.value.mode ?? '')
// The server keeps one figure per method. The other method's figure is only a suggestion (never sent unprompted).
const totalField = computed<FieldDef>(() => {
  const annual = method.value === 'annual_total'
  const base = { ...total, label: annual ? 'Annual total' : 'Monthly total', period: annual ? 'per year' : 'per month' }
  const from = exp.value.totals?.[annual ? 'monthly_total' : 'annual_total']
  if (from === undefined || from === null) return base
  const suggested = annual ? from * 12 : Math.round((from / 12) * 100) / 100
  return { ...base, suggested, suggestedText: `Suggested from ${annual ? 'monthly' : 'annual'} total: ${formatCurrency(suggested) ?? ''} ${base.period}` }
})
const choose = (next: Method) => store.setInput('expenses', 'mode', next)
</script>

<template>
  <section aria-labelledby="step-title">
    <p>Recurring operating expenses. Mortgage payments are not an operating expense.</p>
    <PageSection title="Expenses" id="expenses">
        <fieldset class="method">
          <legend>How do you want to enter expenses?</legend>
          <label v-for="m in METHODS" :key="m.value" class="radio">
            <input type="radio" name="expense_method" :value="m.value" :checked="method === m.value" @change="choose(m.value)" />
            {{ m.label }}
          </label>
          <small v-if="!method" class="hint">Required. Other methods keep their values when you switch.</small>
        </fieldset>
        <template v-if="method === 'itemized'">
          <div class="form-grid"><FieldInput v-for="f in items" :key="f.key" :field="f" /></div>
        </template>
        <template v-else-if="method">
          <div class="form-grid"><FieldInput :key="method" :field="totalField" /></div>
        </template>
    </PageSection>
  </section>
</template>

<style scoped>
.method { border: 0; padding: 0; margin: 0 0 var(--space-4); }
legend { font-weight: 600; }
.radio { display: block; margin: var(--space-1) 0; }
.hint { color: var(--color-text-muted); }
</style>
