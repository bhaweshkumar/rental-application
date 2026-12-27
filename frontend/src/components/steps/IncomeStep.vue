<script setup lang="ts">
import PageSection from '@/components/ui/PageSection.vue'
import { computed } from 'vue'
import Button from 'primevue/button'

import FieldInput from '@/components/FieldInput.vue'
import { FIELDS } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

const store = useEvaluationStore()
const [rent, other, vacancy] = FIELDS.income
const isOverride = computed(() => (store.draft.income as { vacancy_is_override?: boolean } | undefined)?.vacancy_is_override === true)
const source = computed(() => (isOverride.value ? 'Your override' : 'Market default (from state and market phase)'))
</script>

<template>
  <section aria-labelledby="step-title">
    <p>Expected rent and other income. Vacancy applies to rent plus other income.</p>
    <PageSection title="Income" id="income">
      <div class="form-grid">
        <FieldInput :field="rent!" />
        <FieldInput :field="other!" hint="Assumed $0 until entered; you can edit it." />
        <FieldInput :field="vacancy!" :also-set="{ vacancy_is_override: true }" />
        <p class="full" data-testid="vacancy-source">Vacancy source: <strong>{{ source }}</strong></p>
        <Button
          v-if="isOverride"
          class="full"
          type="button"
          label="Reset to market default"
          severity="secondary"
          @click="store.setInput('income', 'vacancy_is_override', false)"
        />
      </div>
    </PageSection>
  </section>
</template>
