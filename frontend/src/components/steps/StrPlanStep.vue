<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import PageSection from '@/components/ui/PageSection.vue'
import { FIELDS, STR_CRITERIA_FIELDS, parseNumber } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

const store = useEvaluationStore()
const field = (key: string) => FIELDS.str.find((f) => f.key === key)!
const group = (keys: string[]) => keys.map(field)
const REVENUE = group(['adr', 'occupancy_pct', 'avg_stay_nights'])
const PER_STAY = group(['cleaning_cost_per_turn', 'platform_fee_pct', 'management_pct', 'str_tax_pct'])
const MONTHLY = group(['monthly_supplies', 'monthly_utilities', 'monthly_insurance', 'monthly_property_taxes', 'monthly_hoa', 'monthly_software', 'monthly_other_fixed'])
const SETUP = group(['furnishing_cost'])

// The optional 12-month table (REQ-1208). A blank month uses the flat value, shown as placeholder text.
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
type Kind = 'occupancy_by_month' | 'adr_by_month'
const COLUMNS: { kind: Kind; flat: 'occupancy_pct' | 'adr'; label: string; max: number }[] = [
  { kind: 'occupancy_by_month', flat: 'occupancy_pct', label: 'Occupancy (percent)', max: 100 },
  { kind: 'adr_by_month', flat: 'adr', label: 'ADR (US dollars per night)', max: 1e12 },
]
const strDraft = computed(() => (store.draft.str ?? {}) as Record<string, unknown>)
const stored = (kind: Kind) => ((strDraft.value[kind] as (number | null)[] | null | undefined) ?? Array(12).fill(null)) as (number | null)[]
const toText = (v: number | null | undefined) => (v === null || v === undefined ? '' : String(v))
const open = ref(stored('occupancy_by_month').concat(stored('adr_by_month')).some((v) => v !== null))
const text = ref<Record<Kind, string[]>>({ occupancy_by_month: stored('occupancy_by_month').map(toText), adr_by_month: stored('adr_by_month').map(toText) })
const local = ref<Record<string, string>>({})
for (const c of COLUMNS) {
  watch(() => stored(c.kind), (v) => {
    // An outside change (reload, server echo) replaces the text only when it differs from what is typed.
    v.forEach((n, i) => {
      if (n !== parseNumber(text.value[c.kind][i] ?? '')) text.value[c.kind][i] = toText(n)
    })
  })
}

const cellId = (kind: Kind, i: number) => `f-str-${kind}-${i}`
const apiError = (kind: Kind, i: number) => {
  if (store.status !== 'failed' || store.error?.code !== 'VALIDATION_ERROR') return ''
  return store.error.detail.find((d) => d.field?.endsWith(`str → ${kind} → ${i}`))?.message ?? ''
}
const cellError = (kind: Kind, i: number) => local.value[`${kind}-${i}`] || apiError(kind, i)
const listError = (kind: Kind) => {
  if (store.status !== 'failed' || store.error?.code !== 'VALIDATION_ERROR') return ''
  return store.error.detail.find((d) => d.field?.endsWith(`str → ${kind}`))?.message ?? ''
}
const flatText = (c: (typeof COLUMNS)[number]) => {
  const v = strDraft.value[c.flat]
  return typeof v === 'number' ? String(v) : ''
}

function onCell(c: (typeof COLUMNS)[number], i: number, v: string) {
  text.value[c.kind][i] = v
  const n = parseNumber(v)
  let msg = ''
  if (n !== null && (!Number.isFinite(n) || n < 0 || n > c.max)) msg = `Enter a value from 0 to ${c.max === 100 ? '100' : '1,000,000,000,000'}.`
  local.value[`${c.kind}-${i}`] = msg
  if (msg) return // an invalid cell never reaches the store, so it cannot block the other fields
  const list = text.value[c.kind].map((t) => parseNumber(t))
  if (list.every((x) => x === null)) {
    if (strDraft.value[c.kind] != null) store.patchInputs({ str: { [c.kind]: null } })
    return
  }
  if (list.some((x, k) => x !== null && local.value[`${c.kind}-${k}`])) return
  store.patchInputs({ str: { [c.kind]: list } })
}
const onBlur = () => {
  if (store.status === 'dirty') void store.flush()
}
</script>

