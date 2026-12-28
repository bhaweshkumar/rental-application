<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'

import { ApiError, importCrmDeals, importPropertyCsv, type CrmImportReport } from '@/api/client'

const emit = defineEmits<{ imported: [] }>()
const MAX_BYTES = 5 * 1024 * 1024 // matches MAX_IMPORT_BYTES in crm_import_service.py
const input = ref<HTMLInputElement | null>(null)
const busy = ref(false)
const error = ref('')
const report = ref<CrmImportReport | null>(null)
const preview = ref<CrmImportReport | null>(null) // CSV dry-run result (REQ-2204)
const held = ref<File | null>(null) // chosen file kept in memory for the commit (D5)
const MAX_SHOWN = 200 // D8: failed rows listed in the preview
const format = ref<'crm' | 'csv'>('crm')
// Canonical headers per REQ-502; aliases are listed in the property CSV spec.
const CSV_HEADERS = 'address, state, asset_type, sq_ft, year_built, purchase_price, monthly_rent, annual_property_taxes, annual_insurance, monthly_hoa'
const ACCEPT = { crm: '.json,application/json', csv: '.csv,text/csv' }

const WHOLE_FILE: Record<number, string> = {
  413: 'The file is larger than the 5 MB limit.',
  401: 'You are not authorized to import. Check the local credential and try again.',
}

// CSV report indexes are 1-based data row numbers (REQ-505); CRM indexes are 0-based record positions.
const label = (i: number) => (format.value === 'csv' ? `row ${i}` : `record ${i + 1}`)
const unprocessable = () =>
  format.value === 'crm'
    ? 'The file is not a valid CRM export (it must be a JSON array of objects).'
    : 'The file is not a usable property CSV (UTF-8, a header row with an address column, at most 2,000 rows).'

function reset() {
  preview.value = null
  held.value = null
  report.value = null
  error.value = ''
}

function fail(err: unknown) {
  const api = err instanceof ApiError ? err : null
  error.value = `${(api && (api.status === 422 ? unprocessable() : WHOLE_FILE[api.status])) ?? 'Import failed.'} ${api?.message ?? ''} Nothing was imported.`.replace(/\s+/g, ' ')
}

async function commit() {
  if (!held.value) return
  busy.value = true
  error.value = ''
  try {
    report.value = await importPropertyCsv(held.value)
    preview.value = null
    held.value = null
    emit('imported')
  } catch (err) {
    fail(err)
  } finally {
    busy.value = false
  }
}

function onFormat() {
  preview.value = null
  held.value = null
  report.value = null
  error.value = ''
}

async function onChange(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  reset()
  if (!file) return
  if (file.size > MAX_BYTES) {
    error.value = 'The file is larger than the 5 MB limit. Nothing was imported.'
    if (input.value) input.value.value = ''
    return
  }
  busy.value = true
  try {
    if (format.value === 'csv') {
      preview.value = await importPropertyCsv(file, { dryRun: true })
      held.value = file
    } else {
      report.value = await importCrmDeals(file)
      emit('imported')
    }
  } catch (err) {
    fail(err)
  } finally {
    busy.value = false
    if (input.value) input.value.value = '' // allow re-selecting the same file
  }
}
</script>

