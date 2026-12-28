<script setup lang="ts">
import Button from 'primevue/button'
import { computed, onMounted, ref, watch } from 'vue'

import { ApiError, getProviderState, lookupProvider, type LookupResult, type ProviderSourceKey } from '@/api/client'
import { formatCurrencyWhole, formatNumber } from '@/format'
import { useEvaluationStore } from '@/stores/evaluation'

type Obj = Record<string, unknown>
interface Row {
  key: ProviderSourceKey
  group: string
  label: string
  value: number | string | null
  text: string
  range: string
  saved: string
  hasSaved: boolean
  blocked: string // why there is no apply button
  button: string
  note?: string
}

const SINGLE_UNIT = ['Single-Family', 'Condo', 'Townhome']
const store = useEvaluationStore()
const ready = ref(false) // key and consent both exist (5a status route; not a provider call)
const result = ref<LookupResult | null>(null)
const busy = ref(false)
const error = ref('')

onMounted(async () => {
  try {
    const s = await getProviderState()
    ready.value = s.configured && s.consent
  } catch {
    ready.value = false // hosted mode or unreadable status: the panel stays hidden
  }
})

// A conflict or reload changes what is saved, so results and buttons are re-derived by a fresh click.
watch(() => [store.revision, store.status === 'conflict'], () => { result.value = null })

const grp = (g: string) => (store.inputs[g] ?? {}) as Obj
const address = computed(() => String(grp('property').address ?? '').trim())
const visible = computed(() => ready.value && !store.archived && address.value.length >= 5)

async function lookup() {
  busy.value = true
  error.value = ''
  result.value = null
  try {
    result.value = await lookupProvider(address.value)
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'The lookup failed.'
  } finally {
    busy.value = false
  }
}

const usd = (n: number) => formatCurrencyWhole(n) ?? ''
const fmtNum = (n: number) => formatNumber(n) ?? ''
const asRange = (lo: number | null, hi: number | null) => (lo === null || hi === null ? '' : `${usd(lo)} to ${usd(hi)}`)
const missing = (field: string) => (((store.results.missing_fields_by_step as Obj | undefined)?.property as string[] | undefined) ?? []).includes(field)

const rows = computed<Row[]>(() => {
  const r = result.value
  if (!r) return []
  const prop = r.property.status === 'available' ? r.property.data : null
  const rent = r.rent.status === 'available' ? r.rent.data : null
  const val = r.value.status === 'available' ? r.value.data : null
  const p = grp('property')
  const unitCount = p.unit_count
  const suggestedType = prop?.asset_type_suggestion ?? null
  // A provider type with no mapping (multi-family and the like) must not be treated as a single unit.
  const providerSaysMulti = !!prop?.property_type && suggestedType === null && unitCount !== 1
  const single = !providerSaysMulti && (unitCount === 1 || SINGLE_UNIT.includes(String(p.asset_type)) || (suggestedType !== null && SINGLE_UNIT.includes(suggestedType)))
  const itemized = (grp('expenses').mode ?? null) === 'itemized'
  const has = (g: string, k: string, unsetDefault = false) => grp(g)[k] !== null && grp(g)[k] !== undefined && grp(g)[k] !== '' && !unsetDefault
  const make = (row: Omit<Row, 'hasSaved' | 'button' | 'saved'> & { unsetDefault?: boolean }): Row => {
    const g = grp(row.group)[row.key]
    const hasSaved = has(row.group, row.key, row.unsetDefault)
    const savedText = hasSaved ? (typeof g === 'number' && row.group !== 'property' ? usd(g) : String(g)) : ''
    const equal = hasSaved && g === row.value
    return { ...row, hasSaved, saved: savedText, button: hasSaved ? (equal ? 'Record source' : 'Replace') : 'Use this' }
  }
  const list: Row[] = []
  const sq = prop?.square_feet ?? null
  list.push(make({ key: 'sq_ft', group: 'property', label: 'Square feet', value: sq === null ? null : Math.round(sq), text: sq === null ? 'Unavailable' : fmtNum(Math.round(sq)), range: '', blocked: '', unsetDefault: missing('sq_ft') }))
  const yb = prop?.year_built ?? null
  list.push(make({ key: 'year_built', group: 'property', label: 'Year built', value: yb, text: yb === null ? 'Unavailable' : String(yb), range: '', blocked: '', unsetDefault: missing('year_built') }))
  list.push(make({
    key: 'asset_type', group: 'property', label: 'Asset type', value: suggestedType,
    text: suggestedType ?? 'Unavailable', range: '',
    blocked: suggestedType === null && prop?.property_type ? `RentCast lists this as "${prop.property_type}", which does not match one asset type in this app. Choose the asset type yourself.` : '',
  }))
  const rv = rent?.estimate ?? null
  list.push(make({
    key: 'monthly_rent', group: 'income', label: 'Monthly rent (per unit)', value: rv, text: rv === null ? 'Unavailable' : usd(rv),
    range: rent ? asRange(rent.range_low, rent.range_high) : '',
    note: unitCount === 1 && !!prop?.property_type && suggestedType === null ? 'RentCast reports a multi-family property; this rent estimate is per unit.' : undefined,
    blocked: rv !== null && !single ? 'This is a per-unit estimate and this property may have several units. Shown for reference only; enter the total rent yourself.' : '',
  }))
  const tx = prop?.latest_annual_property_tax ?? null
  list.push(make({
    key: 'annual_property_taxes', group: 'expenses', label: 'Annual property tax', value: tx,
    text: tx === null ? 'Unavailable' : `${usd(tx)}${prop?.tax_year ? ` (${prop.tax_year})` : ''}`, range: '',
    blocked: tx !== null && !itemized ? 'Property tax is used only when expenses are entered as itemized. Switch the expense method on the Expenses step to use it.' : '',
    note: itemized ? 'Applying this saves the expenses group, which sets any itemized expense you have not entered to 0.' : undefined,
  }))
  const av = val?.estimate ?? null
  list.push({
    ...make({ key: 'arv', group: 'value_add', label: 'Value estimate (as-is market value, not after repair)', value: av, text: av === null ? 'Unavailable' : usd(av), range: val ? asRange(val.range_low, val.range_high) : '', blocked: '' }),
    button: 'Use as ARV (as-is value, not after repair)',
  })
  return list
})

