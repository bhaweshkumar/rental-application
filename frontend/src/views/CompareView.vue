<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable, { type DataTableSortEvent } from 'primevue/datatable'
import Message from 'primevue/message'
import { useRoute } from 'vue-router'

import {
  ApiError,
  COMPARE_METRICS,
  compareEvaluations,
  listEvaluations,
  type CompareMetric,
  type CompareResult,
  type EvaluationSummary,
} from '@/api/client'
import { formatCurrency, formatPercent, formatRatio } from '@/format'
import { sortNullsLast } from '@/tableUtils'

const NOT_LTR = 'Compare supports long-term rentals only.'
const MIN = 2
const MAX = 6
const LABELS: Record<CompareMetric, string> = {
  all_in_cost: 'All-In Cost',
  equity_capture: 'Equity Capture',
  monthly_cash_flow: 'Monthly Cash Flow',
  cap_rate: 'Cap Rate',
  dscr: 'DSCR',
}
const FORMATTERS: Record<CompareMetric, (n: number) => string | null> = {
  all_in_cost: formatCurrency,
  equity_capture: formatCurrency,
  monthly_cash_flow: formatCurrency,
  cap_rate: formatPercent,
  dscr: formatRatio,
}

const route = useRoute() as ReturnType<typeof useRoute> | undefined // absent only in isolated component tests
const items = ref<EvaluationSummary[]>([])
const notice = ref('')
const comparable = (i: EvaluationSummary) => (i.strategy ?? 'ltr') === 'ltr'
const loading = ref(true)
const loadError = ref<string | null>(null)
const selected = ref<string[]>([])
const metric = ref<CompareMetric>('all_in_cost')
const running = ref(false)
const runError = ref<string | null>(null)
const result = ref<CompareResult | null>(null)
const resultsEl = ref<HTMLElement | null>(null)
// D4: the server's order is the initial order; sorting only changes display order, never Rank.
const sortField = ref<CompareMetric | null>(null)
const sortOrder = ref<1 | -1 | null>(null)
const shownRows = computed(() => {
  const f = sortField.value
  return result.value ? (f ? sortNullsLast(result.value.rows, (r) => r.metrics[f], sortOrder.value) : result.value.rows) : []
})
function onSort(e: DataTableSortEvent) {
  sortField.value = e.sortField as CompareMetric
  sortOrder.value = e.sortOrder as 1 | -1
}

const atMax = computed(() => selected.value.length >= MAX)
const count = computed(() => `${selected.value.length} of ${MAX} selected. Select at least ${MIN}.`)

async function load() {
  loading.value = true
  loadError.value = null
  try {
    // Two read-only GETs: archived evaluations are comparable too.
    const [active, archived] = await Promise.all([listEvaluations(false), listEvaluations(true)])
    items.value = [...active.items, ...archived.items.map((i) => ({ ...i, archived: true }))]
    preselect()
  } catch (e) {
    loadError.value = e instanceof ApiError ? e.message : 'Something went wrong.'
  } finally {
    loading.value = false
  }
}
// A /app/deals/compare?ids= link preselects its comparable evaluations; others get the stated reason, never an error.
function preselect() {
  const q = route?.query.ids
  const ids = (Array.isArray(q) ? q : q ? [q] : []).filter((x): x is string => typeof x === 'string')
  if (!ids.length || selected.value.length) return
  const byId = new Map(items.value.map((i) => [i.id, i]))
  selected.value = [...new Set(ids)].filter((id) => byId.has(id) && comparable(byId.get(id)!)).slice(0, MAX)
  if (ids.some((id) => byId.has(id) && !comparable(byId.get(id)!))) notice.value = NOT_LTR
}
onMounted(load)

const cell = (v: number | null, m: CompareMetric) => (v === null ? null : FORMATTERS[m](v))

async function run() {
  runError.value = null
  running.value = true
  try {
    result.value = await compareEvaluations([...new Set(selected.value)], metric.value)
    sortField.value = null
    sortOrder.value = null
    await nextTick()
    resultsEl.value?.focus()
  } catch (e) {
    result.value = null
    runError.value =
      e instanceof ApiError && e.status === 422
        ? `The comparison request was not valid: ${e.message}`
        : `Could not compare: ${e instanceof ApiError ? e.message : 'Something went wrong.'}`
  } finally {
    running.value = false
  }
}
</script>

