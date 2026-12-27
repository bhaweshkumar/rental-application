<script setup lang="ts">
import { computed } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import PageSection from '@/components/ui/PageSection.vue'
import ProviderSuggestions from '@/components/steps/ProviderSuggestions.vue'
import RiskLabel from '@/components/RiskLabel.vue'
import { useEvaluationStore } from '@/stores/evaluation'
import { FIELDS } from '@/stepFields'
import type { LeadDetails } from '@/api/client'

const store = useEvaluationStore()
const lead = computed(() => store.inputs.lead as LeadDetails | undefined)
const market = computed(() => (store.results as { market?: { risk_label?: string } }).market)
</script>

<template>
  <section aria-labelledby="step-title">
    <p>Facts about the property and the purchase. Values are estimates for decision support.</p>
    <PageSection title="Property facts" id="property-facts">
      <div class="fields">
        <template v-for="f in FIELDS.property" :key="f.key">
          <FieldInput :field="f" />
          <div v-if="f.key === 'state' && market" class="full"><RiskLabel :market="market" /></div>
        </template>
      </div>
    </PageSection>
    <section v-if="lead" aria-labelledby="lead-h" data-testid="lead-details">
      <h3 id="lead-h">Lead details</h3>
      <p>Received by webhook. Sender-supplied and unverified; read-only.</p>
      <dl>
        <dt>Received</dt><dd>{{ lead.received_at }}</dd>
        <template v-if="lead.contact_name"><dt>Contact name</dt><dd>{{ lead.contact_name }}</dd></template>
        <template v-if="lead.contact_phone"><dt>Contact phone</dt><dd>{{ lead.contact_phone }}</dd></template>
        <template v-if="lead.notes"><dt>Notes</dt><dd>{{ lead.notes }}</dd></template>
      </dl>
    </section>
    <ProviderSuggestions />
  </section>
</template>

<style scoped>
.fields {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  column-gap: var(--space-6);
}
.full {
  grid-column: 1 / -1;
}

@media (min-width: 1000px) {
  .fields {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
