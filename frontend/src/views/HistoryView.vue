<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import { ApiError, listHistory, type HistoryItem } from '@/api/client'
import { assessmentLabel, DECISION_LABELS, formatTimestamp } from '@/format'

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
  <p v-else-if="!items.length">No saved analyses or decisions yet. Save an analysis from the Analysis step.</p>
  <ul v-else class="records">
    <li v-for="item in items" :key="item.id">
      <router-link :to="{ name: 'analysis-snapshot', params: { id, kind: item.kind, recordId: item.id } }">
        {{ label(item) }}
      </router-link>
      <span> · {{ formatTimestamp(item.created_at) }} · {{ assessmentLabel(item.status) }}</span>
      <span v-if="item.outdated" class="outdated"> · Outdated: inputs changed since this record was made</span>
    </li>
  </ul>
  <Button v-if="next !== null" type="button" label="Load more" severity="secondary" :disabled="loading" @click="load(next!)" />
</template>

<style scoped>
.records { list-style: none; padding: 0; display: grid; gap: 0.5rem; }
.outdated { color: #92400e; }
</style>
