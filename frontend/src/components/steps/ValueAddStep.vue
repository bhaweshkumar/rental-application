<script setup lang="ts">
import Button from 'primevue/button'
import PageSection from '@/components/ui/PageSection.vue'
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import ValueAddChart from '@/components/steps/ValueAddChart.vue'
import FieldInput from '@/components/FieldInput.vue'
import { formatCurrency } from '@/format'
import { FIELDS, MISSING_LABELS, REHAB_LEVELS, REHAB_PRESETS } from '@/stepFields'
import { stepLabel, type Step } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'

const store = useEvaluationStore()
const [rate, contingency, arv, refiLtv] = FIELDS.value_add
const isFlip = computed(() => store.strategy === 'flip') // Flip keeps rehab and ARV here; refinance and its results are LTR-only
const va = computed(() => (store.draft.value_add ?? {}) as { rehab_level?: (typeof REHAB_LEVELS)[number] | null })
const level = computed(() => va.value.rehab_level ?? '')
// Choosing a level only suggests its rate; the rate is saved when the user confirms or types it.
const rateField = computed(() => {
  const l = level.value || null
  if (!l) return rate!
  const n = REHAB_PRESETS[l]
  return { ...rate!, suggested: n, suggestedText: `Suggested for ${l}: $${n} per sq ft` }
})
const savedRate = computed(() => (store.draft.value_add as { rehab_rate_per_sqft?: number | null } | undefined)?.rehab_rate_per_sqft ?? null)
// Informational only: the saved rate is never changed on a level change; the user clicks to adopt the preset.
const mismatch = computed(() => {
  const l = level.value
  return l && savedRate.value !== null && savedRate.value !== REHAB_PRESETS[l] ? { level: l, preset: REHAB_PRESETS[l] } : null
})
const usePreset = () => mismatch.value && store.setInput('value_add', 'rehab_rate_per_sqft', mismatch.value.preset)
const choose = (v: string) => store.setInput('value_add', 'rehab_level', v)

type Obj = Record<string, unknown>
const res = computed(() => ((store.results as Obj).value_add ?? {}) as Obj)
const missing = computed(() => (res.value.missing as string[] | undefined) ?? [])
const warnings = computed(() => (res.value.warnings as string[] | undefined) ?? [])
const STEP_OF: Record<string, Step> = { sq_ft: 'property', purchase_price: 'property', down_payment: 'financing', closing_costs: 'financing' }
const label = (k: string) => MISSING_LABELS[k] ?? (k === 'purchase_price' ? 'Purchase price' : k === 'down_payment' ? 'Down payment' : k.replace(/_/g, ' '))
const missingItems = computed(() => missing.value.map((k) => ({ k, text: label(k), step: STEP_OF[k] })))
// Allow-list: only 'idle' (load) and 'saved' have draft and results from the same server response.
const inSync = computed(() => store.status === 'saved' || store.status === 'idle')
const updating = computed(() => store.status === 'dirty' || store.status === 'saving')

const num = (v: unknown) => (typeof v === 'number' ? v : null)
const savedArv = computed(() => num((store.draft.value_add as { arv?: unknown } | undefined)?.arv))
const OUTPUTS = [
  { key: 'base_rehab', label: 'Base rehab', formula: 'Base rehab = sq ft x rehab rate per sq ft' },
  { key: 'contingency', label: 'Contingency', formula: 'Contingency = base rehab x contingency %' },
  { key: 'total_rehab', label: 'Total rehab', formula: 'Total rehab = base rehab + contingency' },
  { key: 'all_in_cost', label: 'All-in cost', formula: 'All-in cost = purchase price + total rehab' },
  { key: 'equity_capture', label: 'Equity capture', formula: 'Equity capture = ARV - all-in cost' },
  { key: 'refi_loan', label: 'Refinance loan', formula: 'Refinance loan = ARV x refinance LTV %' },
  { key: 'cash_out', label: 'Cash out (before payoff and closing costs)', formula: 'Cash out = refinance loan - all-in cost' },
  { key: 'total_capital_needed', label: 'Total capital needed', formula: 'Total capital needed = down payment (or price if cash) + closing costs + total rehab' },
].map((o) => ({ ...o, value: computed(() => (res.value[o.key] as number | null | undefined) ?? null) }))
</script>

