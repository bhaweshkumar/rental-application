<script setup lang="ts">
import { computed, onMounted } from 'vue'

import MetricCard from '@/components/MetricCard.vue'
import KpiGrid from '@/components/ui/KpiGrid.vue'
import { assessmentLabel, verdictTone, formatCurrency, formatPercent, formatRatio, WARNING_LABELS } from '@/format'
import { FIELDS, MISSING_LABELS } from '@/stepFields'
import { stepLabel, type Step } from '@/steps'
import { useAnalysisStore } from '@/stores/analysis'
import { useEvaluationStore } from '@/stores/evaluation'

// Every figure below comes from the server's STR results block (ADR-6); this file only formats.
type Num = number | null
interface CriterionResult { criterion: string; target: number; status: string; reason: string }
interface StrResults {
  engine_version?: string
  missing_fields?: string[]
  missing_fields_by_step?: Record<string, string[]>
  criteria?: Record<string, { value: number; is_default: boolean }>
  criteria_results?: CriterionResult[]
  revenue?: Num
  costs?: Record<string, Num>
  noi?: Num
  annual_debt_service?: Num
  annual_cash_flow?: Num
  monthly_cash_flow?: Num
  total_cash_needed?: Num
  cash_on_cash_pct?: Num
  cap_rate_pct?: Num
  dscr?: Num
  break_even_occupancy_pct?: Num
  verdict?: { status?: string; reasons?: string[] }
  warnings?: { code: string; message: string }[]
}

const store = useEvaluationStore()
const analysis = useAnalysisStore()
const r = computed(() => store.results as StrResults)
const updating = computed(() => store.status === 'dirty' || store.status === 'saving')
const unsaved = computed(() => store.status === 'failed' || store.status === 'conflict')
const incomplete = computed(() => (r.value.missing_fields ?? []).length > 0)
const verdict = computed(() => r.value.verdict)
const cash = computed(() => (store.inputs.financing as { purchase_mode?: string } | undefined)?.purchase_mode === 'cash')
const FIELD_LABEL = new Map(Object.values(FIELDS).flat().map((f) => [f.key, f.label]))
const humanize = (k: string) => MISSING_LABELS[k] ?? FIELD_LABEL.get(k) ?? k.replace(/_/g, ' ')

const missingFor = (steps: Step[]) =>
  steps.flatMap((s) =>
    (r.value.missing_fields_by_step?.[s] ?? []).map((f) => ({
      label: `${humanize(f)} (${stepLabel('str', s)})`,
      to: { name: 'deal-step', params: { id: String(store.id), step: s } },
    })),
  )
const TILES = computed(() => [
  { id: 'str_monthly_cash_flow', label: 'Monthly cash flow', unit: 'dollars per month', value: formatCurrency(r.value.monthly_cash_flow), explanation: 'What is left each month after operating costs and the loan payment.', inputs: 'revenue, operating costs and debt service', needs: ['property', 'financing', 'str'] as Step[] },
  { id: 'str_revenue', label: 'Annual revenue', unit: 'dollars per year', value: formatCurrency(r.value.revenue), explanation: 'Nightly rate times the nights booked over a 365-night year, before any fees.', inputs: 'ADR, occupancy and the optional 12-month table', needs: ['str'] as Step[] },
  { id: 'str_break_even', label: 'Occupancy break-even', unit: 'percent of nights', value: formatPercent(r.value.break_even_occupancy_pct), explanation: 'The share of nights you must book to cover fixed costs and the loan payment.', inputs: 'ADR, fees, cleaning, fixed costs and debt service', needs: ['financing', 'str'] as Step[] },
  { id: 'str_cash_on_cash', label: 'Cash-on-cash', unit: 'percent per year', value: formatPercent(r.value.cash_on_cash_pct), explanation: 'Annual cash flow as a share of the cash you put in, including furnishing.', inputs: 'annual cash flow, down payment, closing costs and furnishing', needs: ['property', 'financing', 'str'] as Step[] },
  { id: 'str_cap_rate', label: 'Cap rate', unit: 'percent per year', value: formatPercent(r.value.cap_rate_pct), explanation: 'NOI as a share of the purchase price, before financing.', inputs: 'NOI and the purchase price', needs: ['property', 'str'] as Step[] },
  { id: 'str_dscr', label: 'DSCR', unit: 'ratio', value: cash.value ? 'Not applicable' : formatRatio(r.value.dscr), explanation: 'NOI divided by the yearly loan payment. A cash purchase has no loan, so it does not apply.', inputs: 'NOI and annual debt service', needs: ['property', 'financing', 'str'] as Step[] },
].map((t) => ({ ...t, missing: missingFor(t.needs) })))

const ROWS: { key: string; label: string; value: () => Num | undefined }[] = [
  { key: 'revenue', label: 'Revenue', value: () => r.value.revenue },
  { key: 'platform_fees', label: 'Platform fees', value: () => r.value.costs?.platform_fees },
  { key: 'management', label: 'Management', value: () => r.value.costs?.management },
  { key: 'str_tax', label: 'STR tax (assumption)', value: () => r.value.costs?.str_tax },
  { key: 'cleaning', label: 'Cleaning', value: () => r.value.costs?.cleaning },
  { key: 'supplies', label: 'Supplies', value: () => r.value.costs?.supplies },
  { key: 'utilities', label: 'Utilities', value: () => r.value.costs?.utilities },
  { key: 'insurance', label: 'Insurance', value: () => r.value.costs?.insurance },
  { key: 'property_taxes', label: 'Property taxes', value: () => r.value.costs?.property_taxes },
  { key: 'hoa', label: 'HOA dues', value: () => r.value.costs?.hoa },
  { key: 'software', label: 'Software and subscriptions', value: () => r.value.costs?.software },
  { key: 'other_fixed', label: 'Other fixed costs', value: () => r.value.costs?.other_fixed },
  { key: 'operating_expenses', label: 'Operating expenses', value: () => r.value.costs?.operating_expenses },
  { key: 'noi', label: 'Net operating income', value: () => r.value.noi },
  { key: 'annual_debt_service', label: 'Annual debt service', value: () => r.value.annual_debt_service },
  { key: 'annual_cash_flow', label: 'Annual cash flow', value: () => r.value.annual_cash_flow },
  { key: 'total_cash_needed', label: 'Total cash needed', value: () => r.value.total_cash_needed },
]
const STATUS_TEXT: Record<string, string> = { pass: 'Met', fail: 'Not met', cannot_evaluate: 'Cannot evaluate' }
const CRITERION_LABEL: Record<string, string> = { monthly_cash_flow_target: 'Monthly cash flow target', dscr_target: 'DSCR target' }

