<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import ModalDialog from '@/components/ModalDialog.vue'
import {
  ApiError, addInspectionItem, createInspection, deleteInspection, deleteInspectionItem, getEvaluation, getInspection, listAttachments,
  patchInspectionItem, type Attachment, type Inspection, type InspectionItem, type InspectionState,
} from '@/api/client'
import { MAX_ITEM_PHOTOS, STATE_ICON, STATE_LABEL, attachmentErrorMessage, orientationTransform } from '@/attachments'
import { useObjectUrls } from '@/composables/useObjectUrls'

// REQ-3018, REQ-3020. Unknown means "not yet checked" and is never counted as pass (D7). No score, no money.
const route = useRoute()
const id = String(route.params.id)
const { load: loadUrl } = useObjectUrls(id)
const data = ref<Inspection | null>(null)
const photos = ref<Attachment[]>([])
const urls = ref<Record<string, string>>({})
const loading = ref(true)
const error = ref('')
const status = ref('')
const archived = ref(false)
const notes = ref<Record<string, string>>({})
const newLabel = ref('')
const linking = ref<InspectionItem | null>(null)
const draft = ref<string[]>([])
const confirmDelete = ref(false)

const STATES: InspectionState[] = ['pass', 'fail', 'unknown']
const groups = computed(() => {
  const out: { name: string; items: InspectionItem[] }[] = []
  for (const it of data.value?.items ?? []) {
    const g = out.find((x) => x.name === it.group_name) ?? (out.push({ name: it.group_name, items: [] }), out[out.length - 1]!)
    g.items.push(it)
  }
  return out
})
const failing = computed(() => (data.value?.items ?? []).filter((i) => i.state === 'fail'))
const photoById = (aid: string) => photos.value.find((p) => p.id === aid)
const ready = (aid: string) => !!urls.value[aid] && urls.value[aid] !== '…'

function setData(d: Inspection) {
  data.value = d
  notes.value = Object.fromEntries(d.items.map((i) => [i.id, i.note ?? '']))
}

function loadImages() {
  for (const a of photos.value.filter((p) => p.kind === 'photo')) {
    if (a.id in urls.value) continue
    urls.value = { ...urls.value, [a.id]: '…' }
    loadUrl(a.id).then((u) => (urls.value = { ...urls.value, [a.id]: u })).catch(() => (urls.value = { ...urls.value, [a.id]: '' }))
  }
}
watch(photos, loadImages)

onMounted(async () => {
  try {
    const [deal, list] = await Promise.all([getEvaluation(id), listAttachments(id)])
    archived.value = !!deal.archived
    photos.value = list.filter((a) => a.kind === 'photo')
    try {
      setData(await getInspection(id))
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 404)) throw e // 404: no checklist yet
    }
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not load the inspection checklist.'
  } finally {
    loading.value = false
  }
})

async function run(fn: () => Promise<void>, fallback: string) {
  error.value = ''
  try {
    await fn()
  } catch (e) {
    error.value = attachmentErrorMessage(e, e instanceof ApiError && e.message ? e.message : fallback)
  }
}

const start = () => run(async () => { setData(await createInspection(id)); status.value = 'Checklist started.' }, 'Could not start the checklist.')

function setState(item: InspectionItem, state: InspectionState) {
  return run(async () => {
    setData(await patchInspectionItem(id, item.id, { state }))
    status.value = `${item.label}: ${STATE_LABEL[state]}`
  }, 'Could not save.')
}

function saveNote(item: InspectionItem) {
  const text = (notes.value[item.id] ?? '').trim()
  if (text === (item.note ?? '')) return
  return run(async () => { setData(await patchInspectionItem(id, item.id, { note: text || null })); status.value = `Note saved for ${item.label}.` }, 'Could not save the note.')
}

function addItem() {
  const label = newLabel.value.trim()
  if (!label) return
  return run(async () => { setData(await addInspectionItem(id, label)); newLabel.value = ''; status.value = 'Item added.' }, 'Could not add the item.')
}

function removeItem(item: InspectionItem) {
  return run(async () => {
    await deleteInspectionItem(id, item.id)
    setData(await getInspection(id))
    status.value = `Removed ${item.label}.`
  }, 'Could not remove the item.')
}

