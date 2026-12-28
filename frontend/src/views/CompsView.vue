<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import { acceptComps, ApiError, getComps, putComps, type CompCondition, type CompItem, type CompsResponse } from '@/api/client'
import { formatCurrency, formatNumber } from '@/format'

// REQ-1804. Every price, adjusted price, median, range and per-square-foot value comes from the API (ADR-6).
const route = useRoute()
const id = String(route.params.id)
const data = ref<CompsResponse | null>(null)
const loading = ref(true)
const error = ref('')
const notice = ref('')
const busy = ref(false)

const CONDITIONS: CompCondition[] = ['poor', 'fair', 'average', 'good', 'renovated']
const MAX_ADJUSTMENTS = 8
const MAX_COMPS = 12

interface Form {
  address: string; sale_price: string; sq_ft: string; sold_date: string; distance_miles: string
  condition: string; notes: string; adjustments: { label: string; amount: string }[]
}
const blank = (): Form => ({ address: '', sale_price: '', sq_ft: '', sold_date: '', distance_miles: '', condition: '', notes: '', adjustments: [] })
const form = ref<Form>(blank())
const editing = ref<number | null>(null) // index in data.items, null = adding
const errors = ref<Record<string, string>>({})

const items = computed(() => data.value?.items ?? [])
const result = computed(() => data.value?.result ?? null)
const accepted = computed(() => data.value?.accepted ?? null)
const rows = computed(() =>
  items.value.map((c, i) => ({ ...c, i, calc: result.value?.comps.find((r) => r.id === c.id) ?? null })),
)
const suggestionChanged = computed(() => !!accepted.value && result.value?.arv_suggestion !== accepted.value.arv)
const CONF: Record<string, string> = { high: 'High', medium: 'Medium', low: 'Low' }

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await getComps(id)
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not load comps.'
  } finally {
    loading.value = false
  }
}
onMounted(load)

const num = (t: string) => (t.trim() === '' ? NaN : Number(t))

function validate(): Record<string, string> {
  const f = form.value
  const e: Record<string, string> = {}
  if (!f.address.trim()) e.address = 'Enter the comp address.'
  if (!(num(f.sale_price) > 0)) e.sale_price = 'Enter a sale price greater than 0.'
  if (!(Number.isInteger(num(f.sq_ft)) && num(f.sq_ft) > 0)) e.sq_ft = 'Enter whole square feet greater than 0.'
  if (!f.sold_date) e.sold_date = 'Enter the sold date.'
  if (f.distance_miles.trim() !== '' && !(num(f.distance_miles) >= 0)) e.distance_miles = 'Enter a distance of 0 or more.'
  f.adjustments.forEach((a, n) => {
    if (!a.label.trim()) e[`adj_label_${n}`] = 'Enter an adjustment label.'
    if (!Number.isFinite(num(a.amount)) || num(a.amount) === 0) e[`adj_amount_${n}`] = 'Enter a nonzero amount. Use a minus sign to subtract.'
  })
  return e
}

function toItem(): CompItem {
  const f = form.value
  return {
    id: editing.value === null ? null : items.value[editing.value]?.id,
    address: f.address.trim(),
    sale_price: Number(f.sale_price),
    sq_ft: Number(f.sq_ft),
    sold_date: f.sold_date,
    distance_miles: f.distance_miles.trim() === '' ? null : Number(f.distance_miles),
    condition: (f.condition || null) as CompCondition | null,
    notes: f.notes.trim() || null,
    adjustments: f.adjustments.map((a) => ({ label: a.label.trim(), amount: Number(a.amount) })),
  }
}

async function replaceAll(next: CompItem[], done: string) {
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    data.value = await putComps(id, next)
    notice.value = done
    return true
  } catch (e) {
    error.value = e instanceof ApiError ? [e.message, ...e.detail.map((d) => d.message)].filter(Boolean).join(' ') : 'Could not save comps.'
    return false
  } finally {
    busy.value = false
  }
}

