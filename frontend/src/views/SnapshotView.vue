<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import { ApiError, getAnalysis, getDecision, type AnalysisDetail, type DecisionSummary, type WarningItem } from '@/api/client'
import { assessmentLabel, DECISION_LABELS, formatCurrency, formatNumber, formatPercent, formatRatio, formatTimestamp, WARNING_LABELS } from '@/format'

const route = useRoute()
const id = computed(() => String(route.params.id))
const kind = computed(() => String(route.params.kind))
const recordId = computed(() => String(route.params.recordId))
const loading = ref(true)
const error = ref('')
const analysis = ref<AnalysisDetail | null>(null)
const decision = ref<(DecisionSummary & { payload: Record<string, unknown> | null }) | null>(null)

// Reloads when any route param changes (the component is reused); a response for a superseded key is dropped.
async function load() {
  const key = `${id.value}/${kind.value}/${recordId.value}`
  const stale = () => key !== `${id.value}/${kind.value}/${recordId.value}`
  loading.value = true
  error.value = ''
  try {
    if (kind.value === 'decision') {
      const d = await getDecision(id.value, recordId.value)
      if (!stale()) { decision.value = d; analysis.value = null }
    } else {
      const a = await getAnalysis(id.value, recordId.value)
      if (!stale()) { analysis.value = a; decision.value = null }
    }
  } catch (e) {
    if (stale()) return
    analysis.value = decision.value = null
    error.value = e instanceof ApiError && e.status === 404 ? 'This record is unavailable.' : 'Could not load this record.'
  } finally {
    if (!stale()) loading.value = false
  }
}
watch(() => [route.params.id, route.params.kind, route.params.recordId], load, { immediate: true })