function openLink(item: InspectionItem) {
  draft.value = [...item.attachment_ids]
  linking.value = item
}
const atLimit = computed(() => draft.value.length >= MAX_ITEM_PHOTOS)
function toggle(aid: string, on: boolean) {
  draft.value = on ? [...draft.value, aid] : draft.value.filter((x) => x !== aid)
}
async function saveLinks() {
  const item = linking.value
  if (!item) return
  linking.value = null
  await run(async () => { setData(await patchInspectionItem(id, item.id, { attachment_ids: draft.value })); status.value = `Photos linked to ${item.label}.` }, 'Could not link photos.')
}
function unlink(item: InspectionItem, aid: string) {
  return run(async () => {
    setData(await patchInspectionItem(id, item.id, { attachment_ids: item.attachment_ids.filter((x) => x !== aid) }))
    status.value = `Photo unlinked from ${item.label}.`
  }, 'Could not unlink the photo.')
}

async function removeChecklist() {
  confirmDelete.value = false
  await run(async () => { await deleteInspection(id); data.value = null; status.value = 'Checklist deleted.' }, 'Could not delete the checklist.')
}

async function focusItem(itemId: string) {
  await nextTick()
  document.getElementById(`item-${itemId}`)?.focus()
}
</script>

<template>
  <h1 tabindex="-1">Inspection</h1>
  <EvaluationTabs current="inspection" :id="id" />
  <p v-if="loading" role="status">Loading checklist…</p>
  <template v-else>
    <p v-if="archived" role="status" data-testid="archived-banner" class="banner"><strong>This deal is archived.</strong> The checklist is read-only.</p>
    <p class="muted page-lede">Your own observations during a walk-through. This is not a professional inspection, and the checklist gives no score or repair cost.</p>
    <p v-if="error" role="alert" data-testid="inspection-error">{{ error }}</p>
    <p role="status" aria-live="polite" data-testid="inspection-status">{{ status }}</p>

    <section v-if="!data" aria-labelledby="start-h">
      <h2 id="start-h">No checklist yet</h2>
      <Button type="button" label="Start inspection checklist" :disabled="archived" @click="start" />
    </section>

    <template v-else>
      <section aria-labelledby="sum-h">
        <h2 id="sum-h">Summary</h2>
        <p data-testid="summary">
          Pass {{ data.summary.pass }}, Fail {{ data.summary.fail }}, Unknown (not yet checked) {{ data.summary.unknown }}.
        </p>
        <template v-if="failing.length">
          <p id="failing-h">Items marked Fail:</p>
          <ul aria-labelledby="failing-h" data-testid="failing-list">
            <li v-for="f in failing" :key="f.id">
              <a :href="`#item-${f.id}`" @click.prevent="focusItem(f.id)">{{ f.label }}</a>
            </li>
          </ul>
        </template>
      </section>

      <section v-for="g in groups" :key="g.name" :aria-labelledby="`g-${g.name}`">
        <h2 :id="`g-${g.name}`">{{ g.name }}</h2>
        <fieldset v-for="item in g.items" :key="item.id" :id="`item-${item.id}`" tabindex="-1" class="item" :disabled="archived" data-testid="item">
          <legend>{{ item.label }}</legend>
          <div class="states" role="radiogroup" :aria-label="`State of ${item.label}`">
            <label v-for="s in STATES" :key="s" :class="['state', s, { on: item.state === s }]">
              <input type="radio" :name="`state-${item.id}`" :value="s" :checked="item.state === s" @change="setState(item, s)" />
              <span aria-hidden="true">{{ STATE_ICON[s] }}</span> {{ STATE_LABEL[s] }}
            </label>
          </div>
          <p class="muted">State: {{ STATE_LABEL[item.state] }}</p>
          <div class="field">
            <label :for="`note-${item.id}`">Note for {{ item.label }}</label>
            <textarea :id="`note-${item.id}`" v-model="notes[item.id]" rows="2" maxlength="1000" @blur="saveNote(item)" />
          </div>
          <ul v-if="item.attachment_ids.length" class="linked">
            <li v-for="aid in item.attachment_ids" :key="aid">
              <template v-if="photoById(aid)">
                <img v-if="ready(aid)" :src="urls[aid]" :alt="photoById(aid)!.effective_alt_text" :style="{ transform: orientationTransform(photoById(aid)!.orientation) }" />
                <Button type="button" size="small" severity="secondary" label="Unlink" :aria-label="`Unlink photo ${photoById(aid)!.effective_alt_text}`" @click="unlink(item, aid)" />
              </template>
            </li>
          </ul>
          <div class="row">
            <Button type="button" size="small" severity="secondary" label="Link photos" :aria-label="`Link photos to ${item.label}`" :disabled="!photos.length" @click="openLink(item)" />
            <Button type="button" size="small" severity="secondary" label="Remove" :aria-label="`Remove item ${item.label}`" @click="removeItem(item)" />
          </div>
        </fieldset>
      </section>

      <section aria-labelledby="add-h">
        <h2 id="add-h">Add your own item</h2>
        <div class="row">
          <div class="field">
            <label for="new-item">New item</label>
            <input id="new-item" v-model="newLabel" maxlength="200" :disabled="archived" @keydown.enter.prevent="addItem" />
          </div>
          <Button type="button" label="Add item" :disabled="archived || !newLabel.trim()" @click="addItem" />
        </div>
      </section>

      <section aria-labelledby="del-h">
        <h2 id="del-h">Delete checklist</h2>
        <Button type="button" severity="secondary" label="Delete checklist" :disabled="archived" @click="confirmDelete = true" />
      </section>
    </template>

    <ModalDialog :open="!!linking" :title="`Link photos to ${linking?.label ?? ''}`" @close="linking = null">
      <p>Choose up to {{ MAX_ITEM_PHOTOS }} photos.</p>
      <p v-if="atLimit" id="limit-reason" role="status">You can link at most {{ MAX_ITEM_PHOTOS }} photos to one item. Clear one to choose another.</p>
      <ul class="choices">
        <li v-for="p in photos" :key="p.id">
          <label>
            <input
              type="checkbox" :checked="draft.includes(p.id)" :disabled="atLimit && !draft.includes(p.id)"
              :aria-describedby="atLimit && !draft.includes(p.id) ? 'limit-reason' : undefined"
              @change="toggle(p.id, ($event.target as HTMLInputElement).checked)"
            />
            {{ p.effective_alt_text }}
          </label>
        </li>
      </ul>
      <div class="row">
        <Button type="button" label="Save links" data-testid="save-links" @click="saveLinks" />
        <Button type="button" label="Cancel" severity="secondary" @click="linking = null" />
      </div>
    </ModalDialog>

    <ModalDialog :open="confirmDelete" title="Delete the checklist?" @close="confirmDelete = false">
      <p>All items, notes and photo links are removed. Your files stay. This cannot be undone.</p>
      <div class="row">
        <Button type="button" label="Delete checklist" data-testid="confirm-delete-checklist" @click="removeChecklist" />
        <Button type="button" label="Cancel" severity="secondary" @click="confirmDelete = false" />
      </div>
    </ModalDialog>
  </template>
