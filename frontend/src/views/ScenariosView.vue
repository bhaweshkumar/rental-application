<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import {
  ApiError, compareScenarios, createScenario, deleteScenario, patchScenario,
  type ScenarioColumn, type ScenarioCompare, type ScenarioMetric, type ScenarioOverrideName, type ScenarioOverrides,
} from '@/api/client'
import { formatCurrency, formatPercent, formatRatio } from '@/format'

const route = useRoute()
const id = String(route.params.id)

const INPUTS: { key: ScenarioOverrideName; label: string }[] = [
  { key: 'purchase_price', label: 'Purchase price ($)' },
  { key: 'monthly_rent', label: 'Monthly rent ($)' },
  { key: 'interest_rate_pct', label: 'Interest rate (%)' },
  { key: 'vacancy_pct', label: 'Vacancy (%)' },
  { key: 'ltv_pct', label: 'Loan-to-value (whole %)' },
  { key: 'pmi_rate_pct', label: 'PMI rate (%)' },
  { key: 'points_pct', label: 'Loan points (%)' },
  { key: 'heloc_amount', label: 'HELOC amount ($)' },
  { key: 'heloc_rate_pct', label: 'HELOC rate (%)' },
  { key: 'capex_reserve_pct', label: 'CapEx reserve (%)' },
]
const METRICS: { key: ScenarioMetric; label: string; fmt: (n: number | null) => string | null; marker?: 'monthly_cash_flow' | 'dscr' }[] = [
  { key: 'monthly_cash_flow', label: 'Monthly cash flow', fmt: formatCurrency, marker: 'monthly_cash_flow' },
  { key: 'dscr', label: 'DSCR', fmt: formatRatio, marker: 'dscr' },
  { key: 'cap_rate', label: 'Cap rate', fmt: formatPercent },
  { key: 'cash_on_cash_return', label: 'Cash-on-cash return', fmt: formatPercent },
  { key: 'total_cash_required', label: 'Total cash required', fmt: formatCurrency },
  { key: 'pmi_monthly', label: 'PMI per month', fmt: formatCurrency },
  { key: 'points_cost', label: 'Loan points (one time)', fmt: formatCurrency },
  { key: 'heloc_monthly_interest', label: 'HELOC interest per month', fmt: formatCurrency },
  { key: 'annual_debt_service_incl_extras', label: 'Debt service with extras per year', fmt: formatCurrency },
]
const REASONS: Record<string, string> = {
  invalid_input: 'invalid on the current base case',
  missing_input: 'missing input',
  incomplete: 'incomplete',
  not_applicable: 'not applicable',
}
const MARKERS: Record<string, string> = { pass: 'Meets target', fail: 'Misses target', unknown: 'Criteria unknown', not_applicable: 'Criteria not applicable' }

const data = ref<ScenarioCompare | null>(null)
const loading = ref(true)
const error = ref('')
const notSupported = ref(false)
const form = reactive<{ editing: string | null; name: string; values: Record<string, string> }>({ editing: null, name: '', values: {} })
const confirming = ref<string | null>(null)
const formError = ref('')

const columns = computed<{ key: string; title: string; col: ScenarioColumn; base: boolean }[]>(() =>
  data.value
    ? [
        { key: 'base', title: 'Base case', col: data.value.base, base: true },
        ...data.value.scenarios.map((s) => ({ key: s.id!, title: s.name!, col: s, base: false })),
      ]
    : [],
)
const rows = computed(() => METRICS.map((m) => ({ ...m, label: m.label })))

function text(col: ScenarioColumn, m: (typeof METRICS)[number]): string {
  const v = col.metrics[m.key]
  if (v === null) return col.reason ? `Unknown (${REASONS[col.reason] ?? col.reason})` : 'Unknown'
  return m.fmt(v) ?? 'Unknown'
}
function deltaText(col: ScenarioColumn, base: boolean, m: (typeof METRICS)[number]): string {
  if (base) return ''
  const d = col.delta[m.key]
  return d === null ? '' : `vs base ${d > 0 ? '+' : ''}${m.fmt(d) ?? ''}`
}
const marker = (col: ScenarioColumn, m: (typeof METRICS)[number]) => (m.marker ? MARKERS[col.pass_state[m.marker]] ?? '' : '')

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await compareScenarios(id)
  } catch (e) {
    data.value = null
    if (e instanceof ApiError && e.detail.some((d) => d.code === 'scenarios_not_supported')) notSupported.value = true
    error.value = e instanceof ApiError ? e.message : 'Could not load scenarios.'
  } finally {
    loading.value = false
  }
}
onMounted(load)

