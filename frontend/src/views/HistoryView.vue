<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import InputText from 'primevue/inputtext'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import { ApiError, listHistory, type HistoryItem } from '@/api/client'
import { assessmentLabel, DECISION_LABELS, formatTimestamp } from '@/format'
import { matchesText, sortTime } from '@/tableUtils'

const route = useRoute()
const id = ref(String(route.params.id))
const items = ref<HistoryItem[]>([])
const next = ref<number | null>(null)
const loading = ref(true)
const error = ref('')

async function load(offset = 0) {
  loading.value = true
  error.value = ''
  try {
    const page = await listHistory(id.value, offset)
    items.value = offset === 0 ? page.items : [...items.value, ...page.items]
    next.value = page.next_offset
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not load history.'
  } finally {
    loading.value = false
  }
}

const label = (item: HistoryItem) =>
  item.kind === 'decision'
    ? `Decision: ${DECISION_LABELS[item.decision_type ?? ''] ?? 'Decision'}`
    : 'Saved analysis'

// Filter and sort apply to the loaded rows only (D5); the default order is newest first.
const filter = ref('')
const rows = computed(() =>
  items.value
    .map((item) => ({ ...item, ts: sortTime(item.created_at), recordLabel: label(item), assessment: assessmentLabel(item.status) }))
    .filter((r) => matchesText(filter.value, r.recordLabel)),
)

onMounted(() => load())
watch(() => route.params.id, (v) => {
  id.value = String(v)
  void load()
})
</script>

<template>
  <h1 tabindex="-1">History</h1>
  <EvaluationTabs current="history" :id="id" />
  <p v-if="loading && !items.length" role="status">Loading history…</p>
  <div v-else-if="error" role="alert">
    <p>{{ error }}</p>
    <Button type="button" label="Try again" severity="secondary" @click="load()" />
  </div>
  <EmptyState v-else-if="!items.length" title="No saved analyses or decisions yet." description="Save an analysis from the Analysis step." />
  <template v-else>
    <p>
      <label>
        Filter records
        <InputText v-model="filter" size="small" type="search" data-testid="history-filter" />
      </label>
    </p>
    <DataTable :value="rows" data-key="id" sort-field="ts" :sort-order="-1" :pt="{ table: { 'aria-label': 'History' } }">
      <template #empty>No records match the filter.</template>
      <Column header="Record">
        <template #body="{ data: item }">
          <router-link :to="{ name: 'deal-snapshot', params: { id, kind: item.kind, recordId: item.id } }">{{ item.recordLabel }}</router-link>
        </template>
      </Column>
      <Column field="ts" header="Created" sortable>
        <template #body="{ data: item }"><span class="num">{{ formatTimestamp(item.created_at) }}</span></template>
      </Column>
      <Column field="assessment" header="Assessment" sortable />
      <Column header="Outdated">
        <template #body="{ data: item }">
          <span v-if="item.outdated" class="outdated">Outdated: inputs changed since this record was made</span>
        </template>
      </Column>
    </DataTable>
    <p v-if="next !== null">Sorting and filtering apply to loaded rows</p>
  </template>
  <Button v-if="next !== null" type="button" label="Load more" severity="secondary" :disabled="loading" @click="load(next!)" />
</template>

<style scoped>
.outdated { color: var(--status-warning-text); }
</style>
