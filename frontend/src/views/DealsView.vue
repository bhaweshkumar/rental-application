<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import InputText from 'primevue/inputtext'
import DataToolbar from '@/components/ui/DataToolbar.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Message from 'primevue/message'

import { ApiError, PIPELINE_STATUSES, convertDealToProperty, type EvaluationSummary, type PipelineStatus } from '@/api/client'
import { useUndoToast } from '@/composables/useUndoToast'
import { statusLabel } from '@/format'
import { STRATEGY_LABELS } from '@/steps'
import { useEvaluationsStore } from '@/stores/evaluations'
import { useLeadNotificationsStore } from '@/stores/leadNotifications'
import { matchesText } from '@/tableUtils'
import {
  MAX_STARS, MAX_VIEWS, nameError, readLayout, readStars, readViews, writeLayout, writeStars, writeViews,
  type Layout, type SavedView,
} from '@/dealsViews'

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

// Phase 31 (REQ-3103): a closed deal becomes a property. An already-converted deal opens its property.
async function convert(item: EvaluationSummary) {
  actionError.value = null
  busyId.value = item.id
  try {
    const p = await convertDealToProperty(item.id)
    await router.push({ name: 'property-detail', params: { propertyId: p.id } })
  } catch (e) {
    const existing = e instanceof ApiError && e.code === 'ALREADY_CONVERTED' ? (e.detail[0] as { property_id?: string } | undefined)?.property_id : undefined
    if (existing) await router.push({ name: 'property-detail', params: { propertyId: existing } })
    else actionError.value = e instanceof ApiError ? e.message : 'Could not convert this deal.'
  } finally {
    busyId.value = null
  }
}
// REQ-1302: search and Strategy filter apply across all sections and combine with the New filter.
const search = ref('')
const strategyFilter = ref('')
const starredOnly = ref(false)
const stars = ref<string[]>(readStars())
const views = ref<SavedView[]>(readViews())
const layout = ref<Layout>(readLayout())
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
          (!starredOnly.value || stars.value.includes(i.id)) &&
          matchesText(search.value, i.name, i.address),
      )
      .map((i) => ({ ...i, strategyLabel: strategyLabel(i) })),
  })),
)

