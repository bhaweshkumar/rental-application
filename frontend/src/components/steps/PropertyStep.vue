<script setup lang="ts">
import { computed } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import ProviderSuggestions from '@/components/steps/ProviderSuggestions.vue'
import RiskLabel from '@/components/RiskLabel.vue'
import { useEvaluationStore } from '@/stores/evaluation'
import { FIELDS } from '@/stepFields'

const store = useEvaluationStore()
const market = computed(() => (store.results as { market?: { risk_label?: string } }).market)
</script>

<template>
  <section aria-labelledby="step-title">
    <p>Facts about the property and the purchase. Values are estimates for decision support.</p>
    <template v-for="f in FIELDS.property" :key="f.key">
      <FieldInput :field="f" />
      <RiskLabel v-if="f.key === 'state' && market" :market="market" />
    </template>
    <ProviderSuggestions />
  </section>
</template>