<template>
  <section aria-labelledby="step-title">
    <p v-if="isFlip" data-testid="flip-rehab-note"><strong>Required for Flip.</strong> Rehab and ARV feed the cost, profit and max allowable offer figures.</p>
    <p v-else data-testid="optional-note"><strong>Optional step.</strong> Skip it if you are not planning a rehab or refinance. It never blocks Analysis or Decision.</p>
    <PageSection title="Rehab and value" id="rehab">
    <fieldset class="mode">
      <legend>Rehab level</legend>
      <label v-for="l in REHAB_LEVELS" :key="l" class="radio">
        <input type="radio" name="rehab_level" :value="l" :checked="level === l" @change="choose(l)" />
        {{ l }}
      </label>
    </fieldset>
    <div class="form-grid">
    <FieldInput :field="rateField" />
    <p v-if="mismatch" class="full" role="status" data-testid="rate-mismatch">
      Entered rate ${{ savedRate }} per sq ft differs from the {{ mismatch.level }} preset (${{ mismatch.preset }}). The rate you entered is what the calculation uses.
      <Button type="button" data-testid="use-preset-rate" @click="usePreset" severity="secondary">Use ${{ mismatch.preset }}</Button>
    </p>
    <FieldInput :field="contingency!" />
    <FieldInput :field="arv!" />
    <FieldInput v-if="!isFlip" :field="refiLtv!" />
    </div>
    </PageSection>
    <PageSection v-if="!isFlip" title="Value-add results (estimates, USD)" id="va-results">
    <p v-if="updating" role="status">Updating…</p>
    <ul v-if="missingItems.length" data-testid="va-missing">
      <li v-for="m in missingItems" :key="m.k">
        Missing: {{ m.text }}
        <template v-if="m.step">
          (set on the
          <RouterLink :to="{ name: 'deal-step', params: { id: String(store.id), step: m.step } }">{{ stepLabel(store.strategy, m.step) }} step</RouterLink>)
        </template>
        <span v-if="m.k === 'sq_ft'" data-testid="sqft-default-note">
          The square footage shown on the Property step is a default until you enter it there.
        </span>
      </li>
    </ul>
    <ul v-if="warnings.length" data-testid="va-warnings">
      <li v-for="w in warnings" :key="w"><strong>Warning:</strong> {{ w }}</li>
    </ul>
    <p v-if="!inSync" role="status" class="muted" data-testid="chart-hidden">Chart hidden until your changes are saved.</p>
    <ValueAddChart v-else :all-in="num(res.all_in_cost)" :arv="savedArv" :equity="num(res.equity_capture)" />
    <dl>
      <div v-for="o in OUTPUTS" :key="o.key" class="row">
        <dt>{{ o.label }}</dt>
        <dd :data-testid="`va-${o.key}`">{{ o.value.value === null ? 'Unavailable' : formatCurrency(o.value.value) }}</dd>
        <dd class="formula">{{ o.formula }}</dd>
      </div>
    </dl>
    <p data-testid="va-refi-pointer">
      Cash out here ignores the original loan payoff and refinance closing costs. See the Refinance section on the
      <RouterLink :to="{ name: 'deal-step', params: { id: String(store.id), step: 'analysis' } }">Analysis step</RouterLink>
      for the full estimate.
    </p>
    </PageSection>
  </section>
</template>

<style scoped>
.mode { border: 0; padding: 0; margin: 0 0 var(--space-4); }
legend { font-weight: 600; }
.radio { display: block; margin: var(--space-1) 0; }
.row { margin-bottom: var(--space-3); }
dt { font-weight: 600; }
dd { margin: 0; }
.muted { color: var(--color-text-muted); }
.formula { color: var(--color-text-muted); font-size: var(--text-sm); }
</style>
