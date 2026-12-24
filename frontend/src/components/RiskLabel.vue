<script setup lang="ts">
// Renders results.market risk fields; the label is an assumption, never a numeric score.
defineProps<{ market: { risk_label?: string; risk_as_of?: string; risk_source?: string } }>()
</script>

<template>
  <p data-testid="risk-label">
    <strong>Landlord-flexibility risk: {{ market.risk_label ?? 'Unknown' }}</strong>
    <template v-if="market.risk_as_of"> (as of {{ market.risk_as_of }})</template>
    <template v-if="market.risk_source">. Source: {{ market.risk_source }}</template>
    <br />
    <small data-testid="risk-disclaimer">This is an assumption, not a legal fact, lender decision, or guarantee.</small>
  </p>
</template>
