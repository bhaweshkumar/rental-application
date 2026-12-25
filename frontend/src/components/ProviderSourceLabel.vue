<script setup lang="ts">
import { computed } from 'vue'

import type { ProviderSource, ProviderSourceKey } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'

const props = defineProps<{ group: string | null; fieldKey: string }>()
const store = useEvaluationStore()

const GROUP: Record<ProviderSourceKey, string> = {
  sq_ft: 'property', year_built: 'property', asset_type: 'property', monthly_rent: 'income', annual_property_taxes: 'expenses', arv: 'value_add',
}
const usd = (n: number) => n.toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 })

// Shown only while the field still holds the applied value; an edit hides it at once (REQ-523, REQ-528).
const text = computed(() => {
  const key = props.fieldKey as ProviderSourceKey
  if (GROUP[key] !== props.group) return ''
  const d = store.draft as Record<string, Record<string, unknown> | undefined>
  const entry = (d.provider_sources as Record<string, ProviderSource | undefined> | undefined)?.[key]
  if (!entry || d[GROUP[key]]?.[key] !== entry.value) return ''
  const range = typeof entry.range_low === 'number' && typeof entry.range_high === 'number' ? `, range ${usd(entry.range_low)} to ${usd(entry.range_high)}` : ''
  return `RentCast, ${entry.retrieved_at.slice(0, 10)}${range}`
})
</script>

<template>
  <small v-if="text" class="field-help" :data-testid="`source-${fieldKey}`">Source: {{ text }}</small>
</template>
