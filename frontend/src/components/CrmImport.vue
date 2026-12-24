<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink } from 'vue-router'

import { ApiError, importCrmDeals, type CrmImportReport } from '@/api/client'

const emit = defineEmits<{ imported: [] }>()
const MAX_BYTES = 5 * 1024 * 1024 // matches MAX_IMPORT_BYTES in crm_import_service.py
const input = ref<HTMLInputElement | null>(null)
const busy = ref(false)
const error = ref('')
const report = ref<CrmImportReport | null>(null)

const WHOLE_FILE: Record<number, string> = {
  413: 'The file is larger than the 5 MB limit.',
  422: 'The file is not a valid CRM export (it must be a JSON array of objects).',
  401: 'You are not authorized to import. Check the local credential and try again.',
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
    report.value = await importCrmDeals(file)
    emit('imported')
  } catch (err) {
    const api = err instanceof ApiError ? err : null
    error.value = `${(api && WHOLE_FILE[api.status]) ?? 'Import failed.'} ${api?.message ?? ''} Nothing was imported.`.replace(/\s+/g, ' ')
  } finally {
    busy.value = false
    if (input.value) input.value.value = '' // allow re-selecting the same file
  }
}
</script>

<template>
  <section aria-labelledby="import-h" data-testid="crm-import">
    <h2 id="import-h">Import CRM deals (JSON)</h2>
    <p>
      Choose a JSON export (up to 5 MB). Nothing is imported until you choose a file. The original file is preserved
      locally on this computer. Records that match an existing address are skipped.
    </p>
    <label for="crm-file">CRM deals JSON file</label>
    <input id="crm-file" ref="input" type="file" accept=".json,application/json" :disabled="busy" @change="onChange" />
    <p v-if="busy" role="status">Importing...</p>
    <p v-if="error" role="alert" data-testid="import-error">{{ error }}</p>
    <div v-if="report" role="status" data-testid="import-report">
      <p>
        Imported {{ report.imported.length }}, skipped {{ report.skipped.length }}, failed {{ report.failed.length }}.
      </p>
      <ul v-if="report.imported.length" aria-label="Imported records">
        <li v-for="r in report.imported" :key="r.id">Imported: {{ r.name }} (record {{ r.index + 1 }})</li>
      </ul>
      <ul v-if="report.skipped.length" aria-label="Skipped records">
        <li v-for="r in report.skipped" :key="r.index">
          Skipped record {{ r.index + 1 }}: {{ r.reason }}
          <RouterLink v-if="r.existing_id" :to="`/evaluations/${r.existing_id}/history`">View existing evaluation</RouterLink>
        </li>
      </ul>
      <ul v-if="report.failed.length" aria-label="Failed records">
        <li v-for="r in report.failed" :key="r.index">Failed record {{ r.index + 1 }}: {{ r.error }}</li>
      </ul>
    </div>
  </section>
</template>