interface EvalPayload {
  status: string
  reasons: string[]
  missing_fields: string[]
  metrics: Record<string, { state: string; value: number | null }>
}
type Num = number | null
interface FlipPayload {
  net_profit: Num; roi_pct: Num; annualized_roi_pct: Num; max_allowable_offer: Num; total_cash_needed: Num; hold_months: Num
  costs: Record<string, Num>
}
interface WholesalePayload {
  end_buyer_max_price: Num; max_contract_price: Num; end_buyer_price: Num; spread: Num; fee_achievable: boolean | null
  net_wholesale_profit: Num; end_buyer_profit_estimate: Num
  costs: Record<string, Num>
}
interface StrPayload {
  revenue: Num; noi: Num; annual_debt_service: Num; annual_cash_flow: Num; monthly_cash_flow: Num; total_cash_needed: Num
  cash_on_cash_pct: Num; cap_rate_pct: Num; dscr: Num; break_even_occupancy_pct: Num
  costs: Record<string, Num>
}
interface CompsPayload {
  items: unknown[]
  result: { arv_suggestion: number | null; range_low: number | null; range_high: number | null; confidence: string | null; included_count: number }
  accepted: { arv: number; low: number; high: number; comp_count: number } | null
}
interface MultifamilyPayload {
  unit_count: Num; gross_potential_rent: Num; vacancy_loss: Num; other_income: Num; effective_gross_income: Num
  operating_expenses: Num; expense_ratio_pct: Num; noi: Num; monthly_cash_flow: Num; total_cash_needed: Num
  cash_on_cash_pct: Num; cap_rate_pct: Num; dscr: Num; grm: Num; price_per_unit: Num; noi_per_unit: Num
  avg_rent_per_unit: Num; break_even_occupancy_pct: Num
  by_unit_type: { label: string | null; count: Num; monthly_rent: Num; annual_gross: Num; vacancy_pct: Num; vacancy_loss: Num; effective_rent: Num }[]
}
interface RecordPayload {
  strategy?: string
  comps?: CompsPayload
  assumptions?: { purchase_mode?: string | null }
  results: { evaluation: EvalPayload; flip?: FlipPayload; wholesale?: WholesalePayload; str?: StrPayload; multifamily?: MultifamilyPayload }
  warnings: WarningItem[]
}
const payload = computed(() => (analysis.value?.payload ?? decision.value?.payload ?? null) as RecordPayload | null)
// Phase 17: the comps evidence as saved; an older record has no key and shows nothing (REQ-1805).
const comps = computed(() => payload.value?.comps ?? null)
const evaluation = computed(() => payload.value?.results.evaluation ?? null)
const metrics = computed(() => evaluation.value?.metrics ?? {})
// A Flip record renders the Flip figures it stored, whatever strategy the deal has now (REQ-910).
const flip = computed(() => payload.value?.results.flip ?? null)
const FLIP_FIGURES = computed(() => {
  const f = flip.value
  if (!f) return []
  return [
    ['Net profit', formatCurrency(f.net_profit)], ['ROI', formatPercent(f.roi_pct)], ['Annualized ROI (simple)', formatPercent(f.annualized_roi_pct)],
    ['Max allowable offer', formatCurrency(f.max_allowable_offer)], ['Total cash needed', formatCurrency(f.total_cash_needed)],
    ['Hold', f.hold_months === null ? null : `${formatNumber(f.hold_months)} months`],
  ] as [string, string | null][]
})
// A Wholesale record renders the Wholesale figures it stored (REQ-1010).
const wholesale = computed(() => payload.value?.results.wholesale ?? null)
const WHOLESALE_FIGURES = computed(() => {
  const w = wholesale.value
  if (!w) return []
  return [
    ['Assignment fee', formatCurrency(w.costs.assignment_fee)], ['End-buyer MAO', formatCurrency(w.end_buyer_max_price)],
    ['Spread vs contract', formatCurrency(w.spread)], ['Net wholesale profit', formatCurrency(w.net_wholesale_profit)],
    ['End-buyer profit estimate', formatCurrency(w.end_buyer_profit_estimate)],
    ['Max contract price', formatCurrency(w.max_contract_price)], ['End-buyer price', formatCurrency(w.end_buyer_price)],
  ] as [string, string | null][]
})
const WHOLESALE_COST_LABELS: Record<string, string> = { assignment_fee: 'Assignment fee', marketing: 'Marketing cost', closing: 'Closing costs', total: 'Total costs' }
// A Short-term rental record renders the STR figures it stored (REQ-1210).
const str = computed(() => payload.value?.results.str ?? null)
const STR_FIGURES = computed(() => {
  const s = str.value
  if (!s) return []
  return [
    ['Monthly cash flow', formatCurrency(s.monthly_cash_flow)], ['Annual revenue', formatCurrency(s.revenue)],
    ['Occupancy break-even', formatPercent(s.break_even_occupancy_pct)], ['Cash-on-cash', formatPercent(s.cash_on_cash_pct)],
    ['Cap rate', formatPercent(s.cap_rate_pct)],
    ['DSCR', payload.value?.assumptions?.purchase_mode === 'cash' ? 'Not applicable' : formatRatio(s.dscr)],
    ['Net operating income', formatCurrency(s.noi)], ['Total cash needed', formatCurrency(s.total_cash_needed)],
  ] as [string, string | null][]
})
const STR_COST_LABELS: Record<string, string> = {
  platform_fees: 'Platform fees', management: 'Management', str_tax: 'STR tax (assumption)', cleaning: 'Cleaning', supplies: 'Supplies',
  utilities: 'Utilities', insurance: 'Insurance', property_taxes: 'Property taxes', hoa: 'HOA dues', software: 'Software and subscriptions',
  other_fixed: 'Other fixed costs', operating_expenses: 'Operating expenses',
}
// A Multifamily record renders the figures and the by-type table it stored (REQ-1910).
const mf = computed(() => payload.value?.results.multifamily ?? null)
const MF_FIGURES = computed(() => {
  const m = mf.value
  if (!m) return []
  return [
    ['Monthly cash flow', formatCurrency(m.monthly_cash_flow)], ['Net operating income', formatCurrency(m.noi)],
    ['Cap rate', formatPercent(m.cap_rate_pct)], ['Cash-on-cash', formatPercent(m.cash_on_cash_pct)],
    ['DSCR', payload.value?.assumptions?.purchase_mode === 'cash' ? 'Not applicable' : formatRatio(m.dscr)],
    ['Break-even occupancy', formatPercent(m.break_even_occupancy_pct)], ['Price per unit', formatCurrency(m.price_per_unit)],
    ['NOI per unit', formatCurrency(m.noi_per_unit)], ['Gross rent multiplier', formatRatio(m.grm)],
    ['Expense ratio', formatPercent(m.expense_ratio_pct)], ['Total cash needed', formatCurrency(m.total_cash_needed)],
  ] as [string, string | null][]
})
const COST_LABELS: Record<string, string> = {
  purchase: 'Purchase price', closing: 'Closing costs', rehab_base: 'Rehab base', contingency: 'Contingency', rehab_total: 'Rehab total',
  holding: 'Holding costs', points: 'Loan points', interest: 'Loan interest', financing_total: 'Financing total', selling: 'Selling costs', all_in: 'All-in cost',
}
const formatFor: Record<string, (n: number | null) => string | null> = {
  noi: formatCurrency, effective_gross_income: formatCurrency, monthly_cash_flow: formatCurrency,
  cap_rate: formatPercent, cash_on_cash: formatPercent, dscr: formatRatio, total_cash_required: formatCurrency,
}
const METRIC_LABELS: Record<string, string> = {
  noi: 'Net operating income', effective_gross_income: 'Effective gross income', monthly_cash_flow: 'Monthly cash flow',
  cap_rate: 'Cap rate', cash_on_cash: 'Cash-on-cash return', dscr: 'DSCR', total_cash_required: 'Total cash required',
}
// D11: the report opens the analysis itself, or the one a decision recorded; no id means no link.
const reportSnapshotId = computed(() => (kind.value === 'decision' ? decision.value?.snapshot_id : recordId.value))
const title = computed(() => (kind.value === 'decision' ? `Decision: ${DECISION_LABELS[decision.value?.decision_type ?? ''] ?? ''}` : 'Saved analysis'))
</script>

