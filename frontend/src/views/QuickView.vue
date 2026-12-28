<script setup lang="ts">
// Phase 15 Quick mode: about five inputs, a stateless verdict, visible Suggested defaults (REQ-1602 to REQ-1611).
// The screen sends typed values and shows returned values; it computes no money (ADR-6).
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import {
  ApiError,
  archiveEvaluation,
  createEvaluation,
  quickAnalyze,
  updateEvaluation,
  type QuickRequest,
  type QuickResult,
} from '@/api/client'
import KpiGrid from '@/components/ui/KpiGrid.vue'
import KpiTile from '@/components/ui/KpiTile.vue'
import PageSection from '@/components/ui/PageSection.vue'
import { ASSESSMENT_LABELS, formatCurrency, formatPercent, formatRatio } from '@/format'
import { parseNumber } from '@/stepFields'

const router = useRouter()
const DEBOUNCE_MS = 400
const ESTIMATE_NOTE = 'Estimate for decision support, not advice.'

const name = ref('')
const address = ref('')
const price = ref('')
const rent = ref('')
const expenses = ref('')
const purchaseMode = ref<'cash' | 'financed'>('financed')
const downPayment = ref('')
// Edited assumption text by key; a key present here is a user value (REQ-1609).
const edited = ref<Record<string, string>>({})

const result = ref<QuickResult | null>(null)
const loading = ref(false)
const netError = ref<string | null>(null)
const fieldErrors = ref<Record<string, string>>({})

const money = (text: string): number | null | 'bad' => {
  const n = parseNumber(text)
  return n === null ? null : Number.isFinite(n) && n >= 0 ? n : 'bad'
}

const MONEY_FIELDS = [
  { key: 'purchase_price', label: 'Purchase price', ref: price, id: 'q-price' },
  { key: 'monthly_rent', label: 'Monthly rent', ref: rent, id: 'q-rent' },
  { key: 'monthly_expenses', label: 'Monthly expenses (total)', ref: expenses, id: 'q-expenses' },
] as const

const financed = computed(() => purchaseMode.value === 'financed')

/** Local input checks only; null means the field is not entered yet. */
const parsed = computed(() => {
  const errs: Record<string, string> = {}
  const vals: Record<string, number | null> = {}
  const fields = [...MONEY_FIELDS.map((f) => ({ key: f.key, text: f.ref.value })), ...(financed.value ? [{ key: 'down_payment', text: downPayment.value }] : [])]
  for (const f of fields) {
    const v = money(f.text)
    if (v === 'bad') errs[f.key] = 'Enter a number that is 0 or more.'
    vals[f.key] = v === 'bad' ? null : v
  }
  if (vals.purchase_price === 0) errs.purchase_price = 'Enter a price above 0.'
  for (const [key, text] of Object.entries(edited.value)) {
    const v = money(text)
    if (v === 'bad' || v === null) errs[key] = 'Enter a number that is 0 or more.'
  }
  return { errs, vals }
})

const needed = computed(() => {
  const { vals, errs } = parsed.value
  const rows: [string, string][] = [
    ['purchase_price', 'purchase price'],
    ['monthly_rent', 'monthly rent'],
    ['monthly_expenses', 'monthly expenses'],
    ...(financed.value ? ([['down_payment', 'down payment']] as [string, string][]) : []),
  ]
  return rows.filter(([k]) => vals[k] == null || errs[k]).map(([, label]) => label)
})

function buildRequest(): QuickRequest | null {
  const { vals, errs } = parsed.value
  if (needed.value.length || Object.keys(errs).length) return null
  const body: Record<string, unknown> = {
    mode: 'QUICK',
    strategy: 'ltr',
    use_suggestions: true,
    purchase_price: vals.purchase_price,
    monthly_rent: vals.monthly_rent,
    monthly_expenses: vals.monthly_expenses,
    purchase_mode: purchaseMode.value,
    ...(financed.value ? { down_payment: vals.down_payment } : {}),
    ...(name.value.trim() ? { name: name.value.trim() } : {}),
    ...(address.value.trim() ? { address: address.value.trim() } : {}),
  }
  for (const [key, text] of Object.entries(edited.value)) {
    if (!financed.value && (key === 'interest_rate_pct' || key === 'term_years')) continue
    body[key] = parseNumber(text)
  }
  return body as unknown as QuickRequest
}

