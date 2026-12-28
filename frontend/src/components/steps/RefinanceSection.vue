<script setup lang="ts">
import { computed } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import { formatCurrency, formatPercent } from '@/format'
import { REFINANCE_FIELDS } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

interface Refinance {
  status: 'available' | 'unavailable' | 'invalid'
  reasons: string[]
  new_loan_amount: number | null
  original_loan_payoff: number | null
  purchase_mode?: 'cash' | 'financed' | null
  closing_costs: number | null
  cash_pulled_out: number | null
  capital_remaining: number | null
  cash_floored: boolean
  cash_floored_explanation: string | null
}

const store = useEvaluationStore()
// Older saved results have no refinance block: the section then renders nothing.
const r = computed(() => (store.results as { refinance?: Refinance }).refinance)
const updating = computed(() => store.status === 'dirty' || store.status === 'saving')
const money = (n: number | null | undefined) => formatCurrency(n) ?? 'Unavailable'
const va = computed(() => ((store.draft as Record<string, unknown>).value_add ?? {}) as { arv?: number | null; refinance_ltv_pct?: number | null })
const arv = computed(() => (typeof va.value.arv === 'number' ? formatCurrency(va.value.arv) : null))
const ltv = computed(() => (typeof va.value.refinance_ltv_pct === 'number' ? formatPercent(va.value.refinance_ltv_pct) : null))
const remaining = computed(() => {
  const n = r.value?.capital_remaining
  if (n === null || n === undefined) return 'Unavailable'
  return n <= 0 ? 'No capital remaining' : money(n)
})
const payoff = computed(() => {
  if (r.value?.original_loan_payoff !== 0) return money(r.value?.original_loan_payoff)
  if (r.value.purchase_mode === 'cash') return 'No loan to pay off'
  return r.value.purchase_mode === 'financed' ? 'Paid off' : '$0.00'
})
</script>

<template>
  <section v-if="r" aria-labelledby="refi-h" data-testid="refinance">
    <h2 id="refi-h">Refinance</h2>
    <p>Estimates only, for planning. It does not change the evaluation, the verdict, or the decision.</p>

    <p data-testid="refi-used">
      After-repair value (ARV) used: <strong data-testid="refi-arv">{{ arv ?? 'Unavailable' }}</strong>.
      Refinance LTV (loan to value) used: <strong data-testid="refi-ltv">{{ ltv ?? 'Unavailable' }}</strong>.
      <template v-if="!arv || !ltv">
        Set them on the
        <RouterLink :to="{ name: 'deal-step', params: { id: String(store.id), step: 'value_add' } }">Value-add step</RouterLink>.
      </template>
    </p>

    <fieldset class="inputs">
      <legend>Refinance assumptions</legend>
      <FieldInput v-for="f in REFINANCE_FIELDS" :key="f.key" :field="f" :hint="f.key === 'refinance_interest_rate_pct' ? 'Recorded for reference. It does not change the results.' : undefined" />
    </fieldset>

    <p v-if="updating" role="status">Updating…</p>
    <p v-if="r.status === 'invalid'" role="alert" data-testid="refi-status"><strong>Refinance invalid.</strong> Check the values above.</p>
    <p v-else-if="r.status === 'unavailable'" role="status" data-testid="refi-status"><strong>Refinance unavailable.</strong> Some figures cannot be calculated yet.</p>
    <ul v-if="r.reasons.length" data-testid="refi-reasons">
      <li v-for="x in r.reasons" :key="x">{{ x }}</li>
    </ul>

    <dl v-if="r.status !== 'invalid'" class="figures">
      <div><dt>New loan</dt><dd data-testid="refi-new-loan">{{ money(r.new_loan_amount) }}</dd></div>
      <div><dt>Original loan payoff</dt><dd data-testid="refi-payoff">{{ payoff }}</dd></div>
      <div><dt>Refinance closing costs</dt><dd data-testid="refi-closing">{{ money(r.closing_costs) }}</dd></div>
      <div><dt>Cash pulled out</dt><dd data-testid="refi-cash">{{ money(r.cash_pulled_out) }}</dd></div>
      <div><dt>Capital remaining</dt><dd data-testid="refi-remaining">{{ remaining }}</dd></div>
    </dl>
    <p v-if="r.cash_floored && r.status !== 'invalid'" data-testid="refi-floored" role="note">{{ r.cash_floored_explanation }}</p>
  </section>
</template>

<style scoped>
.inputs { border: 0; padding: 0; margin: 0 0 var(--space-4); }
legend { font-weight: 600; }
.figures { display: grid; gap: var(--space-3); grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr)); margin: var(--space-4) 0; }
dt { font-weight: 600; }
dd { margin: 0; }
</style>
