<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink } from 'vue-router'

import { ApiError, importCrmDeals, importPropertyCsv, type CrmImportReport } from '@/api/client'

const emit = defineEmits<{ imported: [] }>()
const MAX_BYTES = 5 * 1024 * 1024 // matches MAX_IMPORT_BYTES in crm_import_service.py
const input = ref<HTMLInputElement | null>(null)
const busy = ref(false)
const error = ref('')
const report = ref<CrmImportReport | null>(null)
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

function onFormat() {
  report.value = null
  error.value = ''
}

async function onChange(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  report.value = null
  error.value = ''
  if (!file) return
  if (file.size > MAX_BYTES) {
    error.value = 'The file is larger than the 5 MB limit. Nothing was imported.'
    if (input.value) input.value.value = ''
    return
  }
  busy.value = true
  try {
    report.value = await (format.value === 'crm' ? importCrmDeals : importPropertyCsv)(file)
    emit('imported')
  } catch (err) {
    const api = err instanceof ApiError ? err : null
    error.value = `${(api && (api.status === 422 ? unprocessable() : WHOLE_FILE[api.status])) ?? 'Import failed.'} ${api?.message ?? ''} Nothing was imported.`.replace(/\s+/g, ' ')
  } finally {
    busy.value = false
    if (input.value) input.value.value = '' // allow re-selecting the same file
  }
}
</script>

<template>
  <section aria-labelledby="import-h" data-testid="crm-import">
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
      Choose a CSV file (up to 5 MB, 2,000 rows, UTF-8, comma-separated, with a header row). Nothing is imported until
      you choose a file. The original file is preserved locally on this computer. Rows that match an existing address
      are skipped. Blank cells stay unknown. Recognized headers: {{ CSV_HEADERS }}. Other columns are ignored.
    </p>
    <label for="crm-file">{{ format === 'crm' ? 'CRM deals JSON file' : 'Property list CSV file' }}</label>
    <input id="crm-file" ref="input" type="file" :accept="ACCEPT[format]" :disabled="busy" @change="onChange" />
    <p v-if="busy" role="status">Importing...</p>
    <p v-if="error" role="alert" data-testid="import-error">{{ error }}</p>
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
          <RouterLink v-if="r.existing_id" :to="`/evaluations/${r.existing_id}/history`">View existing evaluation</RouterLink>
        </li>
      </ul>
      <ul v-if="report.failed.length" aria-label="Failed records">
        <li v-for="r in report.failed" :key="r.index">Failed {{ label(r.index) }}: {{ r.error }}</li>
      </ul>
    </div>
  </section>
</template>
