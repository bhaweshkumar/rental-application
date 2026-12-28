<script setup lang="ts">
import { computed, nextTick, onMounted, ref, useTemplateRef } from 'vue'
import { RouterLink } from 'vue-router'

import { ApiError, getInbox, type Inbox } from '@/api/client'
import TaskItem from '@/components/TaskItem.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { LEADS_PATH } from '@/workspaceNav'
import { localToday } from '@/taskDates'

const inbox = ref<Inbox | null>(null)
const error = ref('')
const root = useTemplateRef<HTMLElement>('root')

// REQ-2713 order: overdue, due today, snoozed, upcoming, then leads.
const GROUPS = [
  ['overdue', 'Overdue'],
  ['due_today', 'Due today'],
  ['snoozed', 'Snoozed'],
  ['upcoming', 'Upcoming (next 14 days)'],
] as const
const sections = computed(() => (inbox.value ? GROUPS.filter(([k]) => inbox.value![k].length > 0) : []))
const empty = computed(() => inbox.value !== null && sections.value.length === 0 && inbox.value.leads.unread === 0)

async function load() {
  try {
    inbox.value = await getInbox(localToday())
    error.value = ''
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not load the inbox.'
  }
}

// REQ-2714: after a task leaves the list, focus the row now at its place, else the section heading.
async function changed(group: string, index: number) {
  await load()
  await nextTick()
  const section = root.value?.querySelector<HTMLElement>(`[data-group="${group}"]`)
  const next = section?.querySelectorAll<HTMLElement>('li')[index]?.querySelector<HTMLElement>('button')
  if (next) next.focus()
  else (section?.querySelector<HTMLElement>('h2') ?? root.value?.querySelector<HTMLElement>('h1'))?.focus()
}
onMounted(load)
</script>

<template>
  <div ref="root">
    <h1 tabindex="-1">Inbox</h1>
    <p class="page-lede">Follow-ups across your deals. Dates are in your local time zone.</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-else-if="inbox === null" role="status">Loading inbox…</p>
    <EmptyState v-else-if="empty" data-testid="inbox-empty" title="Nothing to follow up." />
    <template v-if="inbox">
      <section v-for="[key, title] in sections" :key="key" class="surface-card" :data-group="key" :aria-labelledby="`h-${key}`">
        <h2 :id="`h-${key}`" tabindex="-1">{{ title }}</h2>
        <ul class="list">
          <TaskItem v-for="(t, i) in inbox[key]" :key="t.id" :task="t" show-deal @changed="changed(key, i)" @error="error = $event" />
        </ul>
      </section>
      <section v-if="inbox.leads.unread > 0" class="surface-card" data-testid="inbox-leads" aria-labelledby="h-leads">
        <h2 id="h-leads" tabindex="-1">Leads</h2>
        <p>
          <RouterLink :to="LEADS_PATH">{{ inbox.leads.unread }} new {{ inbox.leads.unread === 1 ? 'lead' : 'leads' }}</RouterLink>
        </p>
      </section>
    </template>
  </div>
</template>

<style scoped>
section { margin-bottom: var(--space-4); }
.list { list-style: none; padding: 0; margin: 0; }
h2:focus-visible { outline: 2px solid currentColor; outline-offset: 2px; }
</style>
