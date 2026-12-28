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
// Wholesale: the purchase price is the contract price, and rent-ready repairs do not apply (REQ-1008 note).
// Multifamily (D11) hides it too. Short-term rental: the furnishing cost is the setup input, so rent-ready repairs are hidden (D6, REQ-1211).
const fields = computed(() =>
  store.strategy === 'wholesale'
    ? FIELDS.property.filter((f) => f.key !== 'rent_ready_repairs').map((f) => (f.key === 'purchase_price' ? { ...f, label: 'Contract price' } : f))
    : store.strategy === 'str' || store.strategy === 'multifamily'
      ? FIELDS.property.filter((f) => f.key !== 'rent_ready_repairs')
      : FIELDS.property,
)
const market = computed(() => (store.results as { market?: { risk_label?: string } }).market)
</script>

<template>
  <section aria-labelledby="step-title">
    <p>Facts about the property and the purchase. Values are estimates for decision support.</p>
    <PageSection title="Property facts" id="property-facts">
      <div class="form-grid">
        <template v-for="f in fields" :key="f.key">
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