async function submit() {
  errors.value = validate()
  if (Object.keys(errors.value).length) return
  const next = [...items.value]
  if (editing.value === null) next.push(toItem())
  else next[editing.value] = toItem()
  if (await replaceAll(next, editing.value === null ? 'Comp added.' : 'Comp updated.')) reset()
}
const reset = () => { form.value = blank(); editing.value = null; errors.value = {} }
function edit(i: number) {
  const c = items.value[i]!
  editing.value = i
  errors.value = {}
  form.value = {
    address: c.address, sale_price: String(c.sale_price), sq_ft: String(c.sq_ft), sold_date: c.sold_date,
    distance_miles: c.distance_miles == null ? '' : String(c.distance_miles), condition: c.condition ?? '', notes: c.notes ?? '',
    adjustments: c.adjustments.map((a) => ({ label: a.label, amount: String(a.amount) })),
  }
}
const remove = (i: number) => replaceAll(items.value.filter((_, n) => n !== i), 'Comp removed.')
const addAdjustment = () => form.value.adjustments.push({ label: '', amount: '' })
const removeAdjustment = (n: number) => form.value.adjustments.splice(n, 1)

async function accept() {
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await acceptComps(id)
    data.value = await getComps(id)
    notice.value = 'ARV updated from your comps.'
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not accept the suggestion.'
  } finally {
    busy.value = false
  }
}

const err = (k: string) => errors.value[k]
const desc = (k: string) => (errors.value[k] ? `err-${k}` : undefined)
</script>