// Phase 20: saved views, stars and layout live in the browser (dealsViews.ts); writes happen only on user action.
const viewStatus = ref('')
const viewNotice = ref('')
const storageFailed = ref(false)
const viewsOpen = ref(false)
const applying = ref(false)
const appliedName = ref<string | null>(null)
const newName = ref('')
const nameMsg = ref('')
const renaming = ref<string | null>(null)
const renameValue = ref('')
const confirmingDelete = ref<string | null>(null)
const starMsg = ref('')
const persisted = (ok: boolean) => {
  if (!ok) storageFailed.value = true
}
const snapshot = (): Omit<SavedView, 'name'> => ({
  search: search.value, strategy: strategyFilter.value, newOnly: newOnly.value, starredOnly: starredOnly.value,
  archived: store.archived, layout: layout.value,
})
const sameAsView = (v: SavedView) => {
  const cur = snapshot()
  return (Object.keys(cur) as (keyof typeof cur)[]).every((k) => cur[k] === v[k])
}
const isDefault = () => sameAsView({ name: '', search: '', strategy: '', newOnly: false, starredOnly: false, archived: false, layout: 'list' })
// D7: derived by comparison, not a flag.
const activeLabel = computed(() => {
  const v = views.value.find((x) => x.name === appliedName.value)
  if (v && sameAsView(v)) return v.name
  return isDefault() ? '' : 'Custom'
})
const starredCount = computed(() => store.items.filter((i) => stars.value.includes(i.id)).length)
const focusLater = async (testid: string) => {
  await nextTick()
  document.querySelector<HTMLElement>(`[data-testid="${testid}"]`)?.focus()
}
function setLayout(l: Layout) {
  layout.value = l
  persisted(writeLayout(l))
}
function saveView() {
  const err = nameError(newName.value, views.value) ?? (views.value.length >= MAX_VIEWS ? `You can save at most ${MAX_VIEWS} views.` : null)
  nameMsg.value = err ?? ''
  if (err) return
  const name = newName.value.trim()
  views.value = [...views.value, { name, ...snapshot() }]
  persisted(writeViews(views.value))
  appliedName.value = name
  newName.value = ''
  viewStatus.value = `View ${name} saved.`
}
async function applyView(v: SavedView) {
  viewNotice.value = ''
  viewStatus.value = ''
  search.value = v.search
  const known = v.strategy === '' || v.strategy in STRATEGY_LABELS
  strategyFilter.value = known ? v.strategy : ''
  if (!known) viewNotice.value = `The saved Strategy "${v.strategy}" no longer exists, so Strategy was set to All strategies.`
  starredOnly.value = v.starredOnly
  setLayout(v.layout)
  if (newOnly.value !== v.newOnly) {
    newOnly.value = v.newOnly
    await router.replace({ query: { ...route.query, leads: v.newOnly ? 'new' : undefined } })
  }
  appliedName.value = v.name
  if (v.archived !== store.archived) {
    applying.value = true
    await store.load(v.archived)
    applying.value = false
    if (store.error) {
      viewStatus.value = `View ${v.name} applied, but the list could not be loaded.`
      return
    }
  }
  viewStatus.value = `View ${v.name} applied.`
}
function startRename(name: string) {
  renaming.value = name
  renameValue.value = name
  nameMsg.value = ''
}
function renameView(old: string) {
  const err = nameError(renameValue.value, views.value, old)
  nameMsg.value = err ?? ''
  if (err) return
  const name = renameValue.value.trim()
  views.value = views.value.map((v) => (v.name === old ? { ...v, name } : v))
  persisted(writeViews(views.value))
  if (appliedName.value === old) appliedName.value = name
  renaming.value = null
  viewStatus.value = `View ${old} renamed to ${name}.`
  void focusLater(`view-rename-${views.value.findIndex((v) => v.name === name)}`)
}
function deleteView(name: string) {
  views.value = views.value.filter((v) => v.name !== name)
  persisted(writeViews(views.value))
  if (appliedName.value === name) appliedName.value = null
  confirmingDelete.value = null
  viewStatus.value = `View ${name} deleted.`
  void focusLater('views-toggle')
}
function toggleStar(id: string) {
  starMsg.value = ''
  if (stars.value.includes(id)) stars.value = stars.value.filter((x) => x !== id)
  else if (stars.value.length >= MAX_STARS) {
    starMsg.value = `You can star at most ${MAX_STARS} deals. Unstar one first.`
    return
  } else stars.value = [...stars.value, id]
  persisted(writeStars(stars.value))
}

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
  <p class="page-lede">Track every evaluation through your pipeline, from analysis to closing.</p>
  <p class="sr-only" role="status" data-testid="view-status">{{ viewStatus }}</p>

  <Message v-if="store.error" severity="error" role="alert">
    Could not load your evaluations: {{ store.error }}
    <Button label="Retry" size="small" :loading="store.loading" @click="store.load(store.archived)" />
  </Message>
  <p v-else-if="!store.loaded" role="status">Loading...</p>
  <template v-else>
    <Message v-if="actionError" severity="error" role="alert">{{ actionError }}</Message>
    <p class="sr-only" role="status" data-testid="archive-announcement">{{ announcement }}</p>
    <div class="top-actions">
      <Button
        :label="store.archived ? 'Show active evaluations' : 'Show archived evaluations'"
        severity="secondary"
        data-testid="archived-toggle"
        :aria-pressed="store.archived"
        @click="showArchived(!store.archived)"
      />
      <Button
        v-if="!store.archived"
        :label="`New (${unreadLeads})`"
        severity="secondary"
        data-testid="new-filter"
        :aria-pressed="newOnly"
        @click="toggleNew"
      />
      <Button
        v-if="!store.archived"
        :label="markingAll ? 'Marking...' : 'Mark all seen'"
        severity="secondary"
        data-testid="mark-all-seen"
        :aria-disabled="markingAll || unreadLeads === 0"
        :aria-busy="markingAll ? 'true' : undefined"
        @click="markAllSeen"
      />
      <RouterLink to="/app/deals/compare" custom v-slot="{ navigate, href }"><Button as="a" :href="href" label="Compare evaluations" severity="secondary" @click="navigate" /></RouterLink>
      <RouterLink to="/app/deals/import" custom v-slot="{ navigate, href }"><Button as="a" :href="href" label="Import from CRM" severity="secondary" @click="navigate" /></RouterLink>
      <RouterLink to="/app/deals/settings" custom v-slot="{ navigate, href }"><Button as="a" :href="href" label="Deal settings" severity="secondary" @click="navigate" /></RouterLink>
    </div>
    <Message v-if="storageFailed" severity="warn" data-testid="storage-warning">Saving views and stars is unavailable in this browser. Your changes last for this visit only.</Message>
    <Message v-if="viewNotice" severity="warn" data-testid="view-notice">{{ viewNotice }}</Message>
    <p>
      <Button
        label="Views"
        severity="secondary"
        data-testid="views-toggle"
        :aria-expanded="viewsOpen"
        aria-controls="views-panel"
        @click="viewsOpen = !viewsOpen"
      />
      <span v-if="activeLabel" class="active-view" data-testid="active-view">View: {{ activeLabel }}</span>
      <span v-if="applying" role="status">Loading...</span>
    </p>
    <div v-if="viewsOpen" id="views-panel" class="views-panel" data-testid="views-panel">
      <p class="table-filters">
        <label>
          View name
          <InputText v-model="newName" size="small" maxlength="80" data-testid="view-name-input" @keydown.enter.prevent="saveView" />
        </label>
        <Button label="Save view" size="small" data-testid="view-save" @click="saveView" />
      </p>
      <p v-if="nameMsg" role="alert" data-testid="view-error">{{ nameMsg }}</p>
      <p v-if="views.length === 0">No saved views yet.</p>
      <ul v-else class="view-list">
        <li v-for="(v, idx) in views" :key="v.name">
          <template v-if="renaming === v.name">
            <label>
              New name for {{ v.name }}
              <InputText v-model="renameValue" size="small" maxlength="80" :data-testid="`view-rename-input-${idx}`" @keydown.enter.prevent="renameView(v.name)" />
            </label>
            <Button label="Save name" size="small" :data-testid="`view-rename-save-${idx}`" @click="renameView(v.name)" />
            <Button label="Cancel" size="small" severity="secondary" @click="renaming = null; focusLater(`view-rename-${idx}`)" />
          </template>
          <template v-else-if="confirmingDelete === v.name">
            <span>Delete view {{ v.name }}?</span>
            <Button label="Delete" size="small" severity="danger" :data-testid="`view-delete-confirm-${idx}`" @click="deleteView(v.name)" />
            <Button label="Cancel" size="small" severity="secondary" @click="confirmingDelete = null; focusLater(`view-delete-${idx}`)" />
          </template>
          <template v-else>
            <strong>{{ v.name }}</strong>
            <Button label="Apply" size="small" :aria-label="`Apply view ${v.name}`" :data-testid="`view-apply-${idx}`" :disabled="applying || store.loading" @click="applyView(v)" />
            <Button label="Rename" size="small" severity="secondary" :aria-label="`Rename view ${v.name}`" :data-testid="`view-rename-${idx}`" @click="startRename(v.name)" />
            <Button label="Delete" size="small" severity="secondary" :aria-label="`Delete view ${v.name}`" :data-testid="`view-delete-${idx}`" @click="confirmingDelete = v.name" />
          </template>
        </li>
      </ul>
    </div>
    <h2>{{ store.archived ? 'Archived evaluations (read-only)' : 'Active evaluations' }}</h2>
    <EmptyState v-if="store.items.length === 0 && store.archived" title="No archived evaluations." />
    <EmptyState v-else-if="store.items.length === 0" title="No evaluations yet" description="Start by evaluating a property.">
      <template #action><RouterLink to="/app/deals/new">Evaluate a property</RouterLink></template>
    </EmptyState>
    <template v-else>
      <DataToolbar class="table-filters">
        <template #search>
        <label>
          Search evaluations
          <InputText v-model="search" type="search" data-testid="deals-search" placeholder="Name or address" />
        </label>
        </template>
        <template #filters>
        <label>
          Strategy
          <select v-model="strategyFilter" class="ui-select" data-testid="deals-strategy-filter">
            <option value="">All strategies</option>
            <option v-for="(label, key) in STRATEGY_LABELS" :key="key" :value="key">{{ label }}</option>
          </select>
        </label>
        <Button
          :label="`Starred (${starredCount})`"
          severity="secondary"
          data-testid="starred-filter"
          :aria-pressed="starredOnly"
          @click="starredOnly = !starredOnly"
        />
        <span class="layout-group" role="group" aria-label="Layout">
          <Button label="List" severity="secondary" data-testid="layout-list" :aria-pressed="layout === 'list'" @click="setLayout('list')" />
          <Button label="Board" severity="secondary" data-testid="layout-board" :aria-pressed="layout === 'board'" @click="setLayout('board')" />
        </span>
        </template>
      </DataToolbar>
      <p v-if="starMsg" role="alert" data-testid="star-message">{{ starMsg }}</p>
      <div
        :class="layout === 'board' ? 'board' : undefined"
        :data-testid="`deals-${layout}`"
        :role="layout === 'board' ? 'region' : undefined"
        :aria-label="layout === 'board' ? 'Deals board' : undefined"
        :tabindex="layout === 'board' ? 0 : undefined"
      >
      <section v-for="sec in sections" :key="sec.status" :data-testid="`section-${sec.status}`">
        <h3 class="section-heading">{{ statusLabel(sec.status) }} ({{ sec.items.length }})</h3>
        <EmptyState v-if="sec.items.length === 0 && starredOnly" :title="`No starred evaluations in ${statusLabel(sec.status)}.`" />
        <EmptyState v-else-if="sec.items.length === 0 && newOnly" :title="`No new leads in ${statusLabel(sec.status)}.`" />
        <EmptyState v-else-if="sec.items.length === 0" :title="`No evaluations in ${statusLabel(sec.status)}.`" />
        <div v-else class="table-wrap" tabindex="0" role="region" :aria-label="`${statusLabel(sec.status)} evaluations scroll area`"><DataTable :value="sec.items" data-key="id" :pt="{ table: { 'aria-label': `${statusLabel(sec.status)} evaluations` } }">
          <Column field="name" header="Evaluation" sortable>
            <template #body="{ data: item }">
              <strong>{{ item.name }}</strong>
              <span v-if="item.lead_received_at" class="lead-tag" data-testid="lead-tag"> [Lead]</span>
              <strong v-if="item.lead_unread" class="new-marker" data-testid="new-marker"> New</strong>
              <span v-if="item.address" class="address">{{ item.address }}</span>
              <Button
                size="small"
                severity="secondary"
                class="star-btn"
                :data-testid="`star-${item.id}`"
                :aria-label="`Star ${item.name}`"
                :aria-pressed="stars.includes(item.id)"
                @click="toggleStar(item.id)"
              >
                <span aria-hidden="true">{{ stars.includes(item.id) ? '★' : '☆' }}</span> Star
              </Button>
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
                class="ui-select"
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
                v-if="!store.archived && statusOf(item) === 'closed'"
                label="Convert to property"
                size="small"
                severity="secondary"
                :data-testid="`convert-${item.id}`"
                :aria-label="`Convert to property: ${item.name}`"
                :disabled="busyId !== null"
                @click="convert(item)"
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
        </DataTable></div>
      </section>
      </div>
    </template>
  </template>
