<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import ModalDialog from '@/components/ModalDialog.vue'
import {
  ApiError, deleteAttachment, deleteDealFiles, fetchAttachmentBlob, getEvaluation, listAttachments, patchAttachment, uploadAttachment,
  type Attachment,
} from '@/api/client'
import { ACCEPT, attachmentErrorMessage, compareStatus, formatBytes, orientationTransform } from '@/attachments'
import { useObjectUrls } from '@/composables/useObjectUrls'

// REQ-3015 to REQ-3019. Alt text always comes from the server's effective_alt_text (D12); the frontend computes no money (ADR-6).
const route = useRoute()
const id = String(route.params.id)
const { load: loadUrl } = useObjectUrls(id)
const items = ref<Attachment[]>([])
const urls = ref<Record<string, string>>({})
const loading = ref(true)
const error = ref('')
const status = ref('')
const archived = ref(false)
const busy = ref(false)
const edits = ref<Record<string, { caption: string; alt_text: string }>>({})
const confirm = ref<{ kind: 'one'; item: Attachment } | { kind: 'all' } | null>(null)
const before = ref('')
const after = ref('')

const photos = computed(() => items.value.filter((a) => a.kind === 'photo'))
const documents = computed(() => items.value.filter((a) => a.kind === 'document'))
const cmp = computed(() => compareStatus(photos.value.length, before.value, after.value))
const pick = (aid: string) => photos.value.find((p) => p.id === aid)
const label = (a: Attachment) => a.caption || a.original_name
const sides = computed(() => [
  { name: 'Before', a: pick(before.value) },
  { name: 'After', a: pick(after.value) },
])

function syncEdits() {
  edits.value = Object.fromEntries(items.value.map((a) => [a.id, { caption: a.caption ?? '', alt_text: a.alt_text ?? '' }]))
}

function loadImages() {
  for (const a of photos.value) {
    if (a.id in urls.value) continue
    urls.value = { ...urls.value, [a.id]: '…' } // placeholder so each image is requested once
    loadUrl(a.id).then((u) => (urls.value = { ...urls.value, [a.id]: u })).catch(() => (urls.value = { ...urls.value, [a.id]: '' }))
  }
}
watch(photos, loadImages)
const ready = (aid: string) => !!urls.value[aid] && urls.value[aid] !== '…'

async function refresh() {
  items.value = await listAttachments(id)
  syncEdits()
}

onMounted(async () => {
  try {
    const [deal] = await Promise.all([getEvaluation(id), refresh()])
    archived.value = !!deal.archived
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not load attachments.'
  } finally {
    loading.value = false
  }
})

async function onFiles(e: Event) {
  const input = e.target as HTMLInputElement
  const files = [...(input.files ?? [])]
  input.value = ''
  if (!files.length) return
  busy.value = true
  error.value = ''
  status.value = ''
  const problems: string[] = []
  let ok = 0
  for (const f of files) {
    try {
      await uploadAttachment(id, f)
      ok++
    } catch (err) {
      problems.push(`${f.name}: ${attachmentErrorMessage(err)}`)
    }
  }
  try { await refresh() } catch { /* the list reloads on the next visit */ }
  busy.value = false
  status.value = ok ? `${ok} file${ok === 1 ? '' : 's'} added.` : ''
  error.value = problems.join(' ')
}

async function saveEdit(a: Attachment) {
  const e = edits.value[a.id]!
  error.value = ''
  try {
    const updated = await patchAttachment(id, a.id, { caption: e.caption.trim() || null, alt_text: e.alt_text.trim() || null })
    items.value = items.value.map((x) => (x.id === a.id ? updated : x))
    syncEdits()
    status.value = 'Caption and alt text saved.'
  } catch (err) {
    error.value = attachmentErrorMessage(err, 'Could not save.')
  }
}

async function download(a: Attachment, open = false) {
  error.value = ''
  try {
    const url = URL.createObjectURL(await fetchAttachmentBlob(id, a.id))
    if (open) window.open(url, '_blank', 'noopener')
    else {
      const link = document.createElement('a')
      link.href = url
      link.download = a.original_name
      link.click()
    }
    setTimeout(() => URL.revokeObjectURL(url), 60_000)
  } catch (err) {
    error.value = attachmentErrorMessage(err)
  }
}

