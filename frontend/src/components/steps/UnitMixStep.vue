<script setup lang="ts">
import Button from 'primevue/button'
import { computed, nextTick, ref, watch } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import PageSection from '@/components/ui/PageSection.vue'
import { formatNumber } from '@/format'
import { MULTIFAMILY_CRITERIA_FIELDS, FIELDS, parseNumber } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

const store = useEvaluationStore()
const MAX_ROWS = 25 // mirrors the backend row cap (D3)
const COLS = ['label', 'count', 'monthly_rent', 'vacancy_pct'] as const
type Col = (typeof COLS)[number]
type TextRow = Record<Col, string>
type StoredRow = { label?: string | null; count?: number | null; monthly_rent?: number | null; vacancy_pct?: number | null }

const field = (key: string) => FIELDS.multifamily.find((f) => f.key === key)!
const OTHER = field('other_monthly_income')
const FLAT_VACANCY = field('vacancy_pct')
const RATIO = field('expense_ratio_pct')
const TOTAL = field('monthly_operating_expenses')

const mf = computed(() => (store.draft.multifamily ?? {}) as { units?: StoredRow[] | null; vacancy_pct?: number | null; expense_method?: string | null })
const toText = (v: unknown) => (v === null || v === undefined ? '' : String(v))
const toRows = (units: StoredRow[] | null | undefined): TextRow[] =>
  (units ?? []).map((u) => ({ label: toText(u.label), count: toText(u.count), monthly_rent: toText(u.monthly_rent), vacancy_pct: toText(u.vacancy_pct) }))
const rows = ref<TextRow[]>(toRows(mf.value.units))
const local = ref<Record<string, string>>({})
const flatPlaceholder = computed(() => (typeof mf.value.vacancy_pct === 'number' ? String(mf.value.vacancy_pct) : ''))

const LIMITS: Record<Exclude<Col, 'label'>, { min: number; max: number; integer: boolean; text: string }> = {
  count: { min: 1, max: 500, integer: true, text: 'Enter a whole number from 1 to 500.' },
  monthly_rent: { min: 0, max: 1e12, integer: false, text: 'Enter an amount from 0 to 1,000,000,000,000.' },
  vacancy_pct: { min: 0, max: 100, integer: false, text: 'Enter a value from 0 to 100.' },
}
function cellMessage(col: Col, text: string): string {
  if (col === 'label') return text.length > 40 ? 'Use at most 40 characters.' : ''
  if (text.trim() === '') return ''
  const n = parseNumber(text)
  const l = LIMITS[col]
  return n === null || !Number.isFinite(n) || n < l.min || n > l.max || (l.integer && !Number.isInteger(n)) ? l.text : ''
}

// Outside changes (reload, server echo) replace the text only when the saved rows differ from what is typed.
const same = (a: StoredRow[] | null | undefined, b: StoredRow[]) => JSON.stringify(a ?? []) === JSON.stringify(b)
const parsed = (): StoredRow[] =>
  rows.value.map((r) => ({
    label: r.label.trim() === '' ? null : r.label.trim(),
    count: parseNumber(r.count),
    monthly_rent: parseNumber(r.monthly_rent),
    vacancy_pct: parseNumber(r.vacancy_pct),
  }))
const sentShape = (u: StoredRow[]) => u.map((r) => ({ label: r.label ?? null, count: r.count ?? null, monthly_rent: r.monthly_rent ?? null, vacancy_pct: r.vacancy_pct ?? null }))
watch(() => mf.value.units, (v) => {
  if (!same(sentShape(v ?? []), sentShape(parsed()))) rows.value = toRows(v)
})

// A row is saved once count and rent are filled and every cell is valid; until then it stays local (indexes stay stable).
function commit() {
  const list = parsed()
  const bad = rows.value.some((r) => COLS.some((c) => cellMessage(c, r[c])))
  const incomplete = list.some((r) => r.count === null || r.monthly_rent === null)
  if (bad || incomplete) return
  if (list.length === 0) {
    if (mf.value.units != null) store.patchInputs({ multifamily: { units: null } })
    return
  }
  store.patchInputs({ multifamily: { units: list } })
}
function onCell(i: number, col: Col, v: string) {
  rows.value[i]![col] = v
  local.value[`${i}-${col}`] = cellMessage(col, v)
  commit()
}
const flush = () => {
  if (store.status === 'dirty') void store.flush()
}
async function addRow() {
  if (rows.value.length >= MAX_ROWS) return
  rows.value.push({ label: '', count: '', monthly_rent: '', vacancy_pct: '' })
  await nextTick()
  document.getElementById(cellId(rows.value.length - 1, 'label'))?.focus()
}
async function removeRow(i: number) {
  rows.value.splice(i, 1)
  local.value = {}
  commit()
  await nextTick()
  const next = Math.min(i, rows.value.length - 1)
  ;(document.getElementById(next >= 0 ? cellId(next, 'label') : 'mf-add-row') as HTMLElement | null)?.focus()
}

const cellId = (i: number, col: Col) => `mf-units-${i}-${col}`
const apiError = (i: number, col: Col) => {
  if (store.status !== 'failed' || store.error?.code !== 'VALIDATION_ERROR') return ''
  return store.error.detail.find((d) => d.field?.endsWith(`multifamily → units → ${i} → ${col}`))?.message ?? ''
}
const listError = computed(() => {
  if (store.status !== 'failed' || store.error?.code !== 'VALIDATION_ERROR') return ''
  return store.error.detail.find((d) => d.field?.endsWith('multifamily → units'))?.message ?? ''
})
const cellError = (i: number, col: Col) => local.value[`${i}-${col}`] || apiError(i, col)
const COL_LABEL: Record<Col, string> = { label: 'Label', count: 'Number of units', monthly_rent: 'Rent per unit per month (US dollars)', vacancy_pct: 'Vacancy (percent)' }
const doors = computed(() => formatNumber((store.results as { unit_count?: number | null }).unit_count ?? null) ?? 'Unknown')

