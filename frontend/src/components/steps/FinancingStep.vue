<script setup lang="ts">
import { computed } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import { FIELDS } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

const store = useEvaluationStore()
const [mode, ltv, down, rate, term, closing] = FIELDS.financing
const byLtv = computed(() => ((store.draft.financing as { mode?: string } | undefined)?.mode ?? 'LTV %') !== 'Down Payment $')
</script>

<template>
  <section aria-labelledby="step-title">
    <p>
      Conventional mortgage financing only. Financing availability depends on the property and the borrower;
      this tool does not check eligibility.
    </p>
    <FieldInput :field="mode!" />
    <FieldInput v-if="byLtv" :field="ltv!" />
    <FieldInput v-else :field="down!" />
    <FieldInput :field="rate!" />
    <FieldInput :field="term!" />
    <FieldInput :field="closing!" />
  </section>
</template>