<template>
  <section aria-labelledby="import-h" data-testid="crm-import" class="import-card">
    <h2 id="import-h">Import properties</h2>
    <fieldset :disabled="busy">
      <legend>Import format</legend>
      <label><input v-model="format" type="radio" name="import-format" value="crm" @change="onFormat" /> CRM deals (JSON)</label>
      <label><input v-model="format" type="radio" name="import-format" value="csv" @change="onFormat" /> Property list (CSV)</label>
    </fieldset>
    <p v-if="format === 'crm'">
      Choose a JSON export (up to 5 MB). Nothing is imported until you choose a file. The original file is preserved
      locally on this computer. Records that match an existing address are skipped.
    </p>
    <p v-else>
      Choose a CSV file (up to 5 MB, 2,000 rows, UTF-8, comma-separated, with a header row). You see a preview first.
      Nothing is imported until you press "Import these rows", and the import re-checks the file, so its result can
      differ if your data changed meanwhile. The original file is preserved locally when you import. Rows that match an existing address
      are skipped. Blank cells stay unknown. Recognized headers: {{ CSV_HEADERS }}. Other columns are ignored.
    </p>
    <label for="crm-file">{{ format === 'crm' ? 'CRM deals JSON file' : 'Property list CSV file' }}</label>
    <input id="crm-file" ref="input" type="file" :accept="ACCEPT[format]" :disabled="busy" @change="onChange" />
    <p v-if="busy" role="status">Importing...</p>
    <p v-if="error" role="alert" data-testid="import-error">{{ error }}</p>
    <div v-if="preview" role="status" data-testid="import-preview">
      <p><strong>Preview, nothing imported yet.</strong></p>
      <p>Would import {{ preview.imported.length }}, skip {{ preview.skipped.length }}, fail {{ preview.failed.length }}.</p>
      <p v-if="preview.ignored_columns?.length">Ignored columns: {{ preview.ignored_columns.join(', ') }}.</p>
      <ul v-if="preview.imported.length" aria-label="Rows that would be imported">
        <li v-for="r in preview.imported" :key="r.index">Would import: {{ r.name }} ({{ label(r.index) }})</li>
      </ul>
      <ul v-if="preview.skipped.length" aria-label="Rows that would be skipped">
        <li v-for="r in preview.skipped" :key="r.index">Would skip {{ label(r.index) }}: {{ r.reason }}</li>
      </ul>
      <ul v-if="preview.failed.length" aria-label="Rows that would fail">
        <li v-for="r in preview.failed.slice(0, MAX_SHOWN)" :key="r.index">Would fail {{ label(r.index) }}: {{ r.error }}</li>
      </ul>
      <p v-if="preview.failed.length > MAX_SHOWN" data-testid="preview-more">and {{ preview.failed.length - MAX_SHOWN }} more</p>
    </div>
    <div v-if="preview" class="import-actions">
      <Button type="button" label="Import these rows" data-testid="import-commit" :disabled="busy || !preview.imported.length" @click="commit" />
      <Button type="button" label="Choose a different file" severity="secondary" data-testid="import-choose-other" :disabled="busy" @click="reset" />
    </div>
    <div v-if="report" role="status" data-testid="import-report">
      <p>
        Imported {{ report.imported.length }}, skipped {{ report.skipped.length }}, failed {{ report.failed.length }}.
      </p>
      <p v-if="report.ignored_columns?.length" data-testid="ignored-columns">
        Ignored columns: {{ report.ignored_columns.join(', ') }}.
      </p>
      <ul v-if="report.imported.length" aria-label="Imported records">
        <li v-for="r in report.imported" :key="r.id">Imported: {{ r.name }} ({{ label(r.index) }})</li>
      </ul>
      <ul v-if="report.skipped.length" aria-label="Skipped records">
        <li v-for="r in report.skipped" :key="r.index">
          Skipped {{ label(r.index) }}: {{ r.reason }}
          <RouterLink v-if="r.existing_id" :to="`/app/deals/${r.existing_id}/history`">View existing evaluation</RouterLink>
        </li>
      </ul>
      <ul v-if="report.failed.length" aria-label="Failed records">
        <li v-for="r in report.failed" :key="r.index">Failed {{ label(r.index) }}: {{ r.error }}</li>
      </ul>
    </div>
  </section>
</template>

<style scoped>
.import-card { max-width: 48rem; padding: var(--card-padding); background: var(--color-surface); border: var(--border); border-radius: var(--radius-card); }
.import-card h2 { margin-top: 0; }
fieldset { border: var(--border); border-radius: var(--radius); margin: 0 0 var(--space-4); padding: var(--space-3) var(--space-4); }
fieldset label { margin-right: var(--space-5); }
input[type='file'] { display: block; max-width: 100%; margin-top: var(--space-1); font: inherit; }
@media (max-width: 768px) { .import-card { padding: var(--space-4); } }
input[type='file']::file-selector-button { min-height: var(--control-height); padding: 0 var(--space-4); margin-right: var(--space-3); border: var(--border-width) solid var(--p-surface-300); border-radius: var(--radius); background: var(--color-surface); color: var(--color-text); font: inherit; cursor: pointer; }
.import-actions { display: flex; gap: var(--space-2); margin-top: var(--space-4); }
</style>
