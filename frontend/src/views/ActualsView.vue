<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import {
  ACTUAL_LINES, ApiError, deleteActualMonth, getActuals, putActualMonth, rebaselineActuals,
  type ActualLine, type ActualsMonth, type ActualsPayload, type ActualsRow,
} from '@/api/client'
import { formatCurrency, formatPercent, formatTimestamp } from '@/format'

const route = useRoute()
const id = String(route.params.id)

const LABELS: Record<ActualLine, string> = {
  rent: 'Rent collected',
  other_income: 'Other income',
  property_taxes: 'Property taxes',
  insurance: 'Insurance',
  hoa: 'HOA',
  property_management: 'Property management',
  maintenance: 'Maintenance and repairs',
  utilities: 'Utilities',
  other_expenses: 'Other expenses',
  debt_service: 'Debt service (principal and interest paid)',
}
const TOTAL_LABELS = { total_income: 'Total income', total_expenses: 'Total expenses', noi: 'Net operating income', cash_flow: 'Cash flow' } as const
type TotalKey = keyof typeof TOTAL_LABELS

const data = ref<ActualsPayload | null>(null)
const loading = ref(true)
const error = ref('')
const selected = ref<string | null>(null)
const period = ref('')
const form = reactive<Record<ActualLine, string>>(Object.fromEntries(ACTUAL_LINES.map((l) => [l, ''])) as Record<ActualLine, string>)
const fieldErrors = reactive<Partial<Record<string, string>>>({})
const formError = ref('')
const conflict = ref(false)
const busy = ref(false)
const maxMonth = new Date().toISOString().slice(0, 7)

const readOnly = computed(() => !!data.value?.archived)
const canEdit = computed(() => !!data.value && data.value.strategy_supported && !data.value.archived)
const formDisabled = computed(() => busy.value || !data.value?.can_record)
const current = computed<ActualsMonth | null>(() => data.value?.months.find((m) => m.period === selected.value) ?? null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await getActuals(id)
    if (selected.value && !data.value.months.some((m) => m.period === selected.value)) selected.value = null
    selected.value ??= data.value.months[0]?.period ?? null
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not load actuals.'
  } finally {
    loading.value = false
  }
}

function clearErrors() {
  for (const k of Object.keys(fieldErrors)) delete fieldErrors[k]
  formError.value = ''
  conflict.value = false
}

// A blank field is unknown (null); typing 0 is an explicit zero. The text goes to the server as typed.
const payloadLines = () => Object.fromEntries(ACTUAL_LINES.map((l) => [l, form[l].trim() === '' ? null : form[l].trim()])) as Record<ActualLine, string | null>

async function save() {
  if (!data.value) return
  clearErrors()
  busy.value = true
  try {
    const saved = await putActualMonth(id, period.value, data.value.revision, payloadLines())
    selected.value = saved.month.period
    period.value = ''
    for (const l of ACTUAL_LINES) form[l] = ''
    await load()
  } catch (e) {
    if (!(e instanceof ApiError)) formError.value = 'Could not save the month.'
    else if (e.code === 'REVISION_CONFLICT') conflict.value = true
    else if (e.code === 'INVALID_AMOUNT') {
      for (const d of e.detail[0]?.errors as { field: string; message: string }[] ?? []) fieldErrors[d.field] = d.message
    } else if (e.code === 'INVALID_PERIOD' || e.code === 'PERIOD_IN_FUTURE') fieldErrors.period = e.message
    else formError.value = e.message
  } finally {
    busy.value = false
  }
}

async function reloadAfterConflict() {
  conflict.value = false
  await load() // typed values stay in the form for review
}

async function mutate(run: () => Promise<ActualsPayload>) {
  clearErrors()
  busy.value = true
  try {
    data.value = await run()
    if (selected.value && !data.value.months.some((m) => m.period === selected.value)) selected.value = data.value.months[0]?.period ?? null
  } catch (e) {
    if (e instanceof ApiError && e.code === 'REVISION_CONFLICT') conflict.value = true
    else formError.value = e instanceof ApiError ? e.message : 'Could not complete the request.'
  } finally {
    busy.value = false
  }
}
const removeMonth = (p: string) => mutate(() => deleteActualMonth(id, p, data.value!.revision))
const rebaseline = () => mutate(() => rebaselineActuals(id, data.value!.revision))

function edit(m: ActualsMonth) {
  period.value = m.period
  for (const l of ACTUAL_LINES) form[l] = m.lines[l] === null ? '' : String(m.lines[l])
}