<template>
  <h1 tabindex="-1">{{ title }}</h1>
  <EvaluationTabs current="history" :id="id" />
  <p v-if="loading && !payload" role="status">Loading…</p>
  <p v-else-if="error" role="alert">{{ error }}</p>
  <template v-else-if="payload">
    <p>
      Recorded {{ formatTimestamp(analysis?.created_at ?? decision?.created_at) }} · {{ assessmentLabel(evaluation?.status) }}
      <span v-if="analysis?.outdated || decision?.outdated" class="outdated"> · Outdated: inputs changed since this record was made</span>
    </p>
    <p v-if="reportSnapshotId">
      <router-link data-testid="open-report" :to="{ path: `/app/reports/${encodeURIComponent(id)}`, query: { analysis: reportSnapshotId } }">Open report</router-link>
    </p>
    <template v-if="flip">
      <p data-testid="snapshot-strategy">Strategy when recorded: Flip</p>
      <ul class="metrics" data-testid="flip-figures">
        <li v-for="[label, value] in FLIP_FIGURES" :key="label">{{ label }}: {{ value ?? 'Unknown' }}</li>
      </ul>
      <h2>Cost breakdown</h2>
      <ul class="metrics" data-testid="flip-snapshot-costs">
        <li v-for="(label, key) in COST_LABELS" :key="key">{{ label }}: {{ formatCurrency(flip.costs[key]) ?? 'Unknown' }}</li>
      </ul>
    </template>
    <template v-else-if="wholesale">
      <p data-testid="snapshot-strategy">Strategy when recorded: Wholesale</p>
      <ul class="metrics" data-testid="wholesale-figures">
        <li v-for="[label, value] in WHOLESALE_FIGURES" :key="label">{{ label }}: {{ value ?? 'Unknown' }}</li>
      </ul>
      <h2>Cost breakdown</h2>
      <ul class="metrics" data-testid="wholesale-snapshot-costs">
        <li v-for="(label, key) in WHOLESALE_COST_LABELS" :key="key">{{ label }}: {{ formatCurrency(wholesale.costs[key]) ?? 'Unknown' }}</li>
      </ul>
    </template>
    <template v-else-if="str">
      <p data-testid="snapshot-strategy">Strategy when recorded: Short-term rental</p>
      <ul class="metrics" data-testid="str-figures">
        <li v-for="[label, value] in STR_FIGURES" :key="label">{{ label }}: {{ value ?? 'Unknown' }}</li>
      </ul>
      <h2>Cost breakdown</h2>
      <ul class="metrics" data-testid="str-snapshot-costs">
        <li v-for="(label, key) in STR_COST_LABELS" :key="key">{{ label }}: {{ formatCurrency(str.costs[key]) ?? 'Unknown' }}</li>
      </ul>
    </template>
    <template v-else-if="mf">
      <p data-testid="snapshot-strategy">Strategy when recorded: Multifamily</p>
      <ul class="metrics" data-testid="multifamily-figures">
        <li v-for="[label, value] in MF_FIGURES" :key="label">{{ label }}: {{ value ?? 'Unknown' }}</li>
      </ul>
      <h2>Unit mix</h2>
      <table data-testid="multifamily-snapshot-units">
        <caption class="sr-only">Unit mix when recorded, in US dollars</caption>
        <thead><tr><th scope="col">Unit type</th><th scope="col">Units</th><th scope="col">Rent per unit per month</th><th scope="col">Vacancy percent</th><th scope="col">Effective rent per year</th></tr></thead>
        <tbody>
          <tr v-for="(u, i) in mf.by_unit_type" :key="i">
            <th scope="row">{{ u.label || `Unit type ${i + 1}` }}</th>
            <td>{{ u.count ?? 'Unknown' }}</td><td>{{ formatCurrency(u.monthly_rent) ?? 'Unknown' }}</td>
            <td>{{ formatPercent(u.vacancy_pct) ?? 'Unknown' }}</td><td>{{ formatCurrency(u.effective_rent) ?? 'Unknown' }}</td>
          </tr>
        </tbody>
      </table>
    </template>
    <ul v-else class="metrics">
      <li v-for="(m, key) in metrics" :key="key">
        {{ METRIC_LABELS[key] ?? key }}:
        {{ m.state === 'available' ? (formatFor[key]?.(m.value) ?? m.value) : m.state === 'not_applicable' ? 'No debt' : 'Unavailable' }}
      </li>
    </ul>
    <section v-if="comps" aria-labelledby="comps-h" data-testid="snapshot-comps">
      <h2 id="comps-h">Comps behind the ARV</h2>
      <p>
        {{ comps.items.length }} manual comps. ARV suggestion then: {{ formatCurrency(comps.result.arv_suggestion) ?? 'Unknown' }}
        (range {{ formatCurrency(comps.result.range_low) ?? 'Unknown' }} to {{ formatCurrency(comps.result.range_high) ?? 'Unknown' }},
        {{ comps.result.confidence ?? 'unknown' }} confidence).
      </p>
      <p v-if="comps.accepted" data-testid="snapshot-comps-accepted">
        From {{ comps.accepted.comp_count }} manual comps (range {{ formatCurrency(comps.accepted.low) }} to {{ formatCurrency(comps.accepted.high) }}):
        accepted ARV {{ formatCurrency(comps.accepted.arv) }}.
      </p>
      <p class="readonly">Comps are the investor's own entries. Results are estimates, not an appraisal.</p>
    </section>
    <section v-if="evaluation?.missing_fields?.length" aria-labelledby="miss-h">
      <h2 id="miss-h">Missing at this time</h2>
      <p>{{ evaluation.missing_fields.join(', ') }}</p>
    </section>
    <section v-if="payload.warnings?.length" aria-labelledby="warn-h">
      <h2 id="warn-h">Warnings</h2>
      <ul>
        <li v-for="w in payload.warnings" :key="w.code">{{ WARNING_LABELS[w.code] ?? w.message }}</li>
      </ul>
    </section>
    <p class="readonly">This record is read-only. It shows the inputs as they were when it was made.</p>
  </template>
  <p class="disclaimer">Outputs are estimates for decision support. They are not guaranteed returns and are not legal, tax, or investment advice.</p>
</template>

<style scoped>
.metrics { list-style: none; padding: 0; display: grid; gap: var(--space-1); }
.outdated { color: var(--status-warning-text); }
</style>
