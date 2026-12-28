<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { ApiError, completeTask, deleteTask, reopenTask, snoozeTask, unsnoozeTask, updateTask, type DealTask, type InboxTask } from '@/api/client'
import { addDays, formatDueDate, localStartOfDayUtc, localToday } from '@/taskDates'

// One task row for the Inbox (complete and snooze) and the deal Tasks panel (all actions).
const props = defineProps<{ task: InboxTask | DealTask; full?: boolean; showDeal?: boolean }>()
const emit = defineEmits<{ changed: [action: string]; error: [message: string] }>()

const done = computed(() => 'status' in props.task && props.task.status === 'done')
const snoozed = computed(() => Boolean(props.task.snoozed_until))
const label = computed(() => ('deal_label' in props.task ? props.task.deal_label : ''))
const snoozing = ref(false)
const editing = ref(false)
const snoozeDate = ref('')
const editTitle = ref('')
const editDue = ref('')

async function run(action: string, fn: () => Promise<unknown>) {
  try {
    await fn()
    snoozing.value = editing.value = false
    emit('changed', action)
  } catch (e) {
    emit('error', e instanceof ApiError ? e.message : 'Could not update the task.')
  }
}
const snoozeTo = (iso: string) => run('snooze', () => snoozeTask(props.task.id, localStartOfDayUtc(iso)))
const snoozeCustom = () => snoozeDate.value && snoozeTo(snoozeDate.value)
function startEdit() {
  editTitle.value = props.task.title
  editDue.value = props.task.due_on ?? ''
  editing.value = true
}
const saveEdit = () => run('edit', () => updateTask(props.task.id, { title: editTitle.value, due_on: editDue.value || null }))
</script>

<template>
  <li class="task" :data-testid="`task-${task.id}`">
    <form v-if="editing" class="edit" @submit.prevent="saveEdit">
      <label>Title <InputText v-model="editTitle" maxlength="200" required /></label>
      <label>Due date <InputText v-model="editDue" type="date" /></label>
      <Button type="submit" :aria-label="`Save ${task.title}`" label="Save" size="small" />
      <Button type="button" @click="editing = false" :aria-label="`Cancel editing ${task.title}`" label="Cancel" severity="secondary" size="small" />
    </form>
    <template v-else>
      <span class="title" :class="{ done }">{{ task.title }}</span>
      <span v-if="showDeal && label" class="deal">
        <RouterLink :to="{ name: 'deal-step', params: { id: task.deal_id, step: 'property' } }">{{ label }}</RouterLink>
      </span>
      <span class="due">{{ formatDueDate(task.due_on) }}</span>
      <span class="actions">
        <Button v-if="!done" type="button" data-action="complete" @click="run('complete', () => completeTask(task.id))" :aria-label="`Complete ${task.title}`" label="Complete" severity="secondary" size="small" />
        <Button v-else type="button" data-action="reopen" @click="run('reopen', () => reopenTask(task.id))" :aria-label="`Reopen ${task.title}`" label="Reopen" severity="secondary" size="small" />
        <Button v-if="!done && !snoozed" type="button" data-action="snooze" :aria-expanded="snoozing" @click="snoozing = !snoozing" :aria-label="`Snooze ${task.title}`" label="Snooze" severity="secondary" size="small" />
        <Button v-if="snoozed" type="button" data-action="unsnooze" @click="run('unsnooze', () => unsnoozeTask(task.id))" :aria-label="`Unsnooze ${task.title}`" label="Unsnooze" severity="secondary" size="small" />
        <template v-if="full">
          <Button type="button" data-action="edit" @click="startEdit" :aria-label="`Edit ${task.title}`" label="Edit" severity="secondary" size="small" />
          <Button type="button" data-action="delete" @click="run('delete', () => deleteTask(task.id))" :aria-label="`Delete ${task.title}`" label="Delete" severity="secondary" size="small" />
        </template>
      </span>
      <span v-if="snoozing" class="snooze" role="group" :aria-label="`Snooze ${task.title}`">
        <Button type="button" @click="snoozeTo(addDays(localToday(), 1))" :aria-label="`Tomorrow for ${task.title}`" label="Tomorrow" severity="secondary" size="small" />
        <Button type="button" @click="snoozeTo(addDays(localToday(), 7))" :aria-label="`Next week for ${task.title}`" label="Next week" severity="secondary" size="small" />
        <label>Snooze until <InputText v-model="snoozeDate" type="date" :min="addDays(localToday(), 1)" /></label>
        <Button type="button" @click="snoozeCustom" :aria-label="`Snooze to date for ${task.title}`" label="Snooze to date" severity="secondary" size="small" />
      </span>
    </template>
  </li>
</template>

<style scoped>
.task { display: flex; flex-wrap: wrap; gap: var(--space-2) var(--space-3); align-items: center; padding: var(--space-2) 0; }
.title { font-weight: 600; }
.done { text-decoration: line-through; }
.due, .deal { color: var(--color-text-muted); }
.actions, .snooze, .edit { display: inline-flex; flex-wrap: wrap; gap: var(--space-2); align-items: center; }
</style>
