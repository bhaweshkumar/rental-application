<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { onMounted, ref, watch } from 'vue'

import { ApiError, createDealTask, listDealTasks, type DealTask } from '@/api/client'
import TaskItem from '@/components/TaskItem.vue'

// REQ-2715: always editable, also on an archived deal (D6), so it sits outside the read-only fieldset.
const props = defineProps<{ dealId: string }>()
const tasks = ref<DealTask[]>([])
const title = ref('')
const due = ref('')
const message = ref('')

async function load() {
  try {
    tasks.value = (await listDealTasks(props.dealId)).items
  } catch (e) {
    message.value = e instanceof ApiError ? e.message : 'Could not load tasks.'
  }
}
async function add() {
  if (!title.value.trim()) {
    message.value = 'Enter a task title.'
    return
  }
  try {
    await createDealTask(props.dealId, { title: title.value, due_on: due.value || null })
    title.value = due.value = message.value = ''
    await load()
  } catch (e) {
    message.value = e instanceof ApiError ? e.message : 'Could not add the task.'
  }
}
onMounted(load)
watch(() => props.dealId, load)
</script>

<template>
  <section class="tasks" aria-labelledby="tasks-title" data-testid="tasks-panel">
    <h2 id="tasks-title">Follow-up tasks</h2>
    <form class="add" @submit.prevent="add">
      <label>Task title <InputText v-model="title" maxlength="200" /></label>
      <label>Due date <InputText v-model="due" type="date" /></label>
      <Button type="submit" label="Add task" size="small" />
    </form>
    <p v-if="message" role="alert">{{ message }}</p>
    <p v-if="tasks.length === 0">No tasks yet.</p>
    <ul class="list">
      <TaskItem v-for="t in tasks" :key="t.id" :task="t" full @changed="load" @error="message = $event" />
    </ul>
  </section>
</template>

<style scoped>
.tasks { margin-top: var(--space-5, 2rem); }
.add { display: flex; flex-wrap: wrap; gap: var(--space-3); align-items: end; }
.list { list-style: none; padding: 0; margin: 0; }
</style>