<template>
  <h1>Compare evaluations</h1>
  <Message v-if="loadError" severity="error" role="alert">
    Could not load your evaluations: {{ loadError }}
    <Button label="Retry" size="small" :loading="loading" @click="load" />
  </Message>
  <p v-else-if="loading" role="status">Loading...</p>
  <EmptyState v-else-if="items.length < MIN" data-testid="empty" title="Nothing to compare yet" description="You need at least two saved evaluations to compare. Create another evaluation first." />
  <template v-else>
    <p class="page-lede">Comparison is read-only. It uses each evaluation's current values, and incomplete evaluations may show Unknown. Outputs are estimates for decision support, not guaranteed returns or advice.</p>
    <form class="surface-card" @submit.prevent="run">
      <fieldset>
        <legend>Choose {{ MIN }} to {{ MAX }} evaluations</legend>
        <ul>
          <li v-for="item in items" :key="item.id">
            <label>
              <input v-model="selected" type="checkbox" :value="item.id" :disabled="!comparable(item) || (atMax && !selected.includes(item.id))" :aria-describedby="comparable(item) ? undefined : `why-${item.id}`" />
              {{ item.name }}<template v-if="item.address"> - {{ item.address }}</template>
              <strong v-if="item.archived"> (Archived)</strong>
            </label>
            <small v-if="!comparable(item)" :id="`why-${item.id}`" data-testid="not-ltr"> {{ NOT_LTR }}</small>
          </li>
        </ul>
      </fieldset>
      <p v-if="notice" role="status" data-testid="compare-notice">{{ notice }}</p>
      <p role="status" data-testid="selection-count">{{ count }}</p>
      <p class="rank-row">
        <label for="metric">Rank by </label>
        <select id="metric" v-model="metric">
          <option v-for="m in COMPARE_METRICS" :key="m" :value="m">{{ LABELS[m] }}</option>
        </select>
        <Button type="submit" label="Compare" :loading="running" :disabled="selected.length < MIN" />
      </p>
    </form>

    <Message v-if="runError" severity="error" role="alert">{{ runError }}</Message>
    <section ref="resultsEl" tabindex="-1" aria-live="polite" aria-label="Comparison results">
      <template v-if="result">
        <p data-testid="direction">{{ result.direction === 'ascending' ? 'Lower is better' : 'Higher is better' }} for {{ LABELS[result.metric] }}.</p>
        <p v-if="result.excluded.length" data-testid="excluded">
          Could not be compared: <span v-for="(e, i) in result.excluded" :key="e.id">{{ i ? ', ' : '' }}{{ e.id }} ({{ e.reason === 'unsupported_strategy' ? NOT_LTR : 'Not found' }})</span>.
        </p>
        <div class="table-wrap">
          <DataTable
            :value="shownRows"
            data-key="id"
            lazy
            :sort-field="sortField ?? undefined"
            :sort-order="sortOrder ?? undefined"
            :pt="{ table: { 'aria-label': `Evaluations ranked by ${LABELS[result.metric]}` } }"
            @sort="onSort"
          >
            <template #header><strong>Evaluations ranked by {{ LABELS[result.metric] }}</strong></template>
            <Column header="Rank">
              <template #body="{ data: row }">{{ row.rank ?? '—' }}</template>
            </Column>
            <Column header="Evaluation" :pt="{ bodyCell: { role: 'rowheader' } }">
              <template #body="{ data: row }">
                {{ row.name }}<template v-if="row.address"> - {{ row.address }}</template>
                <strong v-if="row.archived"> (Archived)</strong>
              </template>
            </Column>
            <Column v-for="m in COMPARE_METRICS" :key="m" :field="m" sortable :header-class="m === result.metric ? 'chosen' : undefined" :body-class="m === result.metric ? 'num chosen' : 'num'">
              <template #header>
                {{ LABELS[m] }}<span v-if="m === result.metric" class="sr-only"> (ranked by)</span>
              </template>
              <template #body="{ data: row }">{{ cell(row.metrics[m], m) ?? 'Unknown' }}</template>
            </Column>
          </DataTable>
        </div>
      </template>
    </section>
  </template>
</template>

<style scoped>
.rank-row { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-3); margin-bottom: 0; }
:deep(.chosen) { font-weight: 700; background: var(--color-hover); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
/* The wrapper scrolls on its own, so the page never scrolls sideways. */
.table-wrap { overflow-x: auto; }
fieldset ul { list-style: none; padding: 0; margin: 0; }
fieldset li { min-height: var(--row-height); display: flex; align-items: center; gap: var(--space-2); }
</style>
