<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import { ApiError, PIPELINE_STATUSES, type EvaluationSummary, type PipelineStatus } from '@/api/client'
import { useUndoToast } from '@/composables/useUndoToast'
import { statusLabel } from '@/format'
import { STRATEGY_LABELS } from '@/steps'
import { useEvaluationsStore } from '@/stores/evaluations'
import { useLeadNotificationsStore } from '@/stores/leadNotifications'
import { matchesText } from '@/tableUtils'

const store = useEvaluationsStore()
const toast = useUndoToast()
const leads = useLeadNotificationsStore()
const route = useRoute()
const router = useRouter()
// REQ-806: the New filter mirrors ?leads=new so the bell can deep-link to it.
const newOnly = ref(route.query.leads === 'new')
watch(() => route.query.leads, (v) => (newOnly.value = v === 'new'))
function toggleNew() {
  newOnly.value = !newOnly.value
  const query = { ...route.query, leads: newOnly.value ? 'new' : undefined }
  void router.replace({ query })
}
const markingAll = ref(false)
const unreadLeads = computed(() => store.counts.unread_leads ?? 0)
const actionError = ref<string | null>(null)
const busyId = ref<string | null>(null)
const announcement = ref('')
onMounted(() => store.load())

async function duplicate(id: string) {
  actionError.value = null
  busyId.value = id
  try {
    await store.duplicate(id)
    void leads.refresh()
  } catch (e) {
    actionError.value = e instanceof ApiError ? e.message : 'Could not duplicate.'
  } finally {
    busyId.value = null
  }
}

const statusOf = (i: EvaluationSummary): PipelineStatus => i.status ?? 'analysis'
// REQ-1302: search and Strategy filter apply across all sections and combine with the New filter.
const search = ref('')
const strategyFilter = ref('')
const strategyOf = (i: EvaluationSummary) => i.strategy ?? 'ltr'
const strategyLabel = (i: EvaluationSummary) => STRATEGY_LABELS[strategyOf(i)] ?? strategyOf(i)
const sections = computed(() =>
  PIPELINE_STATUSES.map((status) => ({
    status,
    items: store.items
      .filter(
        (i) =>
          statusOf(i) === status &&
          (!newOnly.value || i.lead_unread) &&
          (!strategyFilter.value || strategyOf(i) === strategyFilter.value) &&
          matchesText(search.value, i.name, i.address),
      )
      .map((i) => ({ ...i, strategyLabel: strategyLabel(i) })),
  })),
)

// The toast shows whatever Error message this throws, so API failures keep their own text.
async function undoCall(call: () => Promise<void>, fallback: string) {
  try {
    await call()
  } catch (e) {
    throw new Error(e instanceof ApiError ? e.message : fallback)
  }
}

// The select is controlled by the item's status, so a failed change leaves the old value (reset below for the DOM).
async function changeStatus(item: EvaluationSummary, ev: Event) {
  const el = ev.target as HTMLSelectElement
  const status = el.value as PipelineStatus
  actionError.value = null
  announcement.value = ''
  busyId.value = item.id
  try {
    await store.setStatus(item.id, status)
    void leads.refresh()
    // The PATCH succeeded; if the reload failed, the load-error message below is shown instead.
    if (store.error) return
    const from = statusOf(item)
    announcement.value = `${item.name} moved from ${statusLabel(from)} to ${statusLabel(status)}.`
    toast.show(`${item.name} moved to ${statusLabel(status)}.`, async () => {
      await undoCall(() => store.setStatus(item.id, from), 'Could not change status.')
      return `${item.name} moved back to ${statusLabel(from)}.`
    })
  } catch (e) {
    el.value = statusOf(item)
    actionError.value = e instanceof ApiError ? e.message : 'Could not change status.'
  } finally {
    busyId.value = null
  }
  // The row moved sections, so its select was re-created: put keyboard focus back on it.
  await nextTick()
  document.querySelector<HTMLElement>(`[data-testid="status-${item.id}"]`)?.focus()
}

// aria-disabled (not disabled) so keyboard focus stays on the button through the busy state.
async function markAllSeen() {
  if (markingAll.value || unreadLeads.value === 0) return
  actionError.value = null
  announcement.value = ''
  markingAll.value = true
  try {
    const { marked, failed } = await leads.markAllSeen()
    // Announce first: a failed reload shows its own load error and must not hide that marking worked.
    announcement.value =
      `${marked} ${marked === 1 ? 'lead' : 'leads'} marked seen.` +
      (failed > 0 ? ` ${failed} could not be marked and stay new. Try again.` : '')
    if (failed > 0) actionError.value = `${failed} ${failed === 1 ? 'lead' : 'leads'} could not be marked seen.`
    await store.load(store.archived)
  } catch (e) {
    actionError.value = e instanceof ApiError ? e.message : 'Could not mark leads seen.'
  } finally {
    markingAll.value = false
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
    void leads.refresh()
    announcement.value = value ? `${name} archived.` : `${name} restored to your active evaluations.`
    toast.show(announcement.value, async () => {
      await undoCall(() => store.setArchived(id, !value), `Could not ${value ? 'unarchive' : 'archive'}.`)
      return !value ? `${name} archived.` : `${name} restored to your active evaluations.`
    })
  } catch (e) {
    actionError.value = e instanceof ApiError ? e.message : `Could not ${value ? 'archive' : 'unarchive'}.`
  } finally {
    busyId.value = null
  }
}
</script>

