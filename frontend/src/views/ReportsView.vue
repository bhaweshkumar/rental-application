<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { listEvaluations, type EvaluationSummary } from '@/api/client'
import { formatTimestamp } from '@/format'
import { STRATEGY_LABELS } from '@/steps'

// REQ-1502: one list request; the analysis date comes from latest_analysis_at, never from per-deal calls.
const items = ref<EvaluationSummary[]>([])
const loading = ref(true)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    items.value = (await listEvaluations()).items
  } catch {
    error.value = 'Could not load your deals.'
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<template>
  <h1 tabindex="-1">Reports</h1>
  <p>Pick a deal to open a print-ready report. Use your browser's Print dialog to save it as a PDF.</p>
  <p v-if="loading" role="status">Loading…</p>
  <template v-else-if="error">
    <p role="alert">{{ error }}</p>
    <button type="button" @click="load">Retry</button>
  </template>
  <p v-else-if="!items.length" data-testid="reports-empty">
    You have no deals yet. <RouterLink to="/app/deals/new">New analysis</RouterLink>
  </p>
  <div v-else class="table-wrap">
    <table data-testid="reports-table">
      <caption class="sr-only">Deals and their last saved analysis</caption>
      <thead>
        <tr><th scope="col">Deal</th><th scope="col">Address</th><th scope="col">Strategy</th><th scope="col">Last analysis</th><th scope="col">Report</th></tr>
      </thead>
      <tbody>
        <tr v-for="d in items" :key="d.id">
          <th scope="row">{{ d.name }}</th>
          <td>{{ d.address || 'Not provided' }}</td>
          <td>{{ STRATEGY_LABELS[d.strategy ?? 'ltr'] ?? d.strategy }}</td>
          <td>{{ d.latest_analysis_at ? formatTimestamp(d.latest_analysis_at) : 'No analysis yet' }}</td>
          <td>
            <RouterLink v-if="d.latest_analysis_at" class="open" :to="`/app/reports/${encodeURIComponent(d.id)}`">
              Open report<span class="sr-only"> for {{ d.name }}</span>
            </RouterLink>
            <span v-else>Not available</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
/* The wrapper scrolls on its own, so the page never scrolls sideways. */
.table-wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: var(--space-2) var(--space-3); border-bottom: var(--border); }
.open { display: inline-flex; align-items: center; min-height: var(--target-min); min-width: var(--target-min); }
</style>