let timer: ReturnType<typeof setTimeout> | undefined
let seq = 0
async function run() {
  const body = buildRequest()
  const mine = ++seq
  if (!body) {
    // A required input is missing: ghost state. A bad assumption edit only shows its field error.
    if (needed.value.length) result.value = null
    loading.value = false
    return
  }
  loading.value = true
  netError.value = null
  fieldErrors.value = {}
  try {
    const res = await quickAnalyze(body)
    if (mine === seq) result.value = res
  } catch (e) {
    if (mine !== seq) return
    if (e instanceof ApiError && e.status === 422 && e.detail.length) {
      for (const d of e.detail) {
        const key = d.field?.split(/\W+/).pop()
        if (key) fieldErrors.value[key] = d.message ?? 'Invalid value.'
      }
    }
    netError.value = e instanceof ApiError ? e.message : 'Could not get a verdict.'
  } finally {
    if (mine === seq) loading.value = false
  }
}

// Debounce 400 ms after the last keystroke (D10); the old result stays, dimmed, until the answer.
watch(
  [price, rent, expenses, purchaseMode, downPayment, edited, name, address],
  () => {
    clearTimeout(timer)
    timer = setTimeout(run, DEBOUNCE_MS)
  },
  { deep: true },
)
onBeforeUnmount(() => {
  clearTimeout(timer)
  seq++
})

const suggestedCount = computed(() => result.value?.assumptions.filter((a) => a.source === 'suggestion').length ?? 0)
const estimateTag = computed(() => (suggestedCount.value > 0 ? 'Quick estimate, based on assumptions' : 'Quick estimate'))
const verdictLabel = computed(() => (result.value ? (ASSESSMENT_LABELS[result.value.verdict.status] ?? result.value.verdict.status) : null))

const assumptionText = (key: string, value: number) => (key in edited.value ? edited.value[key] : String(value))
const assumptionTag = (key: string, source: string) => (key in edited.value || source === 'user' ? 'Edited' : 'Suggested')
const unitSuffix = (unit: string) => (unit === 'percent' ? '%' : unit === 'years' ? 'years' : 'USD')

function editAssumption(key: string, text: string) {
  edited.value = { ...edited.value, [key]: text }
}
function resetAssumption(key: string) {
  const rest = { ...edited.value }
  delete rest[key]
  edited.value = rest
}

const KPIS = [
  ['monthly_cash_flow', 'Monthly cash flow', formatCurrency],
  ['cash_on_cash_return', 'Cash-on-cash return', formatPercent],
  ['cap_rate', 'Cap rate', formatPercent],
  ['dscr', 'DSCR', formatRatio],
  ['noi', 'Net operating income (annual)', formatCurrency],
  ['total_cash_required', 'Total cash required', formatCurrency],
] as const

// Go deeper (REQ-1611): create, update with user values only, then open the first incomplete step.
const STEP_ORDER = ['property', 'income', 'financing', 'expenses'] as const
const deeper = ref<'idle' | 'working' | 'update_failed'>('idle')
const deeperError = ref<string | null>(null)
let createdId: string | null = null
let createdRevision = 0

function userInputs() {
  const { vals } = parsed.value
  const e = (k: string) => (k in edited.value ? parseNumber(edited.value[k] ?? '') : undefined)
  const pick = (o: Record<string, unknown>) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined))
  const financing = pick({
    purchase_mode: purchaseMode.value,
    ...(financed.value ? { mode: 'Down Payment $', down_payment: vals.down_payment } : {}),
    closing_costs_pct: e('closing_costs_pct'),
    ...(financed.value ? { interest_rate_pct: e('interest_rate_pct'), term_years: e('term_years') } : {}),
  })
  return pick({
    purchase_price: vals.purchase_price,
    rent_ready_repairs: e('rent_ready_repairs'),
    income: pick({ monthly_rent: vals.monthly_rent, vacancy_pct: e('vacancy_pct') }),
    expenses: { mode: 'monthly_total', total_amount: vals.monthly_expenses },
    financing,
  })
}

