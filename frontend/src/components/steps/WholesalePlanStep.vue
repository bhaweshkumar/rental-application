<script setup lang="ts">
import FieldInput from '@/components/FieldInput.vue'
import PageSection from '@/components/ui/PageSection.vue'
import { FIELDS, WHOLESALE_CRITERIA_FIELDS } from '@/stepFields'

const [arv, repairs, fee, marketing, closing] = FIELDS.wholesale
</script>

<template>
  <section aria-labelledby="step-title">
    <p>What the property is worth after repairs, what you expect to charge, and what it costs you to market and close the assignment. The contract price is the purchase price on the Property step. Values are estimates for decision support.</p>
    <PageSection title="Value and repairs" id="value">
      <div class="form-grid">
        <FieldInput :field="arv!" />
        <FieldInput :field="repairs!" />
      </div>
    </PageSection>

    <PageSection title="Fee and costs" id="fee">
      <div class="form-grid">
        <FieldInput :field="fee!" />
        <FieldInput :field="marketing!" />
        <FieldInput :field="closing!" />
      </div>
    </PageSection>

    <PageSection title="Criteria" id="crit" data-testid="wholesale-criteria">
      <p>Benchmarks the verdict uses. Defaults are labeled assumptions until you confirm a value. The spread must also cover the assignment fee.</p>
      <div class="form-grid">
        <FieldInput v-for="f in WHOLESALE_CRITERIA_FIELDS" :key="f.key" :field="f" />
      </div>
    </PageSection>
  </section>
</template>
