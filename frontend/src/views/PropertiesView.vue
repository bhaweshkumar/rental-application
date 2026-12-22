<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'

import { ApiError } from '@/api/client'
import { useEvaluationsStore } from '@/stores/evaluations'

const store = useEvaluationsStore()
const actionError = ref<string | null>(null)
const busyId = ref<string | null>(null)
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
</script>

<template>
  <h1>My Properties</h1>

  <Message v-if="store.error" severity="error" role="alert">
    Could not load your evaluations: {{ store.error }}
    <Button label="Retry" size="small" :loading="store.loading" @click="store.load()" />
  </Message>
  <p v-else-if="!store.loaded" role="status">Loading...</p>
  <template v-else>
    <Message v-if="actionError" severity="error" role="alert">{{ actionError }}</Message>
    <p v-if="store.items.length === 0">No evaluations yet. <RouterLink to="/evaluate/new">Evaluate a property</RouterLink>.</p>
    <ul v-else>
      <li v-for="item in store.items" :key="item.id">
        <strong>{{ item.name }}</strong>
        <span v-if="item.address"> - {{ item.address }}</span>
        - {{ item.complete ? 'Complete' : 'Incomplete' }}
        <RouterLink :to="`/evaluations/${item.id}/${item.current_step}`" :aria-label="`Resume ${item.name}`">Resume</RouterLink>
        <Button
          label="Duplicate"
          size="small"
          severity="secondary"
          :aria-label="`Duplicate ${item.name}`"
          :loading="busyId === item.id"
          :disabled="busyId !== null"
          @click="duplicate(item.id)"
        />
      </li>
    </ul>
  </template>
</template>