async function saveAndOpen() {
  const detail = await updateEvaluation(createdId!, { expected_revision: createdRevision, inputs: userInputs() } as never)
  const by = (detail.results.missing_fields_by_step ?? {}) as Record<string, string[]>
  const step = STEP_ORDER.find((s) => by[s]?.length) ?? 'analysis'
  await router.push(`/app/deals/${createdId}/${step}`)
}

async function goDeeper() {
  if (!result.value || deeper.value === 'working') return
  deeper.value = 'working'
  deeperError.value = null
  try {
    // The API requires a non-empty address; the placeholder is replaced in the Property step.
    const created = await createEvaluation({ name: name.value.trim() || 'Quick analysis', address: address.value.trim() || 'Address not entered' })
    createdId = created.id
    createdRevision = created.revision
  } catch (e) {
    deeper.value = 'idle'
    deeperError.value = e instanceof ApiError ? e.message : 'Could not create the evaluation.'
    return
  }
  await attemptUpdate()
}

async function attemptUpdate() {
  deeper.value = 'working'
  try {
    await saveAndOpen()
    deeper.value = 'idle'
  } catch (e) {
    deeper.value = 'update_failed'
    deeperError.value = e instanceof ApiError ? e.message : 'Could not save the values.'
  }
}

async function cancelDeeper() {
  const id = createdId
  try {
    if (id) await archiveEvaluation(id)
    deeperError.value = null
  } catch {
    deeperError.value = 'Could not remove the unfinished evaluation. It stays in Deals under the name shown there.'
  }
  createdId = null
  deeper.value = 'idle'
}
</script>