const reference = computed(() => {
  const d = result.value?.property.status === 'available' ? result.value.property.data : null
  const c = (result.value?.rent.status === 'available' ? result.value.rent.data.comparable_count : null) ?? null
  return d ? [['Bedrooms', d.bedrooms], ['Bathrooms', d.bathrooms], ['Lot size', d.lot_size], ['Rent comparables', c]] as const : []
})
const show = (v: number | null) => (v === null ? 'Unavailable' : fmtNum(v))
const sectionMessages = computed(() => (result.value ? (['property', 'rent', 'value'] as const).flatMap((k) => { const s = result.value![k]; return s.status === 'unavailable' ? [s.message] : [] }) : []))

function retrievedAt(key: ProviderSourceKey): string {
  const r = result.value!
  const s = key === 'monthly_rent' ? r.rent : key === 'arv' ? r.value : r.property
  return s.status === 'available' ? s.data.retrieved_at : ''
}

async function apply(row: Row) {
  if (row.value === null || store.archived) return
  const r = result.value!
  const est = row.key === 'monthly_rent' ? r.rent : row.key === 'arv' ? r.value : null
  const range = est && est.status === 'available' && est.data.range_low !== null && est.data.range_high !== null ? { range_low: est.data.range_low, range_high: est.data.range_high } : {}
  // Same save path as a typed edit (debounce skipped), so revision conflicts behave as today.
  store.patchInputs({
    [row.group]: { [row.key]: row.value },
    provider_sources: { [row.key]: { provider: 'RentCast', retrieved_at: retrievedAt(row.key), value: row.value, ...range } },
  })
  await store.flush()
}
</script>

<template>
  <section v-if="visible" aria-labelledby="suggest-h" class="suggest">
    <h2 id="suggest-h">Property data from RentCast</h2>
    <p>This lookup sends the saved address to RentCast and uses up to 3 requests from your RentCast quota. Nothing is saved until you click a button for one value.</p>
    <Button type="button" data-testid="lookup-run" :disabled="busy" @click="lookup" severity="secondary" label="Look up property data"/>
    <p v-if="error" role="alert">{{ error }}</p>
    <div v-if="result" data-testid="suggestions" aria-live="polite">
      <p v-for="m in sectionMessages" :key="m">{{ m }}</p>
      <ul>
        <li v-for="row in rows" :key="row.key" :data-testid="`sug-${row.key}`">
          <strong>{{ row.label }}:</strong> <span data-testid="sug-value">{{ row.text }}</span>
          <template v-if="row.value !== null">
            <span v-if="row.range"> (provider range {{ row.range }})</span>
            <span> RentCast, {{ retrievedAt(row.key).slice(0, 10) }}.</span>
          </template>
          <span v-if="row.hasSaved" data-testid="sug-saved"> Saved value: {{ row.saved }}.</span>
          <template v-if="row.value !== null">
            <Button v-if="!row.blocked" type="button" :data-testid="`apply-${row.key}`" :aria-label="`${row.button} ${row.label}`" @click="apply(row)" severity="secondary">{{ row.button }}</Button>
            <span v-else data-testid="sug-why"> {{ row.blocked }}</span>
            <small v-if="row.note && !row.blocked" class="field-help"> {{ row.note }}</small>
          </template>
        </li>
      </ul>
      <p v-for="[label, v] in reference" :key="label" class="field-help">{{ label }} (reference only): {{ show(v) }}</p>
      <p class="field-help">Provider values are estimates for decision support, not appraisals or guaranteed figures. The value estimate is the current as-is market value, not an after-repair value.</p>
    </div>
  </section>
</template>

<style scoped>
.suggest { margin-top: var(--space-5); }
.field-help { color: var(--color-text-muted); }
</style>
