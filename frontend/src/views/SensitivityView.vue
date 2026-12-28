<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import { ApiError, createScenario, runSensitivity, type SensitivityCell, type SensitivityInput, type SensitivityMetric, type SensitivityResult } from '@/api/client'
import { formatCurrency, formatPercent, formatRatio } from '@/format'

const route = useRoute()
const id = String(route.params.id)

const INPUTS: { value: SensitivityInput; label: string }[] = [
  { value: 'purchase_price', label: 'Purchase price' },
  { value: 'monthly_rent', label: 'Monthly rent' },
  { value: 'interest_rate_pct', label: 'Interest rate' },
  { value: 'vacancy_pct', label: 'Vacancy' },
]
const METRIC_LABELS: Record<SensitivityMetric, string> = { monthly_cash_flow: 'Monthly cash flow', dscr: 'DSCR', cap_rate: 'Cap rate' }
const FORMAT: Record<SensitivityMetric, (n: number | null) => string | null> = {
  monthly_cash_flow: formatCurrency,
  dscr: formatRatio,
  cap_rate: formatPercent,
}
const REASONS: Record<string, string> = {
  invalid_input: 'invalid input',
  missing_input: 'missing input',
  not_applicable: 'not applicable',
  incomplete: 'incomplete',
}
const MARKERS: Record<string, string> = { pass: 'Meets target', fail: 'Misses target', unknown: 'Criteria unknown', not_applicable: 'Criteria not applicable' }

const first = ref<SensitivityInput>('purchase_price')
const second = ref<SensitivityInput | ''>('monthly_rent')
const metric = ref<SensitivityMetric>('monthly_cash_flow')
const result = ref<SensitivityResult | null>(null)
const loading = ref(false)
const error = ref('')
const sameInput = computed(() => second.value !== '' && second.value === first.value)

async function run() {
  loading.value = true
  error.value = ''
  try {
    result.value = await runSensitivity(id, {
      axes: [{ input: first.value }, ...(second.value ? [{ input: second.value }] : [])],
      ...(second.value ? { metric: metric.value } : {}),
    })
  } catch (e) {
    result.value = null
    error.value = e instanceof ApiError ? e.message : 'Could not run the sensitivity grid.'
  } finally {
    loading.value = false
  }
}

const cellAt = (r: SensitivityResult, row: number, col: number): SensitivityCell | undefined =>
  r.cells.find((c) => c.row_index === row && c.col_index === col)

// One table shape for both modes: a row per first-axis step, a column per second-axis step or per metric.
const columns = computed(() => {
  const r = result.value
  if (!r) return []
  return r.mode === 'two_way'
    ? r.axes[1]!.steps.map((s, j) => ({ key: `c${j}`, header: s.label, metric: r.metric! }))
    : r.metrics.map((m, j) => ({ key: `c${j}`, header: METRIC_LABELS[m], metric: m }))
})
const rows = computed(() => {
  const r = result.value
  if (!r) return []
  return r.axes[0]!.steps.map((s, i) => ({
    label: s.label,
    index: i,
    ...Object.fromEntries(columns.value.map((c, j) => [c.key, cellAt(r, i, j)])),
  }))
})

// D4: a one-way row with a non-null value can be kept as a one-override scenario (two-way cells cannot).
const saved = ref('')
const canSave = (index: number) => {
  const cells = result.value?.mode === 'one_way' ? result.value.cells.filter((c) => c.row_index === index) : []
  return cells.some((c) => c.value !== null) && !cells.some((c) => c.is_base) && cells[0]?.flexed_value != null
}
async function saveScenario(index: number, label: string) {
  const r = result.value!
  const input = r.axes[0]!
  const flexed = cellAt(r, index, 0)!.flexed_value!
  saved.value = ''
  error.value = ''
  try {
    await createScenario(id, { name: `${input.label} ${label}`, overrides: { [input.input]: flexed } })
    saved.value = `Saved scenario "${input.label} ${label}".`
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not save the scenario.'
  }
}

const valueText = (c: SensitivityCell | undefined, m: SensitivityMetric) =>
  !c ? '' : c.value === null ? `Unknown (${REASONS[c.reason ?? 'incomplete'] ?? c.reason})` : (FORMAT[m](c.value) ?? 'Unknown')
const heat = (c: SensitivityCell | undefined) => (c && c.rank !== null ? `heat-${c.rank}` : 'heat-none')
</script>

