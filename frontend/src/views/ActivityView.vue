<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import { ApiError, listActivity, type ActivityItem } from '@/api/client'
import { formatTimestamp, statusLabel } from '@/format'

const route = useRoute()
const id = String(route.params.id)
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
  loading.value = true
  error.value = ''
  try {
    const page = await listActivity(id, offset)
    items.value = offset === 0 ? page.items : [...items.value, ...page.items]
    next.value = page.next_offset
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not load activity.'
  } finally {
    loading.value = false
  }
}

// Status changes have no record page; the other events link to their snapshot or decision.
const linkFor = (e: ActivityItem) =>
  e.source_record_id && e.event_type === 'analysis_saved'
    ? { name: 'analysis-snapshot', params: { id, kind: 'analysis', recordId: e.source_record_id } }
    : e.source_record_id && e.event_type === 'decision_recorded'
      ? { name: 'analysis-snapshot', params: { id, kind: 'decision', recordId: e.source_record_id } }
      : null

onMounted(() => load())
</script>

<template>
  <h1 tabindex="-1">Activity</h1>
  <EvaluationTabs current="activity" :id="id" />
  <p v-if="loading && !items.length" role="status">Loading activity…</p>
  <div v-else-if="error" role="alert">
    <p>{{ error }}</p>
    <Button type="button" label="Try again" severity="secondary" @click="load()" />
  </div>
  <p v-else-if="!items.length">No activity yet.</p>
  <ul v-else class="events">
    <li v-for="e in items" :key="e.id">
      {{ LABELS[e.event_type] }}<template v-if="e.event_type === 'status_changed'">: {{ statusLabel(e.old_status) }} to {{ statusLabel(e.new_status) }}</template> · {{ formatTimestamp(e.created_at) }}
      <router-link v-if="linkFor(e)" :to="linkFor(e)!">Open</router-link>
    </li>
  </ul>
  <Button v-if="next !== null" type="button" label="Load more" severity="secondary" :disabled="loading" @click="load(next!)" />
</template>

<style scoped>
.events { list-style: none; padding: 0; display: grid; gap: 0.5rem; }
</style>
