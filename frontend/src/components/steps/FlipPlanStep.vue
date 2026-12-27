<script setup lang="ts">
import PageSection from '@/components/ui/PageSection.vue'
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
    <PageSection title="Hold and sale" id="hold">
      <div class="form-grid">
        <FieldInput :field="hold!" />
        <FieldInput :field="holding!" />
        <FieldInput :field="selling!" />
      </div>
    </PageSection>

    <PageSection title="Hard-money loan" id="loan" data-testid="flip-loan">
      <p v-if="!purchaseMode" data-testid="loan-hint">
        Choose cash or financed on the
        <RouterLink :to="{ name: 'deal-step', params: { id: String(store.id), step: 'financing' } }">Purchase and loan step</RouterLink>
        to enter loan terms.
      </p>
      <p v-else-if="purchaseMode === 'cash'" data-testid="loan-cash">Cash purchase: no loan, points or interest. Any loan terms you entered are kept and ignored.</p>
      <template v-else>
        <p>The loan covers the purchase price only. Interest-only during the hold; the principal is repaid from the sale. Rehab, closing and holding costs are paid in cash.</p>
        <div class="form-grid">
          <FieldInput :field="loanMode!" />
          <FieldInput v-if="mode === 'LTV %'" :field="ltv!" />
          <FieldInput v-else-if="mode === 'Loan amount $'" :field="amount!" />
          <p v-else data-testid="loan-mode-hint" class="muted full">Choose how you enter the loan to continue.</p>
          <FieldInput :field="rate!" />
          <FieldInput :field="points!" />
        </div>
      </template>
    </PageSection>

    <PageSection title="Criteria" id="crit" data-testid="flip-criteria">
      <p>Benchmarks the verdict uses. Defaults are labeled assumptions until you confirm a value.</p>
      <div class="form-grid">
        <FieldInput v-for="f in FLIP_CRITERIA_FIELDS" :key="f.key" :field="f" />
      </div>
    </PageSection>
  </section>
</template>

<style scoped>
.muted { color: var(--color-text-muted); }
</style>