// Display only: every figure comes from the API.
const money = (n: number | null) => formatCurrency(n) ?? 'n/a'
function variance(row: ActualsRow): string {
  if (row.actual === null) return 'Not recorded'
  if (row.variance === null) return 'n/a'
  const tone = row.favorable === null ? '' : row.favorable ? ' (Favorable)' : ' (Unfavorable)'
  return `${formatCurrency(row.variance)}${tone}`
}
const pct = (row: ActualsRow) => (row.actual === null ? 'Not recorded' : (formatPercent(row.variance_pct) ?? 'n/a'))
const actualText = (row: ActualsRow) => (row.actual === null ? 'Not recorded' : money(row.actual))

onMounted(load)
</script>

<template>
  <h1 tabindex="-1">Actuals</h1>
  <EvaluationTabs current="actuals" :id="id" />
  <p v-if="loading && !data" role="status">Loading actuals…</p>
  <div v-else-if="error && !data" role="alert">
    <p>{{ error }}</p>
    <Button type="button" label="Try again" severity="secondary" @click="load()" />
  </div>
  <template v-else-if="data">
    <p class="note page-lede">
      Actuals are your own records compared with an estimate. This is decision support, not accounting, tax, or legal advice.
    </p>
    <p v-if="!data.strategy_supported" data-testid="actuals-unsupported">Actuals are available for long-term rental deals only.</p>
    <template v-else>
      <p v-if="data.baseline" data-testid="actuals-baseline">
        Compared with analysis revision {{ data.baseline.assessment_revision }}, saved {{ formatTimestamp(data.baseline.created_at) }}
      </p>
      <p v-if="readOnly" role="status" data-testid="actuals-archived">Archived deals are read-only.</p>
      <div v-if="data.baseline?.newer_available && !readOnly" role="status" data-testid="actuals-newer">
        <p>Analysis has changed since this baseline.</p>
        <Button type="button" label="Re-baseline" severity="secondary" :disabled="busy" @click="rebaseline()" />
      </div>
      <p v-if="conflict" role="alert" data-testid="actuals-conflict">
        Actuals changed elsewhere; reload.
        <Button type="button" label="Reload" severity="secondary" @click="reloadAfterConflict()" />
      </p>
      <p v-if="formError || error" role="alert">{{ formError || error }}</p>

      <section aria-labelledby="months-h">
        <h2 id="months-h">Months</h2>
        <template v-if="!data.months.length">
          <EmptyState data-testid="actuals-empty" title="No actuals yet." />
          <p v-if="data.can_record">Each month is compared with your latest saved analysis, which becomes the baseline.</p>
          <p v-else data-testid="actuals-no-baseline">Save an analysis first. It becomes the baseline for your actuals.</p>
        </template>
        <div v-else class="table-wrap" tabindex="0" role="region" aria-label="Months list">
<table class="grid" aria-label="Months">
          <thead>
            <tr><th scope="col">Month</th><th scope="col">Total income</th><th scope="col">Total expenses</th><th scope="col">Cash flow</th><th scope="col">Cash flow variance</th><th scope="col">Actions</th></tr>
          </thead>
          <tbody>
            <tr v-for="m in data.months" :key="m.period" :data-testid="`month-${m.period}`">
              <th scope="row">
                <button type="button" class="link" :aria-pressed="selected === m.period" @click="selected = m.period">{{ m.period }}</button>
              </th>
              <td class="num">{{ actualText(m.comparison.totals.total_income) }}<span v-if="m.comparison.totals.total_income.actual !== null && !m.comparison.totals.total_income.complete" class="partial"> Partial</span></td>
              <td class="num">{{ actualText(m.comparison.totals.total_expenses) }}<span v-if="m.comparison.totals.total_expenses.actual !== null && !m.comparison.totals.total_expenses.complete" class="partial"> Partial</span></td>
              <td class="num">{{ actualText(m.comparison.totals.cash_flow) }}<span v-if="m.comparison.totals.cash_flow.actual !== null && !m.comparison.totals.cash_flow.complete" class="partial"> Partial</span></td>
              <td class="num">{{ variance(m.comparison.totals.cash_flow) }}</td>
              <td>
                <template v-if="canEdit">
                  <Button type="button" label="Edit" size="small" severity="secondary" @click="edit(m)" />
                  <Button type="button" label="Delete" size="small" severity="secondary" :disabled="busy" :aria-label="`Delete ${m.period}`" @click="removeMonth(m.period)" />
                </template>
              </td>
            </tr>
          </tbody>
        </table>
</div>
      </section>

      <section v-if="current" aria-labelledby="detail-h">
        <h2 id="detail-h">{{ current.period }} against the underwriting</h2>
        <div class="table-wrap" tabindex="0" role="region" :aria-label="`Lines for ${current.period} scroll area`">