</template>

<style scoped>
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.table-wrap { position: relative; max-width: 100%; overflow-x: auto; } /* relative: keeps sr-only text inside the scroll clip */
.row-link {
  text-decoration: none;
  font-weight: 500;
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
/* Labels wrap at narrow widths so the toolbar never forces page scroll (Phase 13). */
.table-filters label {
  display: inline-flex;
  flex-wrap: wrap;
  max-width: 100%;
  align-items: center;
  gap: var(--space-2);
  margin-right: var(--space-4);
}
.table-filters :deep(.p-inputtext),
.table-filters select {
  min-width: 0;
  max-width: 100%;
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
.active-view { margin-left: var(--space-3); }
.top-actions { display: flex; flex-wrap: wrap; gap: var(--space-2); margin-bottom: var(--space-4); }
section { margin-bottom: var(--space-5); }
.view-list { list-style: none; padding: 0; }
.view-list li { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2); margin-bottom: var(--space-2); }
.layout-group { display: inline-flex; gap: var(--space-1); }
.star-btn { min-height: var(--space-5); min-width: var(--space-5); }
.board { display: flex; gap: var(--space-4); overflow-x: auto; max-width: 100%; align-items: flex-start; }
.board > section { flex: 0 0 auto; min-width: 360px; }
.new-marker {
  color: var(--status-danger-text);
}
</style>
