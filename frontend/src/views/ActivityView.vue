<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import InputText from 'primevue/inputtext'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import { ApiError, listActivity, type ActivityItem } from '@/api/client'
import { formatTimestamp, statusLabel } from '@/format'
import { matchesText, sortTime } from '@/tableUtils'

const route = useRoute()
const id = ref(String(route.params.id))
const items = ref<ActivityItem[]>([])
const next = ref<number | null>(null)
const loading = ref(true)
const error = ref('')

const LABELS: Record<ActivityItem['event_type'], string> = {
  analysis_saved: 'Saved analysis',
  decision_recorded: 'Recorded decision',
  status_changed: 'Status changed',
}

async function load(offset = 0) {
  const forId = id.value
  loading.value = true
  error.value = ''
  try {
    const page = await listActivity(forId, offset)
    if (forId !== id.value) return // stale: the route moved to another deal
    items.value = offset === 0 ? page.items : [...items.value, ...page.items]
    next.value = page.next_offset
  } catch (e) {
    if (forId !== id.value) return
    error.value = e instanceof ApiError ? e.message : 'Could not load activity.'
  } finally {
    if (forId === id.value) loading.value = false
  }
}

// Status changes have no record page; the other events link to their snapshot or decision.
const linkFor = (e: ActivityItem) =>
  e.source_record_id && e.event_type === 'analysis_saved'
    ? { name: 'deal-snapshot', params: { id: id.value, kind: 'analysis', recordId: e.source_record_id } }
    : e.source_record_id && e.event_type === 'decision_recorded'
      ? { name: 'deal-snapshot', params: { id: id.value, kind: 'decision', recordId: e.source_record_id } }
      : null

const eventText = (e: ActivityItem) =>
  LABELS[e.event_type] + (e.event_type === 'status_changed' ? `: ${statusLabel(e.old_status)} to ${statusLabel(e.new_status)}` : '')
// Filter and sort apply to the loaded rows only (D5); the default order is newest first.
const filter = ref('')
const rows = computed(() => items.value.map((e) => ({ ...e, ts: sortTime(e.created_at), eventText: eventText(e), link: linkFor(e) })).filter((r) => matchesText(filter.value, r.eventText)))

onMounted(() => load())
watch(() => route.params.id, (v) => {
  id.value = String(v)
  items.value = []
  next.value = null
  filter.value = ''
  void load()
})
</script>

<template>
  <h1 tabindex="-1">Activity</h1>
  <EvaluationTabs current="activity" :id="id" />
  <p v-if="loading && !items.length" role="status">Loading activity…</p>
  <div v-else-if="error" role="alert">
    <p>{{ error }}</p>
    <Button type="button" label="Try again" severity="secondary" @click="load()" />
  </div>
  <EmptyState v-else-if="!items.length" title="No activity yet." />
  <template v-else>
    <p>
      <label>
        Filter events
        <InputText v-model="filter" size="small" type="search" data-testid="activity-filter" />
      </label>
    </p>
    <DataTable :value="rows" data-key="id" sort-field="ts" :sort-order="-1" :pt="{ table: { 'aria-label': 'Activity' } }">
      <template #empty>No events match the filter.</template>
      <Column field="eventText" header="Event" />
      <Column field="ts" header="When" sortable>
        <template #body="{ data: e }"><span class="num">{{ formatTimestamp(e.created_at) }}</span></template>
      </Column>
      <Column header="Open">
        <template #body="{ data: e }"><router-link v-if="e.link" :to="e.link">Open</router-link></template>
      </Column>
    </DataTable>
    <p v-if="next !== null">Sorting and filtering apply to loaded rows</p>
  </template>
  <Button v-if="next !== null" type="button" label="Load more" severity="secondary" :disabled="loading" @click="load(next!)" />
</template>