async function doDelete() {
  const c = confirm.value
  confirm.value = null
  if (!c) return
  error.value = ''
  try {
    if (c.kind === 'one') await deleteAttachment(id, c.item.id)
    else await deleteDealFiles(id)
    await refresh()
    if (!pick(before.value)) before.value = ''
    if (!pick(after.value)) after.value = ''
    status.value = c.kind === 'one' ? 'File deleted.' : 'All files deleted.'
  } catch (err) {
    error.value = attachmentErrorMessage(err, 'Could not delete.')
  }
}
</script>

<template>
  <h1 tabindex="-1">Attachments</h1>
  <EvaluationTabs current="attachments" :id="id" />
  <p v-if="loading" role="status">Loading attachments…</p>
  <template v-else>
    <p v-if="archived" role="status" data-testid="archived-banner" class="banner"><strong>This deal is archived.</strong> Files are read-only.</p>
    <p class="muted page-lede" data-testid="metadata-notice">
      Files stay on this computer, in your local attachments folder, and are never uploaded.
      Location and camera details are removed from JPEG and PNG photos. PDF metadata is not removed.
    </p>
    <p v-if="error" role="alert" data-testid="attachments-error">{{ error }}</p>
    <p role="status" aria-live="polite" data-testid="attachments-status">{{ status }}</p>

    <section aria-labelledby="add-h">
      <h2 id="add-h">Add files</h2>
      <label for="att-file">Add photos or documents (JPEG, PNG, PDF; up to 15 MiB each)</label>
      <input id="att-file" type="file" multiple :accept="ACCEPT" :disabled="archived || busy" @change="onFiles" />
    </section>

    <section aria-labelledby="photos-h">
      <h2 id="photos-h">Photos ({{ photos.length }})</h2>
      <EmptyState v-if="!photos.length" title="No photos yet." />
      <ul class="grid">
        <li v-for="a in photos" :key="a.id" class="card" data-testid="photo-card">
          <div class="frame">
            <img v-if="ready(a.id)" :src="urls[a.id]" :alt="a.effective_alt_text" :style="{ transform: orientationTransform(a.orientation) }" />
            <p v-else-if="urls[a.id] === ''" class="muted">Image could not be loaded.</p>
            <p v-else class="muted">Loading image…</p>
          </div>
          <p class="name">{{ a.original_name }}, {{ formatBytes(a.size_bytes) }}</p>
          <div class="field">
            <label :for="`cap-${a.id}`">Caption</label>
            <input :id="`cap-${a.id}`" v-model="edits[a.id]!.caption" maxlength="250" :disabled="archived" />
          </div>
          <div class="field">
            <label :for="`alt-${a.id}`">Alt text (describes the photo for screen readers)</label>
            <input :id="`alt-${a.id}`" v-model="edits[a.id]!.alt_text" maxlength="250" :disabled="archived" />
          </div>
          <p class="muted">Read as: {{ a.effective_alt_text }}</p>
          <div class="row">
            <Button type="button" size="small" label="Save" :aria-label="`Save caption and alt text for ${a.original_name}`" :disabled="archived" @click="saveEdit(a)" />
            <Button type="button" size="small" severity="secondary" label="Download" :aria-label="`Download ${a.original_name}`" @click="download(a)" />
            <Button type="button" size="small" severity="secondary" label="Delete" :aria-label="`Delete ${a.original_name}`" :disabled="archived" @click="confirm = { kind: 'one', item: a }" />
          </div>
        </li>
      </ul>
    </section>

    <section aria-labelledby="docs-h">
      <h2 id="docs-h">Documents ({{ documents.length }})</h2>
      <EmptyState v-if="!documents.length" title="No documents yet." />
      <ul class="docs">
        <li v-for="a in documents" :key="a.id" data-testid="document-row">
          <span>{{ a.original_name }}, {{ formatBytes(a.size_bytes) }}</span>
          <Button type="button" size="small" severity="secondary" label="Open" :aria-label="`Open ${a.original_name}`" @click="download(a, true)" />
          <Button type="button" size="small" severity="secondary" label="Download" :aria-label="`Download ${a.original_name}`" @click="download(a)" />
          <Button type="button" size="small" severity="secondary" label="Delete" :aria-label="`Delete ${a.original_name}`" :disabled="archived" @click="confirm = { kind: 'one', item: a }" />
        </li>
      </ul>
    </section>

    <section aria-labelledby="cmp-h">
      <h2 id="cmp-h">Before and after</h2>
      <p v-if="photos.length < 2" id="cmp-reason" data-testid="compare-reason">{{ cmp.message }}</p>
      <div class="row">
        <div class="field">
          <label for="cmp-before">Before</label>
          <select id="cmp-before" v-model="before" :disabled="photos.length < 2" :aria-describedby="photos.length < 2 ? 'cmp-reason' : undefined">
            <option value="">Choose a photo</option>
            <option v-for="p in photos" :key="p.id" :value="p.id">{{ label(p) }}</option>
          </select>
        </div>
        <div class="field">
          <label for="cmp-after">After</label>
          <select id="cmp-after" v-model="after" :disabled="photos.length < 2" :aria-describedby="photos.length < 2 ? 'cmp-reason' : undefined">
            <option value="">Choose a photo</option>
            <option v-for="p in photos" :key="p.id" :value="p.id">{{ label(p) }}</option>
          </select>
        </div>
      </div>
      <p v-if="photos.length >= 2 && before && after && !cmp.ok" role="status" data-testid="compare-message">{{ cmp.message }}</p>
      <div v-if="cmp.ok" class="compare" data-testid="compare">
        <figure v-for="side in sides" :key="side.name">
          <figcaption>{{ side.name }}</figcaption>
          <img v-if="side.a && ready(side.a.id)" :src="urls[side.a.id]" :alt="side.a.effective_alt_text" :style="{ transform: orientationTransform(side.a.orientation) }" />
        </figure>
      </div>
    </section>

    <section aria-labelledby="clean-h">
      <h2 id="clean-h">Delete files</h2>
      <Button type="button" severity="secondary" label="Delete all files for this deal" :disabled="archived || !items.length" @click="confirm = { kind: 'all' }" />
    </section>

    <ModalDialog :open="!!confirm" :title="confirm?.kind === 'all' ? 'Delete all files?' : 'Delete this file?'" @close="confirm = null">
      <p v-if="confirm?.kind === 'one'">{{ confirm.item.original_name }} is removed from this computer. This cannot be undone.</p>
      <p v-else>Every photo and document for this deal is removed from this computer. The inspection checklist is kept. This cannot be undone.</p>
      <div class="row">
        <Button type="button" label="Delete" data-testid="confirm-delete" @click="doDelete" />
        <Button type="button" label="Cancel" severity="secondary" @click="confirm = null" />
      </div>
    </ModalDialog>
  </template>