</template>

<style scoped>
.muted { color: var(--p-text-muted-color); font-size: var(--text-sm); }
.banner { padding: var(--space-3) var(--space-4); border: 2px solid var(--p-surface-400); border-radius: var(--radius); }
.item { border: var(--border); border-radius: var(--radius); margin: 0 0 var(--space-3); padding: var(--space-3); min-width: 0; }
.states { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.state { display: inline-flex; align-items: center; gap: var(--space-1); min-height: var(--target-min); min-width: var(--target-min); padding: 0 var(--space-3); border: var(--border); border-radius: var(--radius); }
.state.on { font-weight: 700; border-width: 3px; }
.state input { width: var(--target-min); height: var(--target-min); margin: 0; }
.field { display: flex; flex-direction: column; gap: var(--space-1); margin-bottom: var(--space-2); }
.field textarea, .field input { max-width: 100%; min-height: var(--target-min); }
.row { display: flex; flex-wrap: wrap; gap: var(--space-2); align-items: flex-end; }
.linked { list-style: none; padding: 0; display: flex; flex-wrap: wrap; gap: var(--space-3); }
.linked li { display: flex; flex-direction: column; gap: var(--space-1); max-width: 8rem; }
img { max-width: 100%; height: auto; display: block; }
.choices { list-style: none; padding: 0; }
.choices label { display: flex; align-items: center; gap: var(--space-2); min-height: var(--target-min); }
.choices input { width: var(--target-min); height: var(--target-min); }
</style>