const method = computed(() => mf.value.expense_method ?? '')
const setMethod = (m: 'ratio' | 'total') => store.patchInputs({ multifamily: { expense_method: m } })
</script>

<template>
  <section aria-labelledby="step-title">
    <p>Rent by unit type for a property with several rentable units. Property and financing come from the earlier steps. Values are estimates for decision support.</p>

    <PageSection title="Unit mix" id="unit-mix" data-testid="mf-unit-mix">
      <p>One row per unit type. A row is saved once its count and rent are filled in. Leave vacancy blank to use the flat value below.</p>
      <p v-if="listError" class="field-error-line"><small class="field-error" role="alert">{{ listError }}</small></p>
      <div class="table-wrap">
        <table>
          <caption class="sr-only">Unit types with number of units, monthly rent and vacancy</caption>
          <thead>
            <tr>
              <th v-for="c in COLS" :key="c" scope="col">{{ COL_LABEL[c] }}</th>
              <th scope="col"><span class="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in rows" :key="i" :data-testid="`mf-row-${i}`">
              <td v-for="c in COLS" :key="c">
                <input
                  :id="cellId(i, c)"
                  type="text"
                  :inputmode="c === 'label' ? 'text' : 'decimal'"
                  autocomplete="off"
                  :value="r[c]"
                  :placeholder="c === 'vacancy_pct' ? flatPlaceholder : undefined"
                  :aria-label="`Unit type ${i + 1} ${COL_LABEL[c]}`"
                  :aria-invalid="cellError(i, c) ? 'true' : undefined"
                  :aria-describedby="cellError(i, c) ? `${cellId(i, c)}-err` : undefined"
                  @input="(e) => onCell(i, c, (e.target as HTMLInputElement).value)"
                  @blur="flush"
                />
                <small v-if="cellError(i, c)" :id="`${cellId(i, c)}-err`" class="field-error">{{ cellError(i, c) }}</small>
              </td>
              <td><Button type="button" :aria-label="`Remove unit type ${i + 1}`" @click="removeRow(i)" severity="secondary" size="small" label="Remove"/></td>
            </tr>
          </tbody>
          <tfoot>
            <tr>
              <th scope="row" colspan="4">Total units (from the server)</th>
              <td data-testid="mf-door-count">{{ doors }}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <Button id="mf-add-row" type="button" data-testid="mf-add-row" :disabled="rows.length >= MAX_ROWS" severity="secondary" label="Add unit type" @click="addRow" />
      <small v-if="rows.length >= MAX_ROWS"> Up to {{ MAX_ROWS }} unit types.</small>
    </PageSection>

    <PageSection title="Other income and vacancy" id="income">
      <div class="form-grid">
        <FieldInput :field="OTHER" />
        <FieldInput :field="FLAT_VACANCY" />
      </div>
    </PageSection>

    <PageSection title="Operating expenses" id="expenses">
      <p>Enter either a ratio of income or a total in dollars, not both. Taxes, insurance and the like are inside this figure.</p>
      <fieldset class="method" data-testid="mf-method">
        <legend>Expense method</legend>
        <label><input type="radio" name="mf-method" value="ratio" :checked="method === 'ratio'" @change="setMethod('ratio')" /> Ratio of income</label>
        <label><input type="radio" name="mf-method" value="total" :checked="method === 'total'" @change="setMethod('total')" /> Total per month</label>
      </fieldset>
      <div class="form-grid">
        <FieldInput v-if="method === 'ratio'" :field="RATIO" />
        <FieldInput v-else-if="method === 'total'" :field="TOTAL" />
      </div>
    </PageSection>

    <PageSection title="Criteria" id="crit" data-testid="mf-criteria">
      <p>Benchmarks the verdict uses. Defaults are labeled assumptions until you confirm a value. The cash flow target is for the whole property, not per unit. The DSCR target applies to financed purchases only.</p>
      <div class="form-grid">
        <FieldInput v-for="f in MULTIFAMILY_CRITERIA_FIELDS" :key="f.key" :field="f" />
      </div>
    </PageSection>
  </section>
</template>

<style scoped>
.table-wrap { max-width: 100%; overflow-x: auto; }
table { border-collapse: collapse; margin-top: var(--space-2); font-size: var(--text-sm); }
th, td { text-align: left; padding: var(--space-1) var(--space-3); border-bottom: var(--border); vertical-align: top; }
input[type='text'] { font: inherit; padding: var(--space-1) var(--space-2); width: 9rem; min-width: 0; min-height: var(--target-min, 2.75rem); }
button { min-height: var(--target-min, 2.75rem); min-width: var(--target-min, 2.75rem); }
.method { border: 0; padding: 0; margin: 0 0 var(--space-3); }
.method label { display: inline-flex; align-items: center; gap: var(--space-2); margin-right: var(--space-4); min-height: var(--target-min, 2.75rem); }
.field-error { display: block; color: var(--status-danger-text); font-weight: 600; }
.field-error::before { content: 'Error: '; }
[aria-invalid='true'] { border: var(--focus-width) solid var(--status-danger-text); }
</style>
