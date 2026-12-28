<script setup lang="ts">
import Button from 'primevue/button'
import { computed, onMounted } from 'vue'

import MetricCard from '@/components/MetricCard.vue'
import KpiGrid from '@/components/ui/KpiGrid.vue'
import { assessmentLabel, verdictTone, formatCurrency, formatNumber, formatPercent, WARNING_LABELS } from '@/format'
import { FIELDS, missingLabel } from '@/stepFields'
import { stepLabel, type Step } from '@/steps'
import { useAnalysisStore } from '@/stores/analysis'
import { useEvaluationStore } from '@/stores/evaluation'

// Every figure below comes from the server's Flip results block (ADR-6); this file only formats.
type Num = number | null
interface Costs { purchase: Num; closing: Num; rehab_base: Num; contingency: Num; rehab_total: Num; holding: Num; points: Num; interest: Num; financing_total: Num; selling: Num; all_in: Num }
interface CriterionResult { criterion: string; target: number; status: string; reason: string }
interface FlipResults {
  engine_version?: string
  missing_fields?: string[]
  missing_fields_by_step?: Record<string, string[]>
  criteria?: Record<string, { value: number; is_default: boolean }>
  criteria_results?: CriterionResult[]
  costs?: Costs
  net_profit?: Num
  roi_pct?: Num
  annualized_roi_pct?: Num
  max_allowable_offer?: Num
  total_cash_needed?: Num
  hold_months?: Num
  verdict?: { status?: string; reasons?: string[] }
  warnings?: { code: string; message: string }[]
}

const store = useEvaluationStore()
const analysis = useAnalysisStore()
const r = computed(() => store.results as FlipResults)
const updating = computed(() => store.status === 'dirty' || store.status === 'saving')
const unsaved = computed(() => store.status === 'failed' || store.status === 'conflict')
const incomplete = computed(() => (r.value.missing_fields ?? []).length > 0)
const verdict = computed(() => r.value.verdict)
const FIELD_LABEL = new Map(Object.values(FIELDS).flat().map((f) => [f.key, f.label]))
const humanize = (k: string) => missingLabel('flip', k, FIELD_LABEL.get(k))

const months = (n: Num | undefined) => (typeof n === 'number' ? `${formatNumber(n)} ${n === 1 ? 'month' : 'months'}` : null)
const missingFor = (steps: Step[]) =>
  steps.flatMap((s) =>
    (r.value.missing_fields_by_step?.[s] ?? []).map((f) => ({
      label: `${humanize(f)} (${stepLabel('flip', s)})`,
      to: { name: 'deal-step', params: { id: String(store.id), step: s } },
    })),
  )
const ALL: Step[] = ['property', 'financing', 'value_add', 'flip']
const TILES = computed(() => [
  { id: 'flip_net_profit', label: 'Net profit', unit: 'dollars', value: formatCurrency(r.value.net_profit), explanation: 'What is left after selling costs and every cost of buying, fixing, holding and financing.', inputs: 'ARV, selling costs, purchase, closing, rehab, holding and financing costs', needs: ALL },
  { id: 'flip_roi', label: 'ROI', unit: 'percent over the hold', value: formatPercent(r.value.roi_pct), explanation: 'Net profit as a share of the cash you put in.', inputs: 'net profit and total cash needed', needs: ALL },
  { id: 'flip_annualized_roi', label: 'Annualized ROI', unit: 'percent per year, simple annualized', value: formatPercent(r.value.annualized_roi_pct), explanation: 'ROI scaled to a year without compounding.', inputs: 'ROI and hold months', needs: ALL },
  { id: 'flip_max_allowable_offer', label: 'Max allowable offer', unit: 'dollars', value: formatCurrency(r.value.max_allowable_offer), explanation: 'The most to pay for the property under your max allowable offer rule. Informational: it never blocks a decision.', inputs: 'ARV, the max allowable offer percent and total rehab', needs: ['property', 'value_add'] as Step[] },
  { id: 'flip_total_cash_needed', label: 'Total cash needed', unit: 'dollars', value: formatCurrency(r.value.total_cash_needed), explanation: 'Cash you put in: all costs less the hard-money loan.', inputs: 'all-in cost and the loan', needs: ALL },
  { id: 'flip_hold_months', label: 'Hold months', unit: 'months', value: months(r.value.hold_months), explanation: 'How long you plan to hold before selling.', inputs: 'your hold period', needs: ['flip'] as Step[] },
].map((t) => ({ ...t, missing: missingFor(t.needs) })))