function overridesFromForm(): ScenarioOverrides | null {
  const out: ScenarioOverrides = {}
  for (const { key, label } of INPUTS) {
    const raw = (form.values[key] ?? '').trim()
    if (raw === '') continue // blank means not overridden
    const n = Number(raw)
    if (!Number.isFinite(n)) {
      formError.value = `${label} must be a number.`
      return null
    }
    out[key] = n
  }
  return out
}
function reset() {
  form.editing = null
  form.name = ''
  form.values = {}
  formError.value = ''
}
function edit(sid: string) {
  const s = data.value?.scenarios.find((x) => x.id === sid)
  if (!s) return
  form.editing = sid
  form.name = s.name ?? ''
  form.values = Object.fromEntries(Object.entries(s.overrides ?? {}).map(([k, v]) => [k, String(v)]))
  formError.value = ''
}
async function submit() {
  formError.value = ''
  const overrides = overridesFromForm()
  if (!overrides) return
  if (!form.name.trim()) {
    formError.value = 'Enter a scenario name.'
    return
  }
  try {
    if (form.editing) await patchScenario(id, form.editing, { name: form.name, overrides })
    else await createScenario(id, { name: form.name, overrides })
    reset()
    await load()
  } catch (e) {
    formError.value = e instanceof ApiError ? friendly(e) : 'Could not save the scenario.'
  }
}
const friendly = (e: ApiError) => {
  const d = e.detail[0]
  const names: Record<string, string> = {
    scenario_name_taken: 'A scenario with that name already exists.',
    scenario_limit_reached: 'A deal can have at most 10 scenarios.',
    override_limit_reached: 'A scenario can override at most 8 inputs.',
    invalid_override: `The value for ${String(d?.field ?? 'an input')} is outside its allowed range.`,
  }
  return names[String(d?.code)] ?? e.message
}
async function remove(sid: string) {
  await deleteScenario(id, sid)
  confirming.value = null
  await load()
}
</script>

<template>
  <h1 tabindex="-1">Scenarios</h1>
  <EvaluationTabs current="scenarios" :id="id" />
  <p class="page-lede" data-testid="scenarios-note">Scenarios are estimates for decision support. Decisions stay on the base case.</p>
  <p v-if="loading" role="status">Loading…</p>
  <p v-if="error" role="alert" data-testid="scenarios-error">{{ error }}</p>

  <template v-if="data">
    <p v-if="data.truncated" role="status" data-testid="scenarios-truncated">Showing 5 of {{ data.total_scenarios }} scenarios.</p>
    <div class="scroll">
      <DataTable :value="rows" :pt="{ table: { 'aria-label': 'Scenario comparison' }, tableContainer: { tabindex: 0, role: 'region', 'aria-label': 'Scenario comparison scroll area' } }">
        <Column field="label" header="Metric" />
        <Column v-for="c in columns" :key="c.key" :header="c.title">
          <template #body="{ data: row }">
            <div class="cell" data-testid="scenario-cell">
              <span class="num">{{ text(c.col, row) }}</span>
              <span v-if="deltaText(c.col, c.base, row)" class="tag">{{ deltaText(c.col, c.base, row) }}</span>
              <span v-if="marker(c.col, row)" class="tag">{{ marker(c.col, row) }}</span>
            </div>
          </template>
        </Column>
      </DataTable>
    </div>
    <ul class="list" aria-label="Saved scenarios">
      <li v-for="s in data.scenarios" :key="s.id">
        <strong>{{ s.name }}</strong>
        <Button type="button" label="Edit" size="small" severity="secondary" :aria-label="`Edit ${s.name}`" @click="edit(s.id!)" />
        <Button v-if="confirming !== s.id" type="button" label="Delete" size="small" severity="secondary" :aria-label="`Delete ${s.name}`" @click="confirming = s.id!" />
        <template v-else>
          <Button type="button" label="Confirm delete" size="small" severity="danger" :aria-label="`Confirm delete ${s.name}`" @click="remove(s.id!)" />
          <Button type="button" label="Cancel" size="small" severity="secondary" @click="confirming = null" />
        </template>
      </li>
    </ul>
  </template>

  <form v-if="!notSupported" class="controls surface-card" data-testid="scenario-form" @submit.prevent="submit">
    <h2>{{ form.editing ? 'Edit scenario' : 'New scenario' }}</h2>
    <label>Name<input v-model="form.name" maxlength="60" data-testid="scenario-name" /></label>
    <p class="hint">Fill only the inputs this scenario changes. Blank keeps the base case value.</p>
    <label v-for="i in INPUTS" :key="i.key">{{ i.label }}<input v-model="form.values[i.key]" inputmode="decimal" :data-testid="`override-${i.key}`" /></label>
    <p v-if="formError" role="alert" data-testid="scenario-form-error">{{ formError }}</p>
    <div>
      <Button type="submit" :label="form.editing ? 'Save changes' : 'Add scenario'" />
      <Button v-if="form.editing" type="button" label="Cancel edit" severity="secondary" @click="reset" />
    </div>
  </form>
  <p class="disclaimer">Estimates for decision support, not guaranteed returns or financial advice.</p>
</template>

<style scoped>
.scroll { max-width: 100%; }
.cell { display: flex; flex-direction: column; gap: var(--space-1); padding: var(--space-2); color: var(--color-text); }
.tag { font-size: var(--text-xs); font-weight: 600; }
.list { list-style: none; padding: 0; display: grid; gap: var(--space-2); }
.list li { display: flex; flex-wrap: wrap; gap: var(--space-2); align-items: center; }
.controls { display: grid; gap: var(--space-2); max-width: 28rem; margin-top: var(--space-4); }
.controls label { display: flex; flex-direction: column; gap: var(--space-1); font-size: var(--text-sm); }
.controls input { font: inherit; padding: var(--space-2); min-height: var(--target-min); min-width: 0; }
.hint, .disclaimer { font-size: var(--text-sm); color: var(--color-text-muted); }
</style>