<table class="grid" :aria-label="`Lines for ${current.period}`">
          <thead>
            <tr><th scope="col">Line</th><th scope="col">Actual</th><th scope="col">Underwritten</th><th scope="col">Variance</th><th scope="col">Variance %</th></tr>
          </thead>
          <tbody>
            <tr v-for="l in ACTUAL_LINES" :key="l">
              <th scope="row">{{ LABELS[l] }}</th>
              <td class="num">{{ actualText(current.comparison.lines[l]) }}</td>
              <td class="num">{{ money(current.comparison.lines[l].baseline) }}</td>
              <td class="num">{{ variance(current.comparison.lines[l]) }}</td>
              <td class="num">{{ pct(current.comparison.lines[l]) }}</td>
            </tr>
            <tr v-for="(label, key) in TOTAL_LABELS" :key="key" class="total">
              <th scope="row">
                {{ label }}<span v-if="current.comparison.totals[key as TotalKey].actual !== null && !current.comparison.totals[key as TotalKey].complete" class="partial"> Partial</span>
              </th>
              <td class="num">{{ actualText(current.comparison.totals[key as TotalKey]) }}</td>
              <td class="num">{{ money(current.comparison.totals[key as TotalKey].baseline) }}</td>
              <td class="num">{{ variance(current.comparison.totals[key as TotalKey]) }}</td>
              <td class="num">{{ pct(current.comparison.totals[key as TotalKey]) }}</td>
            </tr>
          </tbody>
        </table>
</div>
        <p class="note">Maintenance is a reserve in the underwriting and actual spending here, so the two compare loosely.</p>
      </section>

      <section v-for="y in data.ytd" :key="y.year" :aria-label="`Year to date ${y.year}`">
        <h2>{{ y.year }} year to date ({{ y.months_recorded }} {{ y.months_recorded === 1 ? 'month' : 'months' }} recorded)</h2>
        <div class="table-wrap" tabindex="0" role="region" :aria-label="`Year to date ${y.year} scroll area`">
<table class="grid" :aria-label="`Year to date ${y.year}`">
          <thead>
            <tr><th scope="col">Total</th><th scope="col">Actual</th><th scope="col">Underwritten</th><th scope="col">Variance</th><th scope="col">Variance %</th></tr>
          </thead>
          <tbody>
            <tr v-for="(label, key) in TOTAL_LABELS" :key="key">
              <th scope="row">{{ label }}<span v-if="y.totals[key as TotalKey].actual !== null && !y.totals[key as TotalKey].complete" class="partial"> Partial</span></th>
              <td class="num">{{ actualText(y.totals[key as TotalKey]) }}</td>
              <td class="num">{{ money(y.totals[key as TotalKey].baseline) }}</td>
              <td class="num">{{ variance(y.totals[key as TotalKey]) }}</td>
              <td class="num">{{ pct(y.totals[key as TotalKey]) }}</td>
            </tr>
          </tbody>
        </table>
</div>
      </section>

      <section v-if="canEdit" aria-labelledby="add-h">
        <h2 id="add-h">Add or replace a month</h2>
        <p class="note">Leave a field blank if you do not know it. Enter 0 if the real amount was zero.</p>
        <form novalidate data-testid="actuals-form" @submit.prevent="save()">
          <p>
            <label for="actuals-period">Month</label>
            <InputText id="actuals-period" v-model="period" type="month" :max="maxMonth" required :disabled="formDisabled" :aria-describedby="fieldErrors.period ? 'err-period' : undefined" />
            <span v-if="fieldErrors.period" id="err-period" class="field-error">Month: {{ fieldErrors.period }}</span>
          </p>
          <p v-for="l in ACTUAL_LINES" :key="l">
            <label :for="`actuals-${l}`">{{ LABELS[l] }}</label>
            <InputText :id="`actuals-${l}`" v-model="form[l]" type="text" inputmode="decimal" autocomplete="off" :disabled="formDisabled" :aria-describedby="fieldErrors[l] ? `err-${l}` : undefined" :aria-invalid="fieldErrors[l] ? 'true' : undefined" />
            <span v-if="fieldErrors[l]" :id="`err-${l}`" class="field-error">{{ LABELS[l] }}: {{ fieldErrors[l] }}</span>
          </p>
          <Button type="submit" label="Save month" :disabled="formDisabled || !period" />
        </form>
      </section>
    </template>
  </template>
</template>

<style scoped>
.table-wrap { max-width: 100%; overflow-x: auto; }
.grid { border-collapse: collapse; margin-bottom: var(--space-4); }
.grid th, .grid td { padding: var(--space-2) var(--space-3); border-bottom: var(--border); text-align: left; }
.grid td.num { text-align: right; }
.total th, .total td { font-weight: 700; }
.partial { font-weight: 700; }
.link { min-height: var(--target-min); min-width: var(--target-min); background: none; border: 0; padding: 0; color: inherit; text-decoration: underline; cursor: pointer; font: inherit; }
.link[aria-pressed='true'] { font-weight: 700; }
.note { font-size: var(--text-sm); }
.field-error { display: block; color: var(--status-danger-text); }
label { display: block; font-size: var(--text-sm); }
input { min-height: var(--target-min); }
</style>
