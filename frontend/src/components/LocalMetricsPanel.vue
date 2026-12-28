<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'

import { ApiError, getLocalMetrics, type LocalMonthMetrics } from '@/api/client'

const data = ref<Record<string, LocalMonthMetrics> | null>(null)
const error = ref('')
const loading = ref(false)
const months = computed(() => Object.entries(data.value ?? {}).sort(([a], [b]) => (a < b ? 1 : -1)))
const recorded = (m: LocalMonthMetrics) => m.pursue + m.pass + m.investigate_further

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await getLocalMetrics()
  } catch (e) {
    data.value = null // never show zeros for an unavailable result
    error.value = e instanceof ApiError ? e.message : 'Could not load decision counts.'
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<template>
  <section aria-labelledby="metrics-h" data-testid="local-metrics">
    <h2 id="metrics-h">Decisions by month</h2>
    <p>
      Counts from this installation only, by UTC month recorded. Decisions with visible gaps are counted separately
      from complete pursue/pass decisions; a decision with unknown completeness is in neither count. These counts are
      not a verified count of unique investors.
    </p>
    <div v-if="error" role="alert" data-testid="metrics-error">
      <p>Could not load decision counts: {{ error }}</p>
      <Button type="button" label="Retry" size="small" severity="secondary" :loading="loading" @click="load" />
    </div>
    <p v-else-if="!data" role="status">Loading decision counts...</p>
    <p v-else-if="months.length === 0" data-testid="metrics-empty">No decisions recorded yet.</p>
    <table v-else>
      <caption class="sr-only">Decisions recorded per UTC month</caption>
      <thead>
        <tr>
          <th scope="col">Month (UTC)</th>
          <th scope="col">Decisions recorded</th>
          <th scope="col">Pursue</th>
          <th scope="col">Pass</th>
          <th scope="col">Investigate further</th>
          <th scope="col">Complete decisions (pursue or pass)</th>
          <th scope="col">Decisions with gaps</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="[month, m] in months" :key="month" :data-testid="`metrics-${month}`">
          <th scope="row">{{ month }}</th>
          <td>{{ recorded(m) }}</td>
          <td>{{ m.pursue }}</td>
          <td>{{ m.pass }}</td>
          <td>{{ m.investigate_further }}</td>
          <td>{{ m.complete_decisions }}</td>
          <td>{{ m.decisions_with_gaps }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<style scoped>
th, td { padding: var(--space-1) var(--space-3); text-align: left; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