<template>
  <h1 tabindex="-1">Comps and ARV</h1>
  <EvaluationTabs current="comps" :id="id" />
  <p class="disclaimer page-lede">
    Comps are your own entries. Results are estimates for decision support, not an appraisal or valuation advice.
  </p>
  <p v-if="loading" role="status">Loading comps…</p>
  <div v-else-if="!data" role="alert">
    <p>{{ error }}</p>
    <Button type="button" label="Try again" severity="secondary" @click="load" />
  </div>
  <template v-else>
    <p v-if="error" role="alert" data-testid="comps-error">{{ error }}</p>
    <p v-if="notice" role="status" data-testid="comps-notice">{{ notice }}</p>

    <section aria-labelledby="results-h" class="results">
      <h2 id="results-h">ARV suggestion</h2>
      <div role="status" aria-live="polite" data-testid="comps-results">
        <template v-if="result && result.arv_suggestion !== null">
          <p>
            ARV suggestion <strong data-testid="comps-arv">{{ formatCurrency(result.arv_suggestion) }}</strong>, range
            <span data-testid="comps-range">{{ formatCurrency(result.range_low) }} to {{ formatCurrency(result.range_high) }}</span>,
            <span data-testid="comps-confidence">{{ CONF[result.confidence ?? 'low'] }} confidence</span>
            (spread-based) from {{ result.included_count }} comps.
          </p>
        </template>
        <p v-else data-testid="comps-unknown">ARV suggestion: Unknown. {{ result?.reason }}</p>
      </div>
      <p class="muted">
        Confidence is High with 5 or more comps and a spread of 10% or less, Medium with 3 or more and 20% or less, otherwise Low.
        These thresholds are assumptions, not market-validated.
      </p>
      <p v-if="accepted" data-testid="comps-accepted">
        Accepted ARV {{ formatCurrency(accepted.arv) }} from {{ accepted.comp_count }} comps.
        <span v-if="suggestionChanged" data-testid="comps-changed">
          Suggestion changed since you accepted: now {{ formatCurrency(result?.arv_suggestion ?? null) ?? 'Unknown' }}, accepted {{ formatCurrency(accepted.arv) }}.
          ARV changes only when you accept again.
        </span>
      </p>
      <p>
        <Button
          type="button"
          label="Accept as ARV"
          data-testid="accept-arv"
          :disabled="busy || !result || result.arv_suggestion === null"
          :aria-describedby="result?.arv_suggestion === null ? 'accept-reason' : undefined"
          @click="accept"
        />
        <span v-if="result?.arv_suggestion === null" id="accept-reason" class="muted"> {{ result.reason }}</span>
      </p>
      <p>
        <router-link :to="{ name: 'deal-step', params: { id, step: 'value_add' } }" custom v-slot="{ navigate, href }"><Button as="a" :href="href" label="Back to Rehab and ARV" severity="secondary" @click="navigate" /></router-link>
      </p>
    </section>

    <section aria-labelledby="comps-h">
      <h2 id="comps-h">Comparable sales ({{ items.length }} of {{ MAX_COMPS }})</h2>
      <EmptyState v-if="!items.length" title="No comps yet. Add at least 3 sold comps below." />
      <div v-else class="table-wrap">
        <DataTable :value="rows" data-key="i" :pt="{ table: { 'aria-label': 'Comparable sales' } }">
          <Column field="address" header="Address" />
          <Column header="Sold">
            <template #body="{ data: c }"><span class="num">{{ c.sold_date }}</span></template>
          </Column>
          <Column header="Sale price">
            <template #body="{ data: c }"><span class="num">{{ formatCurrency(c.sale_price) }}</span></template>
          </Column>
          <Column header="Sq ft">
            <template #body="{ data: c }"><span class="num">{{ formatNumber(c.sq_ft) }}</span></template>
          </Column>
          <Column header="Distance">
            <template #body="{ data: c }">{{ c.distance_miles == null ? 'Unknown' : `${formatNumber(c.distance_miles)} mi` }}</template>
          </Column>
          <Column header="Adjusted price">
            <template #body="{ data: c }">
              <span class="num">{{ c.calc ? formatCurrency(c.calc.adjusted_price) : 'Unknown' }}</span>
              <small v-if="c.calc?.excluded" class="field-error"> Excluded: adjusted price is 0 or less</small>
            </template>
          </Column>
          <Column header="Adjusted per sq ft">
            <template #body="{ data: c }"><span class="num">{{ c.calc ? formatCurrency(c.calc.adjusted_ppsf) : 'Unknown' }}</span></template>
          </Column>
          <Column header="Actions">
            <template #body="{ data: c }">
              <Button type="button" label="Edit" size="small" severity="secondary" :aria-label="`Edit comp ${c.address}`" @click="edit(c.i)" />
              <Button type="button" label="Remove" size="small" severity="secondary" :aria-label="`Remove comp ${c.address}`" :disabled="busy" @click="remove(c.i)" />
            </template>
          </Column>
        </DataTable>
      </div>
    </section>

    <section aria-labelledby="form-h">
      <h2 id="form-h">{{ editing === null ? 'Add a comp' : 'Edit comp' }}</h2>
      <form novalidate class="comp-form" @submit.prevent="submit">
        <div class="field">
          <label for="c-address">Address</label>
          <input id="c-address" v-model="form.address" type="text" maxlength="300" :aria-invalid="err('address') ? 'true' : undefined" :aria-describedby="desc('address')" />
          <small v-if="err('address')" id="err-address" class="field-error">{{ err('address') }}</small>
        </div>
        <div class="field">
          <label for="c-price">Sale price (USD)</label>
          <input id="c-price" v-model="form.sale_price" inputmode="decimal" :aria-invalid="err('sale_price') ? 'true' : undefined" :aria-describedby="desc('sale_price')" />
          <small v-if="err('sale_price')" id="err-sale_price" class="field-error">{{ err('sale_price') }}</small>
        </div>
        <div class="field">
          <label for="c-sqft">Square feet</label>
          <input id="c-sqft" v-model="form.sq_ft" inputmode="numeric" :aria-invalid="err('sq_ft') ? 'true' : undefined" :aria-describedby="desc('sq_ft')" />
          <small v-if="err('sq_ft')" id="err-sq_ft" class="field-error">{{ err('sq_ft') }}</small>
        </div>
        <div class="field">
          <label for="c-date">Sold date</label>
          <input id="c-date" v-model="form.sold_date" type="date" :aria-invalid="err('sold_date') ? 'true' : undefined" :aria-describedby="desc('sold_date')" />
          <small v-if="err('sold_date')" id="err-sold_date" class="field-error">{{ err('sold_date') }}</small>
        </div>
        <div class="field">
          <label for="c-dist">Distance in miles (optional)</label>
          <input id="c-dist" v-model="form.distance_miles" inputmode="decimal" :aria-invalid="err('distance_miles') ? 'true' : undefined" :aria-describedby="desc('distance_miles')" />
          <small v-if="err('distance_miles')" id="err-distance_miles" class="field-error">{{ err('distance_miles') }}</small>
        </div>
        <div class="field">
          <label for="c-cond">Condition (optional)</label>
          <select id="c-cond" v-model="form.condition">
            <option value="">Not set</option>
            <option v-for="c in CONDITIONS" :key="c" :value="c">{{ c }}</option>
          </select>
        </div>
        <div class="field">
          <label for="c-notes">Notes (optional)</label>
          <input id="c-notes" v-model="form.notes" type="text" maxlength="500" />
        </div>

        <fieldset class="field adjustments">
          <legend>Adjustments (signed dollars, up to {{ MAX_ADJUSTMENTS }})</legend>
          <div v-for="(a, n) in form.adjustments" :key="n" class="adj-row">
            <div class="field">
              <label :for="`adj-label-${n}`">Adjustment {{ n + 1 }} label</label>
              <input :id="`adj-label-${n}`" v-model="a.label" type="text" maxlength="80" :aria-invalid="err(`adj_label_${n}`) ? 'true' : undefined" :aria-describedby="desc(`adj_label_${n}`)" />
              <small v-if="err(`adj_label_${n}`)" :id="`err-adj_label_${n}`" class="field-error">{{ err(`adj_label_${n}`) }}</small>
            </div>
            <div class="field">
              <label :for="`adj-amount-${n}`">Adjustment {{ n + 1 }} amount (USD)</label>
              <input :id="`adj-amount-${n}`" v-model="a.amount" inputmode="decimal" :aria-invalid="err(`adj_amount_${n}`) ? 'true' : undefined" :aria-describedby="desc(`adj_amount_${n}`)" />
              <small v-if="err(`adj_amount_${n}`)" :id="`err-adj_amount_${n}`" class="field-error">{{ err(`adj_amount_${n}`) }}</small>
            </div>
            <Button type="button" label="Remove adjustment" size="small" severity="secondary" :aria-label="`Remove adjustment ${n + 1}`" @click="removeAdjustment(n)" />
          </div>
          <Button type="button" label="Add adjustment" size="small" severity="secondary" :disabled="form.adjustments.length >= MAX_ADJUSTMENTS" @click="addAdjustment" />
        </fieldset>

        <div class="actions">
          <Button type="submit" :label="editing === null ? 'Add comp' : 'Save comp'" data-testid="save-comp" :disabled="busy || (editing === null && items.length >= MAX_COMPS)" />
          <Button v-if="editing !== null" type="button" label="Cancel" severity="secondary" @click="reset" />
        </div>
      </form>
    </section>
  </template>
</template>

<style scoped>
.table-wrap { overflow-x: auto; }
.muted { color: var(--color-text-muted); font-size: var(--text-sm); }
.comp-form { display: grid; gap: var(--space-3); max-width: 32rem; }
.field { display: grid; gap: var(--space-1); min-width: 0; }
.field label, .field legend { font-weight: 600; font-size: var(--text-sm); }
.field input, .field select { font: inherit; padding: var(--space-2); min-width: 0; }
.field-error { color: var(--status-danger-text); }
.adjustments { border: var(--border); padding: var(--space-3); }
.adj-row { display: grid; gap: var(--space-2); margin-bottom: var(--space-3); }
.actions { display: flex; flex-wrap: wrap; gap: var(--space-2); }
</style>
