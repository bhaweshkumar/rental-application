<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'

import { ApiError } from '@/api/client'
import CrmImport from '@/components/CrmImport.vue'
import { useEvaluationsStore } from '@/stores/evaluations'

const store = useEvaluationsStore()
const actionError = ref<string | null>(null)
const busyId = ref<string | null>(null)
const announcement = ref('')
onMounted(() => store.load())

async function duplicate(id: string) {
  actionError.value = null
  busyId.value = id
  try {
    await store.duplicate(id)
  } catch (e) {
    actionError.value = e instanceof ApiError ? e.message : 'Could not duplicate.'
  } finally {
    busyId.value = null
  }
}

const showArchived = (v: boolean) => {
  announcement.value = ''
  return store.load(v)
}

async function setArchived(id: string, name: string, value: boolean) {
  actionError.value = null
  announcement.value = ''
  busyId.value = id
  try {
    await store.setArchived(id, value)
    announcement.value = value ? `${name} archived.` : `${name} restored to your active evaluations.`
  } catch (e) {
    actionError.value = e instanceof ApiError ? e.message : `Could not ${value ? 'archive' : 'unarchive'}.`
  } finally {
    busyId.value = null
  }
}
</script>

<template>
  <h1>My Properties</h1>

  <Message v-if="store.error" severity="error" role="alert">
    Could not load your evaluations: {{ store.error }}
    <Button label="Retry" size="small" :loading="store.loading" @click="store.load(store.archived)" />
  </Message>
  <p v-else-if="!store.loaded" role="status">Loading...</p>
  <template v-else>
    <Message v-if="actionError" severity="error" role="alert">{{ actionError }}</Message>
    <p class="sr-only" role="status" data-testid="archive-announcement">{{ announcement }}</p>
    <p>
      <Button
        :label="store.archived ? 'Show active evaluations' : 'Show archived evaluations'"
        size="small"
        severity="secondary"
        data-testid="archived-toggle"
        :aria-pressed="store.archived"
        @click="showArchived(!store.archived)"
      />
    </p>
    <p><RouterLink to="/compare">Compare evaluations</RouterLink></p>
    <h2>{{ store.archived ? 'Archived evaluations (read-only)' : 'Active evaluations' }}</h2>
    <p v-if="store.items.length === 0 && store.archived">No archived evaluations.</p>
    <p v-else-if="store.items.length === 0">No evaluations yet. <RouterLink to="/evaluate/new">Evaluate a property</RouterLink>.</p>
    <ul v-else>
      <li v-for="item in store.items" :key="item.id">
        <strong>{{ item.name }}</strong>
        <span v-if="item.address"> - {{ item.address }}</span>
        - <template v-if="store.archived"><strong>Archived</strong> - </template>{{ item.complete ? 'Complete' : 'Incomplete' }}
        <RouterLink v-if="!store.archived" :to="`/evaluations/${item.id}/${item.current_step}`" :aria-label="`Resume ${item.name}`">Resume</RouterLink>
        <RouterLink v-else :to="`/evaluations/${item.id}/history`" :aria-label="`View history of ${item.name}`">View history (read-only)</RouterLink>
        <Button
          label="Duplicate"
          size="small"
          severity="secondary"
          :aria-label="`Duplicate ${item.name}`"
          :loading="busyId === item.id"
          :disabled="busyId !== null"
          @click="duplicate(item.id)"
        />
        <Button
          :label="store.archived ? 'Unarchive' : 'Archive'"
          size="small"
          severity="secondary"
          :data-testid="`${store.archived ? 'unarchive' : 'archive'}-${item.id}`"
          :aria-label="`${store.archived ? 'Unarchive' : 'Archive'} ${item.name}`"
          :disabled="busyId !== null"
          @click="setArchived(item.id, item.name, !store.archived)"
        />
      </li>
    </ul>
  </template>
  <CrmImport @imported="store.load(store.archived)" />
</template>

<style scoped>
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