</template>

<style scoped>
.muted { color: var(--p-text-muted-color); font-size: var(--text-sm); }
.banner { padding: var(--space-3) var(--space-4); border: 2px solid var(--p-surface-400); border-radius: 6px; }
.grid { list-style: none; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 16rem), 1fr)); gap: var(--space-4); }
.card { border: var(--border); border-radius: 6px; padding: var(--space-3); min-width: 0; }
.frame { overflow: hidden; }
img { max-width: 100%; height: auto; display: block; }
.name { overflow-wrap: anywhere; }
.field { display: flex; flex-direction: column; gap: var(--space-1); margin-bottom: var(--space-2); }
.field input, .field select, input[type='file'] { min-height: var(--target-min); max-width: 100%; }
.row { display: flex; flex-wrap: wrap; gap: var(--space-2); align-items: flex-end; }
.docs { list-style: none; padding: 0; display: grid; gap: var(--space-2); }
.docs li { display: flex; flex-wrap: wrap; gap: var(--space-2); align-items: center; overflow-wrap: anywhere; }
.compare { display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-4); }
.compare figure { margin: 0; min-width: 0; overflow: hidden; }
.compare figcaption { font-weight: 700; }
@media (max-width: 480px) { .compare { grid-template-columns: 1fr; } }
</style>