<template>
  <h1 tabindex="-1">Sensitivity</h1>
  <EvaluationTabs current="sensitivity" :id="id" />
  <p>Flex one or two inputs of the saved evaluation to see how fragile the result is. Nothing is saved; decisions stay on the base case.</p>
  <form class="controls" @submit.prevent="run">
    <label>
      Row input
      <select v-model="first" data-testid="sens-first">
        <option v-for="i in INPUTS" :key="i.value" :value="i.value">{{ i.label }}</option>
      </select>
    </label>
    <label>
      Column input
      <select v-model="second" data-testid="sens-second">
        <option value="">None (one input only)</option>
        <option v-for="i in INPUTS" :key="i.value" :value="i.value">{{ i.label }}</option>
      </select>
    </label>
    <label v-if="second">
      Metric
      <select v-model="metric" data-testid="sens-metric">
        <option v-for="(label, key) in METRIC_LABELS" :key="key" :value="key">{{ label }}</option>
      </select>
    </label>
    <Button type="submit" label="Run sensitivity" :disabled="loading || sameInput" />
  </form>
  <p v-if="sameInput" role="alert">Choose two different inputs.</p>
  <p v-if="loading" role="status">Running…</p>
  <p v-if="error" role="alert" data-testid="sens-error">{{ error }}</p>
  <p v-if="saved" role="status" data-testid="sens-saved">{{ saved }} <router-link :to="{ name: 'deal-scenarios', params: { id } }">Open Scenarios</router-link></p>
  <template v-if="result">
    <p data-testid="sens-note">
      Row steps flex {{ result.axes[0]!.label }}<template v-if="result.mode === 'two_way'">; column steps flex {{ result.axes[1]!.label }}</template>.
      The cell marked "Base case" uses your saved inputs (engine {{ result.base.engine_version }}).
    </p>
    <p data-testid="sens-legend">Color shows where a value ranks in this grid (green is highest), not whether it meets the target.</p>
    <div class="grid-scroll">
      <!-- PrimeVue's table container is what scrolls, so it is the focusable, named region. -->
      <DataTable :value="rows" :pt="{ table: { 'aria-label': 'Sensitivity grid' }, tableContainer: { tabindex: 0, role: 'region', 'aria-label': 'Sensitivity grid scroll area' } }">
        <Column :header="result.axes[0]!.label">
          <template #body="{ data }">
            {{ data.label }}
            <Button v-if="canSave(data.index)" type="button" size="small" severity="secondary" label="Save as scenario" :aria-label="`Save ${data.label} as scenario`" data-testid="save-scenario" @click="saveScenario(data.index, data.label)" />
          </template>
        </Column>
        <Column v-for="col in columns" :key="col.key" :header="col.header">
          <template #body="{ data }">
            <div :class="['cell', heat(data[col.key])]" data-testid="sens-cell">
              <span class="num">{{ valueText(data[col.key], col.metric) }}</span>
              <span v-if="data[col.key]?.is_base" class="tag">Base case</span>
              <span v-if="MARKERS[data[col.key]?.pass_state]" class="tag">{{ MARKERS[data[col.key].pass_state] }}</span>
            </div>
          </template>
        </Column>
      </DataTable>
    </div>
  </template>
  <p class="disclaimer">Estimates for decision support, not guaranteed returns.</p>
</template>

<style scoped>
.controls { display: flex; flex-wrap: wrap; gap: var(--space-3); align-items: end; margin-bottom: var(--space-4); }
.controls label { display: flex; flex-direction: column; gap: var(--space-1); font-size: var(--text-sm); }
.controls select { font: inherit; padding: var(--space-2); min-width: 0; min-height: var(--target-min); }
.grid-scroll { max-width: 100%; }
.cell { display: flex; flex-direction: column; gap: var(--space-1); padding: var(--space-2); border-radius: var(--radius); color: var(--color-text); }
.tag { font-size: var(--text-xs); font-weight: 600; }
.heat-0 { background: var(--status-danger-surface); }
.heat-1 { background: var(--status-warning-surface); }
.heat-2 { background: var(--color-hover); }
.heat-3, .heat-4 { background: var(--status-success-surface); }
.heat-4 { border: var(--border-width) solid var(--status-success-text); }
.disclaimer { font-size: var(--text-sm); color: var(--color-text-muted); }
</style>
