<script setup lang="ts">
import PageSection from '@/components/ui/PageSection.vue'
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import FieldInput from '@/components/FieldInput.vue'
import { FIELDS, FINANCING_EXTRAS } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

const store = useEvaluationStore()
const [mode, ltv, down, rate, term, closing] = FIELDS.financing
const fin = computed(() => (store.draft.financing ?? {}) as { mode?: string; purchase_mode?: string })
const isFlip = computed(() => store.strategy === 'flip')
const purchaseMode = computed(() => fin.value.purchase_mode ?? '')
const byLtv = computed(() => (fin.value.mode ?? 'LTV %') !== 'Down Payment $')
const [pmi, points, helocAmount, helocRate, capex] = FINANCING_EXTRAS
const OPTIONS = [{ value: 'cash', label: 'Cash' }, { value: 'financed', label: 'Financed' }]
// Switching to cash only hides loan fields; their stored values are kept.
const choose = (v: string) => store.setInput('financing', 'purchase_mode', v)
</script>

<template>
  <section aria-labelledby="step-title">
    <p v-if="isFlip" data-testid="flip-financing-note">
      Cash or a hard-money loan. Enter the loan terms on the
      <RouterLink :to="{ name: 'deal-step', params: { id: String(store.id), step: 'flip' } }">Flip plan step</RouterLink>.
    </p>
    <p v-else>
      Conventional mortgage financing only. Financing availability depends on the property and the borrower;
      this tool does not check eligibility.
    </p>
    <PageSection title="Purchase and financing" id="financing">
        <fieldset class="mode">
          <legend>How will you buy this property?</legend>
          <label v-for="o in OPTIONS" :key="o.value" class="radio">
            <input type="radio" name="purchase_mode" :value="o.value" :checked="purchaseMode === o.value" @change="choose(o.value)" />
            {{ o.label }}
          </label>
          <small v-if="!purchaseMode" class="hint">Required. Choose cash or financed.</small>
        </fieldset>
        <div class="form-grid"><template v-if="purchaseMode === 'financed' && !isFlip">
          <FieldInput :field="mode!" />
          <FieldInput v-if="byLtv" :field="ltv!" />
          <FieldInput v-else :field="down!" />
          <FieldInput :field="rate!" />
          <FieldInput :field="term!" />
        </template>
        <FieldInput v-if="purchaseMode" :field="closing!" /></div>
    </PageSection>
    <PageSection v-if="purchaseMode && !isFlip" title="Financing extras (optional)" id="financing-extras">
      <p class="hint">Leave a field blank for not set; a typed 0 is a real value. Estimates for decision support.</p>
      <div class="form-grid" data-testid="financing-extras">
        <template v-if="purchaseMode === 'financed'">
          <FieldInput :field="pmi!" />
          <FieldInput :field="points!" />
          <FieldInput :field="helocAmount!" />
          <FieldInput :field="helocRate!" />
        </template>
        <FieldInput :field="capex!" />
      </div>
    </PageSection>
  </section>
</template>

<style scoped>
.mode { border: 0; padding: 0; margin: 0 0 var(--space-4); }
legend { font-weight: 600; }
.radio { display: block; margin: var(--space-1) 0; }
.hint { color: var(--color-text-muted); }
</style>