onMounted(() => {
  if (store.status === 'dirty') void store.flush()
})
</script>

<template>
  <section aria-labelledby="step-title" class="analysis" data-testid="str-analysis">
    <p v-if="updating" data-testid="updating">Updating results…</p>
    <p v-else-if="unsaved" data-testid="unsaved">
      Results below are from the last successful save and may be out of date.
      <template v-if="store.error">{{ store.error.message }}</template>
    </p>

    <section aria-labelledby="verdict-h">
      <h2 id="verdict-h">Verdict</h2>
      <p v-if="updating">Updating…</p>
      <template v-else-if="verdict?.status">
        <p data-testid="verdict-status"><strong>Status:</strong> <span class="chip" :class="`chip-${verdictTone(verdict.status)}`">{{ assessmentLabel(verdict.status) }}</span></p>
        <ul v-if="verdict.reasons?.length">
          <li v-for="reason in verdict.reasons" :key="reason">{{ reason }}</li>
        </ul>
      </template>
      <p v-else>Not available yet</p>
    </section>

    <section v-if="r.criteria_results?.length" aria-labelledby="crit-h" data-testid="str-criteria-results">
      <h2 id="crit-h">Criteria</h2>
      <ul>
        <li v-for="c in r.criteria_results" :key="c.criterion">
          <strong>{{ CRITERION_LABEL[c.criterion] ?? c.criterion }}:</strong> {{ STATUS_TEXT[c.status] ?? c.status }}.
          {{ c.reason }}
          <span v-if="r.criteria?.[c.criterion]?.is_default"> Default (assumption, REQ-1205).</span>
        </li>
      </ul>
    </section>

    <p v-if="incomplete" data-testid="incomplete" role="status"><strong>Incomplete:</strong> fill in the missing fields before you record a decision.</p>

    <section v-if="r.warnings?.length" aria-labelledby="warn-h" data-testid="str-warnings">
      <h2 id="warn-h">Warnings</h2>
      <ul>
        <li v-for="w in r.warnings" :key="w.code" class="callout-warning">{{ WARNING_LABELS[w.code] ?? w.message }}. You acknowledge these on the Decision step.</li>
      </ul>
    </section>

    <section aria-labelledby="save-h">
      <h2 id="save-h">Save analysis</h2>
      <p>Saves an unchangeable copy of these results for the History tab. It does not change the evaluation.</p>
      <button type="button" data-testid="save-analysis" :disabled="analysis.status === 'saving' || updating" @click="analysis.save()">
        Save analysis
      </button>
      <p role="status" aria-live="polite" data-testid="save-analysis-status">{{ analysis.message }}</p>
      <p v-if="analysis.snapshotId"><router-link :to="{ name: 'deal-snapshot', params: { id: String(store.id), kind: 'analysis', recordId: analysis.snapshotId } }">View saved analysis</router-link></p>
    </section>

    <section aria-labelledby="key-h">
      <h2 id="key-h">Key figures</h2>
      <KpiGrid as="ul">
        <li v-for="m in TILES" :key="m.id">
          <MetricCard :id="m.id" :label="m.label" :unit="m.unit" :value="m.value" unavailable-text="Unknown" :explanation="m.explanation" :inputs="m.inputs" :missing="m.missing" :updating="updating" />
        </li>
      </KpiGrid>
    </section>

    <section aria-labelledby="cost-h">
      <h2 id="cost-h">Revenue and cost breakdown</h2>
      <table data-testid="str-costs">
        <caption class="sr-only">Short-term rental revenue and cost breakdown in US dollars</caption>
        <thead><tr><th scope="col">Item</th><th scope="col">Amount</th></tr></thead>
        <tbody>
          <tr v-for="row in ROWS" :key="row.key">
            <th scope="row">{{ row.label }}</th>
            <td class="num" :data-testid="`cost-${row.key}`">{{ updating ? 'Updating…' : (formatCurrency(row.value()) ?? 'Unknown') }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <p class="disclaimer" data-testid="disclaimer">
      Outputs are estimates for decision support. They are not guaranteed returns and are not legal, tax, or investment advice.
      Short-term rental rules and taxes vary by city and state; this app does not check them.
    </p>
    <p v-if="r.engine_version" class="engine"><small>Calculation engine version {{ r.engine_version }}</small></p>
  </section>
</template>

<style scoped>
table { border-collapse: collapse; min-width: min(28rem, 100%); font-size: var(--text-sm); }
th, td { text-align: left; padding: var(--space-1) var(--space-3); border-bottom: var(--border); }
td { text-align: right; }
.disclaimer { margin-top: var(--space-5); padding: var(--space-3) var(--space-4); border: var(--border); border-radius: var(--radius); font-size: var(--text-sm); }
.engine { color: var(--color-text-muted); }
</style>
