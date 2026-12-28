<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import type { CompsAccepted } from '@/api/client'
import { formatCurrencyWhole } from '@/format'
import { useEvaluationStore } from '@/stores/evaluation'

// REQ-1805: link to the comps screen, and the provenance label while ARV still equals the accepted value (D16).
const store = useEvaluationStore()
const router = useRouter() // undefined where no router is installed (unit mounts); the plain href still works
const href = computed(() => `/app/deals/${encodeURIComponent(String(store.id))}/comps`)
const go = (e: Event) => {
  if (!router) return
  e.preventDefault()
  void router.push({ name: 'deal-comps', params: { id: String(store.id) } })
}
const usd = (n: number) => formatCurrencyWhole(n) ?? ''

const label = computed(() => {
  const d = store.draft as { comps_accepted?: CompsAccepted | null; value_add?: { arv?: number | null } }
  const a = d.comps_accepted
  if (!a || d.value_add?.arv !== a.arv) return ''
  return `From ${a.comp_count} manual comps (range ${usd(a.low)} to ${usd(a.high)})`
})
</script>

<template>
  <small class="field-help">
    <a :href="href" data-testid="arv-comps-link" @click="go">Estimate ARV from comps</a>
  </small>
  <small v-if="label" class="field-help" data-testid="arv-comps-label">{{ label }}</small>
</template>
