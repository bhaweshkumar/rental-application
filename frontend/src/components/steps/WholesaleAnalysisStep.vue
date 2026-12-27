<script setup lang="ts">
import { computed, onMounted } from 'vue'

import MetricCard from '@/components/MetricCard.vue'
import KpiGrid from '@/components/ui/KpiGrid.vue'
import { assessmentLabel, verdictTone, formatCurrency, WARNING_LABELS } from '@/format'
import { FIELDS, MISSING_LABELS } from '@/stepFields'
import { stepLabel, type Step } from '@/steps'
import { useAnalysisStore } from '@/stores/analysis'
import { useEvaluationStore } from '@/stores/evaluation'

// Every figure below comes from the server's Wholesale results block (ADR-6); this file only formats.
type Num = number | null
interface Costs { assignment_fee: Num; marketing: Num; closing: Num; total: Num }
interface CriterionResult { criterion: string; target: number; status: string; reason: string }
interface WholesaleResults {
  engine_version?: string
  missing_fields?: string[]
  missing_fields_by_step?: Record<string, string[]>
  criteria?: Record<string, { value: number; is_default: boolean }>
  criteria_results?: CriterionResult[]
  costs?: Costs
  end_buyer_max_price?: Num
  max_contract_price?: Num
  end_buyer_price?: Num
  spread?: Num
  net_wholesale_profit?: Num
  end_buyer_profit_estimate?: Num
  verdict?: { status?: string; reasons?: string[] }
  warnings?: { code: string; message: string }[]
}

const store = useEvaluationStore()
const analysis = useAnalysisStore()
const r = computed(() => store.results as WholesaleResults)
const updating = computed(() => store.status === 'dirty' || store.status === 'saving')
const unsaved = computed(() => store.status === 'failed' || store.status === 'conflict')
const incomplete = computed(() => (r.value.missing_fields ?? []).length > 0)
const verdict = computed(() => r.value.verdict)
const FIELD_LABEL = new Map(Object.values(FIELDS).flat().map((f) => [f.key, f.label]))
const humanize = (k: string) => MISSING_LABELS[k] ?? FIELD_LABEL.get(k) ?? k.replace(/_/g, ' ')

const missingFor = (steps: Step[]) =>
  steps.flatMap((s) =>
    (r.value.missing_fields_by_step?.[s] ?? []).map((f) => ({
      label: `${humanize(f)} (${stepLabel('wholesale', s)})`,
      to: { name: 'deal-step', params: { id: String(store.id), step: s } },
    })),
  )
const TILES = computed(() => [
  { id: 'wh_assignment_fee', label: 'Assignment fee', unit: 'dollars', value: formatCurrency(r.value.costs?.assignment_fee), explanation: 'What the end buyer pays you to take over the contract.', inputs: 'your assignment fee', needs: ['wholesale'] as Step[] },
  { id: 'wh_end_buyer_mao', label: 'End-buyer MAO', unit: 'dollars', value: formatCurrency(r.value.end_buyer_max_price), explanation: 'The most an end buyer can pay and still meet the target percent of ARV after repairs.', inputs: 'ARV, the end-buyer target percent and the repair estimate', needs: ['wholesale'] as Step[] },
  { id: 'wh_spread', label: 'Spread vs contract', unit: 'dollars', value: formatCurrency(r.value.spread), explanation: 'Room between the end-buyer maximum and your contract price. It must cover the assignment fee.', inputs: 'end-buyer MAO and the contract price', needs: ['property', 'wholesale'] as Step[] },
  { id: 'wh_net_profit', label: 'Net wholesale profit', unit: 'dollars', value: formatCurrency(r.value.net_wholesale_profit), explanation: 'What you keep after marketing and closing costs.', inputs: 'assignment fee, marketing cost and closing costs', needs: ['wholesale'] as Step[] },
  { id: 'wh_end_buyer_profit', label: 'End-buyer profit estimate', unit: 'dollars, before the buyer\'s own holding and selling costs', value: formatCurrency(r.value.end_buyer_profit_estimate), explanation: 'What the end buyer could make before their holding and selling costs. Model those with a Flip evaluation.', inputs: 'ARV, contract price, assignment fee and repair estimate', needs: ['property', 'wholesale'] as Step[] },
].map((t) => ({ ...t, missing: missingFor(t.needs) })))

const ROWS: { value: () => Num | undefined; key: string; label: string }[] = [
  { key: 'assignment_fee', label: 'Assignment fee', value: () => r.value.costs?.assignment_fee },
  { key: 'marketing', label: 'Marketing cost', value: () => r.value.costs?.marketing },
  { key: 'closing', label: 'Closing costs', value: () => r.value.costs?.closing },
  { key: 'total', label: 'Total costs', value: () => r.value.costs?.total },
  { key: 'max_contract_price', label: 'Max contract price', value: () => r.value.max_contract_price },
  { key: 'end_buyer_price', label: 'End-buyer price', value: () => r.value.end_buyer_price },
]
const STATUS_TEXT: Record<string, string> = { pass: 'Met', fail: 'Not met', cannot_evaluate: 'Cannot evaluate' }
const CRITERION_LABEL: Record<string, string> = { min_net_profit: 'Minimum net wholesale profit', spread_covers_fee: 'Spread covers the fee' }

onMounted(() => {
  if (store.status === 'dirty') void store.flush()
})
</script>

<template>
  <section aria-labelledby="step-title" class="analysis" data-testid="wholesale-analysis">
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

    <section v-if="r.criteria_results?.length" aria-labelledby="crit-h" data-testid="wholesale-criteria-results">
      <h2 id="crit-h">Criteria</h2>
      <ul>
        <li v-for="c in r.criteria_results" :key="c.criterion">
          <strong>{{ CRITERION_LABEL[c.criterion] ?? c.criterion }}:</strong> {{ STATUS_TEXT[c.status] ?? c.status }}.
          {{ c.reason }}
          <span v-if="r.criteria?.[c.criterion]?.is_default"> Default (assumption, REQ-1005).</span>
        </li>
      </ul>
    </section>

    <p v-if="incomplete" data-testid="incomplete" role="status"><strong>Incomplete:</strong> fill in the missing fields before you record a decision.</p>

    <section v-if="r.warnings?.length" aria-labelledby="warn-h" data-testid="wholesale-warnings">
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
      <h2 id="cost-h">Cost and price breakdown</h2>
      <table data-testid="wholesale-costs">
        <caption class="sr-only">Wholesale cost and price breakdown in US dollars</caption>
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