<template>
  <section aria-labelledby="step-title">
    <p>What the property earns by the night and what it costs to run as a short-term rental. Property and financing come from the earlier steps. Values are estimates for decision support. Short-term rental rules and taxes vary by city and state; this app does not check them.</p>

    <PageSection title="Revenue" id="revenue" data-testid="str-revenue">
      <div class="form-grid">
        <FieldInput v-for="f in REVENUE" :key="f.key" :field="f" />
      </div>
      <button type="button" data-testid="str-months-toggle" :aria-expanded="open" aria-controls="str-months" @click="open = !open">
        {{ open ? 'Hide' : 'Show' }} 12-month table (optional)
      </button>
      <div v-show="open" id="str-months" data-testid="str-months">
        <p>Set occupancy and ADR for the months that differ. A month left blank uses the flat value above.</p>
        <p v-for="c in COLUMNS" :key="c.kind" class="field-error-line">
          <small v-if="listError(c.kind)" class="field-error" role="alert">{{ c.label }}: {{ listError(c.kind) }}</small>
        </p>
        <table>
          <caption class="sr-only">Optional monthly occupancy and average daily rate</caption>
          <thead>
            <tr>
              <th scope="col">Month</th>
              <th v-for="c in COLUMNS" :key="c.kind" scope="col">{{ c.label }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(m, i) in MONTHS" :key="m">
              <th scope="row">{{ m }}</th>
              <td v-for="c in COLUMNS" :key="c.kind">
                <input
                  :id="cellId(c.kind, i)"
                  type="text"
                  inputmode="decimal"
                  autocomplete="off"
                  :value="text[c.kind][i]"
                  :placeholder="flatText(c)"
                  :aria-label="`${m} ${c.label}`"
                  :aria-invalid="cellError(c.kind, i) ? 'true' : undefined"
                  :aria-describedby="cellError(c.kind, i) ? `${cellId(c.kind, i)}-err` : undefined"
                  @input="(e) => onCell(c, i, (e.target as HTMLInputElement).value)"
                  @blur="onBlur"
                />
                <small v-if="cellError(c.kind, i)" :id="`${cellId(c.kind, i)}-err`" class="field-error">{{ cellError(c.kind, i) }}</small>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </PageSection>

    <PageSection title="Costs per stay and per revenue" id="per-stay">
      <p>Cleaning is your net cost per turnover; any fee the guest pays is not modeled. The STR tax is deducted as a percent of revenue and is an assumption, because lodging taxes are often collected from guests and remitted.</p>
      <div class="form-grid">
        <FieldInput v-for="f in PER_STAY" :key="f.key" :field="f" />
      </div>
    </PageSection>

    <PageSection title="Monthly operating costs" id="monthly">
      <div class="form-grid">
        <FieldInput v-for="f in MONTHLY" :key="f.key" :field="f" />
      </div>
    </PageSection>

    <PageSection title="Setup" id="setup">
      <p>Furnishing and setup is added to the cash you invest. It does not reduce NOI.</p>
      <div class="form-grid">
        <FieldInput v-for="f in SETUP" :key="f.key" :field="f" />
      </div>
    </PageSection>

    <PageSection title="Criteria" id="crit" data-testid="str-criteria">
      <p>Benchmarks the verdict uses. Defaults are labeled assumptions until you confirm a value. The DSCR target applies to financed purchases only.</p>
      <div class="form-grid">
        <FieldInput v-for="f in STR_CRITERIA_FIELDS" :key="f.key" :field="f" />
      </div>
    </PageSection>
  </section>
</template>

<style scoped>
table { border-collapse: collapse; margin-top: var(--space-2); font-size: var(--text-sm); }
th, td { text-align: left; padding: var(--space-1) var(--space-3); border-bottom: var(--border); vertical-align: top; }
input { font: inherit; padding: var(--space-1) var(--space-2); width: 9rem; min-width: 0; }
.field-error { display: block; color: var(--status-danger-text); font-weight: 600; }
.field-error::before { content: 'Error: '; }
[aria-invalid='true'] { border: var(--focus-width) solid var(--status-danger-text); }
</style>
