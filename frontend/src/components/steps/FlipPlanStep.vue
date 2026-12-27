<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import FieldInput from '@/components/FieldInput.vue'
import { FIELDS, FLIP_CRITERIA_FIELDS } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

const store = useEvaluationStore()
const [hold, holding, selling, loanMode, ltv, amount, rate, points] = FIELDS.flip
const purchaseMode = computed(() => ((store.draft.financing ?? {}) as { purchase_mode?: string }).purchase_mode ?? '')
const mode = computed(() => ((store.draft.flip ?? {}) as { loan_mode?: string | null }).loan_mode ?? '')
</script>

<template>
  <section aria-labelledby="step-title">
    <p>How long you hold the property, what it costs to hold and sell it, and the hard-money loan if you borrow. Values are estimates for decision support.</p>
    <FieldInput :field="hold!" />
    <FieldInput :field="holding!" />
    <FieldInput :field="selling!" />

    <section aria-labelledby="loan-h" data-testid="flip-loan">
      <h2 id="loan-h">Hard-money loan</h2>
      <p v-if="!purchaseMode" data-testid="loan-hint">
        Choose cash or financed on the
        <RouterLink :to="{ name: 'deal-step', params: { id: String(store.id), step: 'financing' } }">Purchase and loan step</RouterLink>
        to enter loan terms.
      </p>
      <p v-else-if="purchaseMode === 'cash'" data-testid="loan-cash">Cash purchase: no loan, points or interest. Any loan terms you entered are kept and ignored.</p>
      <template v-else>
        <p>The loan covers the purchase price only. Interest-only during the hold; the principal is repaid from the sale. Rehab, closing and holding costs are paid in cash.</p>
        <FieldInput :field="loanMode!" />
        <FieldInput v-if="mode === 'LTV %'" :field="ltv!" />
        <FieldInput v-else-if="mode === 'Loan amount $'" :field="amount!" />
        <p v-else data-testid="loan-mode-hint" class="muted">Choose how you enter the loan to continue.</p>
        <FieldInput :field="rate!" />
        <FieldInput :field="points!" />
      </template>
    </section>

    <section aria-labelledby="crit-h" data-testid="flip-criteria">
      <h2 id="crit-h">Criteria</h2>
      <p>Benchmarks the verdict uses. Defaults are labeled assumptions until you confirm a value.</p>
      <FieldInput v-for="f in FLIP_CRITERIA_FIELDS" :key="f.key" :field="f" />
    </section>
  </section>
</template>

<style scoped>
.muted { color: #475569; }
</style>