<template>
  <h1 tabindex="-1">Quick verdict</h1>
  <p class="muted">Five inputs, a first read. Values you do not enter are filled with suggestions you can edit.</p>

  <PageSection title="Inputs" id="quick-inputs">
    <div class="quick-grid">
      <p v-for="f in MONEY_FIELDS" :key="f.id" class="quick-field">
        <label :for="f.id">{{ f.label }} (USD)</label>
        <InputText
          :id="f.id"
          v-model="f.ref.value"
          inputmode="decimal"
          autocomplete="off"
          :invalid="!!(parsed.errs[f.key] || fieldErrors[f.key])"
          :aria-describedby="parsed.errs[f.key] || fieldErrors[f.key] ? `${f.id}-err` : undefined"
        />
        <small v-if="parsed.errs[f.key] || fieldErrors[f.key]" :id="`${f.id}-err`" role="alert">{{ parsed.errs[f.key] || fieldErrors[f.key] }}</small>
      </p>
      <fieldset class="quick-field">
        <legend>Purchase type</legend>
        <label class="inline"><input v-model="purchaseMode" type="radio" name="q-mode" value="financed" /> Financed</label>
        <label class="inline"><input v-model="purchaseMode" type="radio" name="q-mode" value="cash" /> Cash</label>
      </fieldset>
      <p v-if="financed" class="quick-field">
        <label for="q-down">Down payment (USD)</label>
        <InputText
          id="q-down"
          v-model="downPayment"
          inputmode="decimal"
          autocomplete="off"
          :invalid="!!(parsed.errs.down_payment || fieldErrors.down_payment)"
          :aria-describedby="parsed.errs.down_payment || fieldErrors.down_payment ? 'q-down-err' : undefined"
        />
        <small v-if="parsed.errs.down_payment || fieldErrors.down_payment" id="q-down-err" role="alert">{{ parsed.errs.down_payment || fieldErrors.down_payment }}</small>
      </p>
      <p class="quick-field">
        <label for="q-name">Name (optional)</label>
        <InputText id="q-name" v-model="name" maxlength="120" autocomplete="off" />
      </p>
      <p class="quick-field">
        <label for="q-address">Address (optional)</label>
        <InputText id="q-address" v-model="address" maxlength="300" autocomplete="off" />
      </p>
    </div>
  </PageSection>

  <PageSection title="Verdict" id="quick-verdict">
    <div aria-live="polite" :class="{ dimmed: loading }" data-testid="quick-results" :aria-busy="loading">
      <template v-if="result">
        <p>
          <strong data-testid="quick-verdict-status">{{ verdictLabel }}</strong>
          <span class="tag" data-testid="quick-estimate-tag">{{ estimateTag }}</span>
        </p>
        <p data-testid="quick-assumption-count">{{ suggestedCount }} suggested {{ suggestedCount === 1 ? 'value' : 'values' }} used.</p>
        <p v-if="!result.complete" data-testid="quick-missing">Still needed: {{ result.missing_fields.join(', ') }}.</p>
      </template>
      <template v-else>
        <p data-testid="quick-needed">Add {{ needed.length ? needed.join(', ') : 'valid values' }} to see a verdict.</p>
      </template>
      <KpiGrid>
        <KpiTile v-for="[key, label, fmt] in KPIS" :key="key" :label="label" :value="result ? fmt(result.outputs[key]) : null" :value-testid="`quick-kpi-${key}`" />
      </KpiGrid>
      <p class="muted" data-testid="quick-disclaimer">{{ ESTIMATE_NOTE }}</p>
    </div>
    <Message v-if="netError" severity="error" role="alert">
      {{ netError }} <Button label="Retry" size="small" class="target" @click="run" />
    </Message>
  </PageSection>

  <PageSection v-if="result" title="Assumptions" id="quick-assumptions">
    <details open>
      <summary class="target">Assumptions used</summary>
      <ul class="plain">
        <li v-for="a in result.assumptions" :key="a.key" class="quick-field">
          <label :for="`q-a-${a.key}`">{{ a.label }} ({{ unitSuffix(a.unit) }})</label>
          <InputText
            :id="`q-a-${a.key}`"
            :model-value="assumptionText(a.key, a.value)"
            inputmode="decimal"
            autocomplete="off"
            :aria-describedby="`q-a-${a.key}-tag${parsed.errs[a.key] ? ` q-a-${a.key}-err` : ''}`"
            @update:model-value="editAssumption(a.key, String($event ?? ''))"
          />
          <span :id="`q-a-${a.key}-tag`" class="tag" :data-testid="`quick-tag-${a.key}`">{{ assumptionTag(a.key, a.source) }}</span>
          <Button v-if="a.key in edited" label="Reset to suggested" size="small" class="target" :aria-label="`Reset ${a.label} to suggested`" @click="resetAssumption(a.key)" />
          <small v-if="parsed.errs[a.key]" :id="`q-a-${a.key}-err`" role="alert">{{ parsed.errs[a.key] }}</small>
        </li>
      </ul>
    </details>
    <p>
      <Button label="Go deeper" class="target" :loading="deeper === 'working'" data-testid="quick-deeper" @click="goDeeper" />
    </p>
    <Message v-if="deeperError" severity="error" role="alert" data-testid="quick-deeper-error">
      {{ deeperError }}
      <template v-if="deeper === 'update_failed'">
        <Button label="Retry" size="small" class="target" @click="attemptUpdate" />
        <Button label="Cancel" size="small" severity="secondary" class="target" @click="cancelDeeper" />
      </template>
    </Message>
  </PageSection>
</template>

<style scoped>
.quick-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 14rem), 1fr));
  gap: var(--space-3);
}
.quick-field {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  margin: 0;
  min-width: 0;
}
.quick-field :deep(input[type='text']),
.quick-field :deep(.p-inputtext) {
  min-height: var(--target-min, 44px);
}
.inline {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-height: var(--target-min, 44px);
}
.target {
  min-height: var(--target-min, 44px);
  min-width: var(--target-min, 44px);
}
.dimmed {
  opacity: 0.6;
}
.tag {
  margin-left: var(--space-2);
  padding: 0 var(--space-2);
  border: var(--border);
  border-radius: var(--radius);
  font-size: var(--text-sm);
}
.muted {
  color: var(--color-text-muted);
}
.plain {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: var(--space-3);
}
</style>