const ROWS: { key: keyof Costs; label: string }[] = [
  { key: 'purchase', label: 'Purchase price' }, { key: 'closing', label: 'Closing costs' }, { key: 'rehab_base', label: 'Rehab base' },
  { key: 'contingency', label: 'Contingency' }, { key: 'rehab_total', label: 'Rehab total' }, { key: 'holding', label: 'Holding costs' },
  { key: 'points', label: 'Loan points' }, { key: 'interest', label: 'Loan interest' }, { key: 'financing_total', label: 'Financing total' },
  { key: 'selling', label: 'Selling costs' }, { key: 'all_in', label: 'All-in cost' },
]
const STATUS_TEXT: Record<string, string> = { pass: 'Met', fail: 'Not met', cannot_evaluate: 'Cannot evaluate' }
const CRITERION_LABEL: Record<string, string> = { min_net_profit: 'Minimum net profit', min_roi_pct: 'Minimum ROI', mao_pct: 'Max allowable offer rule' }

onMounted(() => {
  if (store.status === 'dirty') void store.flush()
})
</script>

<template>
  <section aria-labelledby="step-title" class="analysis" data-testid="flip-analysis">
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

    <section v-if="r.criteria_results?.length" aria-labelledby="crit-h" data-testid="flip-criteria-results">
      <h2 id="crit-h">Criteria</h2>
      <ul>
        <li v-for="c in r.criteria_results" :key="c.criterion">
          <strong>{{ CRITERION_LABEL[c.criterion] ?? c.criterion }}:</strong> {{ STATUS_TEXT[c.status] ?? c.status }}.
          {{ c.reason }}
          <span v-if="r.criteria?.[c.criterion]?.is_default"> Default (assumption, REQ-905).</span>
        </li>
      </ul>
    </section>

    <p v-if="incomplete" data-testid="incomplete" role="status"><strong>Incomplete:</strong> fill in the missing fields before you record a decision.</p>

    <section v-if="r.warnings?.length" aria-labelledby="warn-h" data-testid="flip-warnings">
      <h2 id="warn-h">Warnings</h2>
      <ul>
        <li v-for="w in r.warnings" :key="w.code" class="callout-warning">{{ WARNING_LABELS[w.code] ?? w.message }}. You acknowledge these on the Decision step.</li>
      </ul>
    </section>

    <section aria-labelledby="save-h">
      <h2 id="save-h">Save analysis</h2>
      <p>Saves an unchangeable copy of these results for the History tab. It does not change the evaluation.</p>
      <Button type="button" data-testid="save-analysis" :disabled="analysis.status === 'saving' || updating" @click="analysis.save()" label="Save analysis"/>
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
      <h2 id="cost-h">Cost breakdown</h2>
      <table data-testid="flip-costs">
        <caption class="sr-only">Flip cost breakdown in US dollars</caption>
        <thead><tr><th scope="col">Item</th><th scope="col">Amount</th></tr></thead>
        <tbody>
          <tr v-for="row in ROWS" :key="row.key">
            <th scope="row">{{ row.label }}</th>
            <td class="num" :data-testid="`cost-${row.key}`">{{ updating ? 'Updating…' : (formatCurrency(r.costs?.[row.key]) ?? 'Unknown') }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <p class="disclaimer" data-testid="disclaimer">
      Outputs are estimates for decision support. They are not guaranteed returns and are not legal, tax, or investment advice.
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
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