<template>
  <h1>Deals</h1>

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
    <p v-if="!store.archived" class="lead-actions">
      <Button
        :label="`New (${unreadLeads})`"
        size="small"
        severity="secondary"
        data-testid="new-filter"
        :aria-pressed="newOnly"
        @click="toggleNew"
      />
      <Button
        :label="markingAll ? 'Marking...' : 'Mark all seen'"
        size="small"
        severity="secondary"
        data-testid="mark-all-seen"
        :aria-disabled="markingAll || unreadLeads === 0"
        :aria-busy="markingAll ? 'true' : undefined"
        @click="markAllSeen"
      />
    </p>
    <p><RouterLink to="/app/deals/compare">Compare evaluations</RouterLink> | <RouterLink to="/app/deals/import">Import from CRM</RouterLink></p>
    <h2>{{ store.archived ? 'Archived evaluations (read-only)' : 'Active evaluations' }}</h2>
    <p v-if="store.items.length === 0 && store.archived">No archived evaluations.</p>
    <p v-else-if="store.items.length === 0">No evaluations yet. <RouterLink to="/app/deals/new">Evaluate a property</RouterLink>.</p>
    <template v-else>
      <p class="table-filters">
        <label>
          Search evaluations
          <InputText v-model="search" size="small" type="search" data-testid="deals-search" placeholder="Name or address" />
        </label>
        <label>
          Strategy
          <select v-model="strategyFilter" data-testid="deals-strategy-filter">
            <option value="">All strategies</option>
            <option v-for="(label, key) in STRATEGY_LABELS" :key="key" :value="key">{{ label }}</option>
          </select>
        </label>
      </p>
      <section v-for="sec in sections" :key="sec.status" :data-testid="`section-${sec.status}`">
        <h3 class="section-heading">{{ statusLabel(sec.status) }} ({{ sec.items.length }})</h3>
        <p v-if="sec.items.length === 0 && newOnly">No new leads in {{ statusLabel(sec.status) }}.</p>
        <p v-else-if="sec.items.length === 0">No evaluations in {{ statusLabel(sec.status) }}.</p>
        <DataTable v-else :value="sec.items" data-key="id" :pt="{ table: { 'aria-label': `${statusLabel(sec.status)} evaluations` } }">
          <Column field="name" header="Evaluation" sortable>
            <template #body="{ data: item }">
              <strong>{{ item.name }}</strong>
              <span v-if="item.lead_received_at" class="lead-tag" data-testid="lead-tag"> [Lead]</span>
              <strong v-if="item.lead_unread" class="new-marker" data-testid="new-marker"> New</strong>
              <span v-if="item.address" class="address">{{ item.address }}</span>
            </template>
          </Column>
          <Column field="strategyLabel" header="Strategy" sortable>
            <template #body="{ data: item }">
              <span class="chip chip-info" data-testid="strategy-label">{{ item.strategyLabel }}</span>
            </template>
          </Column>
          <Column header="State">
            <template #body="{ data: item }">
              <strong v-if="store.archived" class="chip chip-neutral">Archived</strong>
              <span class="chip" :class="item.complete ? 'chip-success' : 'chip-warning'">{{ item.complete ? 'Complete' : 'Incomplete' }}</span>
            </template>
          </Column>
          <Column header="Status">
            <template #body="{ data: item }">
              <span v-if="store.archived">Status: {{ statusLabel(statusOf(item)) }}</span>
              <select
                v-else
                :data-testid="`status-${item.id}`"
                :aria-label="`Status of ${item.name}`"
                :value="statusOf(item)"
                :disabled="busyId === item.id"
                @change="changeStatus(item, $event)"
              >
                <option v-for="st in PIPELINE_STATUSES" :key="st" :value="st">{{ statusLabel(st) }}</option>
              </select>
            </template>
          </Column>
          <Column header="Actions">
            <template #body="{ data: item }">
              <RouterLink v-if="!store.archived" class="row-link" :to="`/app/deals/${item.id}/${item.current_step}`" :aria-label="`Resume ${item.name}`">Resume</RouterLink>
              <RouterLink v-else class="row-link" :to="`/app/deals/${item.id}/history`" :aria-label="`View history of ${item.name}`">View history (read-only)</RouterLink>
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
            </template>
          </Column>
        </DataTable>
      </section>
    </template>
  </template>
</template>

<style scoped>
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.row-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: var(--target-min);
  min-width: var(--target-min);
}
.address {
  display: block;
  color: var(--color-text-muted);
}
.table-filters label {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  margin-right: var(--space-4);
}
.section-heading {
  position: sticky;
  top: 0;
  z-index: 1;
  margin: 0;
  padding: var(--space-2) 0;
  background: var(--p-surface-50);
  font-size: var(--text-md);
}
.new-marker {
  color: var(--status-danger-text);
}
</style>
