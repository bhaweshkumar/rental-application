<script setup lang="ts">
import Button from 'primevue/button'
import { computed, onMounted } from 'vue'

import MetricCard from '@/components/MetricCard.vue'
import KpiGrid from '@/components/ui/KpiGrid.vue'
import { assessmentLabel, verdictTone, formatCurrency, formatNumber, formatPercent, formatRatio, WARNING_LABELS } from '@/format'
import { FIELDS, missingLabel } from '@/stepFields'
import { stepLabel, type Step } from '@/steps'
import { useAnalysisStore } from '@/stores/analysis'
import { useEvaluationStore } from '@/stores/evaluation'

// Every figure below comes from the server's Multifamily results block (ADR-6); this file only formats.
type Num = number | null
interface CriterionResult { criterion: string; target: number; status: string; reason: string }
interface MfResults {
  engine_version?: string
  missing_fields?: string[]
  missing_fields_by_step?: Record<string, string[]>
  criteria?: Record<string, { value: number; is_default: boolean }>
  criteria_results?: CriterionResult[]
  unit_count?: Num
  gross_potential_rent?: Num
  vacancy_loss?: Num
  other_income?: Num
  effective_gross_income?: Num
  operating_expenses?: Num
  expense_ratio_pct?: Num
  grm?: Num
  price_per_unit?: Num
  noi_per_unit?: Num
  avg_rent_per_unit?: Num
  by_unit_type?: { label: string | null; count: Num; monthly_rent: Num; annual_gross: Num; vacancy_pct: Num; vacancy_loss: Num; effective_rent: Num }[]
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
const r = computed(() => store.results as MfResults)
const updating = computed(() => store.status === 'dirty' || store.status === 'saving')
const unsaved = computed(() => store.status === 'failed' || store.status === 'conflict')
const incomplete = computed(() => (r.value.missing_fields ?? []).length > 0)
const verdict = computed(() => r.value.verdict)
const cash = computed(() => (store.inputs.financing as { purchase_mode?: string } | undefined)?.purchase_mode === 'cash')
const FIELD_LABEL = new Map(Object.values(FIELDS).flat().map((f) => [f.key, f.label]))
const humanize = (k: string) => missingLabel('multifamily', k, FIELD_LABEL.get(k))

const missingFor = (steps: Step[]) =>
  steps.flatMap((s) =>
    (r.value.missing_fields_by_step?.[s] ?? []).map((f) => ({
      label: `${humanize(f)} (${stepLabel('multifamily', s)})`,
      to: { name: 'deal-step', params: { id: String(store.id), step: s } },
    })),
  )
const need = ['property', 'financing', 'multifamily'] as Step[]
const tile = (id: string, label: string, unit: string, value: string | null, explanation: string, inputs: string, needs: Step[] = need) =>
  ({ id, label, unit, value, explanation, inputs, missing: missingFor(needs) })
const TILES = computed(() => [
  tile('mf_monthly_cash_flow', 'Monthly cash flow', 'dollars per month', formatCurrency(r.value.monthly_cash_flow), 'What is left each month after operating expenses and the loan payment.', 'NOI and debt service'),
  tile('mf_noi', 'NOI', 'dollars per year', formatCurrency(r.value.noi), 'Effective gross income minus operating expenses.', 'unit mix, vacancy, other income and expenses', ['multifamily']),
  tile('mf_cap_rate', 'Cap rate', 'percent per year', formatPercent(r.value.cap_rate_pct), 'NOI as a share of the purchase price, before financing.', 'NOI and the purchase price', ['property', 'multifamily']),
  tile('mf_cash_on_cash', 'Cash-on-cash', 'percent per year', formatPercent(r.value.cash_on_cash_pct), 'Annual cash flow as a share of the cash you put in.', 'annual cash flow, down payment and closing costs'),
  tile('mf_dscr', 'DSCR', 'ratio', cash.value ? 'Not applicable' : formatRatio(r.value.dscr), 'NOI divided by the yearly loan payment. A cash purchase has no loan, so it does not apply.', 'NOI and annual debt service'),
  tile('mf_break_even', 'Break-even occupancy', 'percent of full occupancy', formatPercent(r.value.break_even_occupancy_pct), 'The share of full rent you must collect to cover expenses and the loan payment.', 'expenses, debt service and potential rent', ['financing', 'multifamily']),
])
const PER_DOOR = computed(() => [
  tile('mf_price_per_unit', 'Price per unit', 'dollars per unit', formatCurrency(r.value.price_per_unit), 'The purchase price spread over every unit.', 'purchase price and unit count', ['property', 'multifamily']),
  tile('mf_noi_per_unit', 'NOI per unit', 'dollars per unit per year', formatCurrency(r.value.noi_per_unit), 'NOI spread over every unit.', 'NOI and unit count', ['multifamily']),
  tile('mf_grm', 'Gross rent multiplier', 'ratio', formatRatio(r.value.grm), 'The purchase price divided by a full year of rent.', 'purchase price and gross potential rent', ['property', 'multifamily']),
  tile('mf_expense_ratio', 'Expense ratio', 'percent of income', formatPercent(r.value.expense_ratio_pct), 'Operating expenses as a share of effective gross income.', 'operating expenses and effective gross income', ['multifamily']),
])

const ROWS: { key: string; label: string; value: () => Num | undefined }[] = [
  { key: 'gross_potential_rent', label: 'Gross potential rent', value: () => r.value.gross_potential_rent },
  { key: 'vacancy_loss', label: 'Vacancy loss', value: () => r.value.vacancy_loss },
  { key: 'other_income', label: 'Other income', value: () => r.value.other_income },
  { key: 'effective_gross_income', label: 'Effective gross income', value: () => r.value.effective_gross_income },
  { key: 'operating_expenses', label: 'Operating expenses', value: () => r.value.operating_expenses },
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
  <section aria-labelledby="step-title" class="analysis" data-testid="multifamily-analysis">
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

    <section v-if="r.criteria_results?.length" aria-labelledby="crit-h" data-testid="multifamily-criteria-results">
      <h2 id="crit-h">Criteria</h2>
      <ul>
        <li v-for="c in r.criteria_results" :key="c.criterion">
          <strong>{{ CRITERION_LABEL[c.criterion] ?? c.criterion }}:</strong> {{ STATUS_TEXT[c.status] ?? c.status }}.
          {{ c.reason }}
          <span v-if="r.criteria?.[c.criterion]?.is_default"> Default (assumption, REQ-1905).</span>
        </li>
      </ul>
    </section>

    <p v-if="incomplete" data-testid="incomplete" role="status"><strong>Incomplete:</strong> fill in the missing fields before you record a decision.</p>

    <section v-if="r.warnings?.length" aria-labelledby="warn-h" data-testid="multifamily-warnings">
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

    <section aria-labelledby="door-h">
      <h2 id="door-h">Per-door figures</h2>
      <KpiGrid as="ul" data-testid="multifamily-per-door">
        <li v-for="m in PER_DOOR" :key="m.id">
          <MetricCard :id="m.id" :label="m.label" :unit="m.unit" :value="m.value" unavailable-text="Unknown" :explanation="m.explanation" :inputs="m.inputs" :missing="m.missing" :updating="updating" />
        </li>
      </KpiGrid>
      <p data-testid="mf-analysis-units">Units: {{ formatNumber(r.unit_count ?? null) ?? 'Unknown' }}. Average rent per unit: {{ formatCurrency(r.avg_rent_per_unit) ?? 'Unknown' }} per month.</p>
    </section>

    <section aria-labelledby="type-h">
      <h2 id="type-h">By unit type</h2>
      <div class="table-wrap">
        <table data-testid="multifamily-by-type">
          <caption class="sr-only">Rent and vacancy by unit type, in US dollars</caption>
          <thead><tr><th scope="col">Unit type</th><th scope="col">Units</th><th scope="col">Rent per unit per month</th><th scope="col">Gross per year</th><th scope="col">Vacancy percent</th><th scope="col">Vacancy loss</th><th scope="col">Effective rent per year</th></tr></thead>
          <tbody>
            <tr v-for="(u, i) in r.by_unit_type ?? []" :key="i">
              <th scope="row">{{ u.label || `Unit type ${i + 1}` }}</th>
              <td class="num">{{ u.count ?? 'Unknown' }}</td>
              <td class="num">{{ formatCurrency(u.monthly_rent) ?? 'Unknown' }}</td>
              <td class="num">{{ formatCurrency(u.annual_gross) ?? 'Unknown' }}</td>
              <td class="num">{{ formatPercent(u.vacancy_pct) ?? 'Unknown' }}</td>
              <td class="num">{{ formatCurrency(u.vacancy_loss) ?? 'Unknown' }}</td>
              <td class="num">{{ formatCurrency(u.effective_rent) ?? 'Unknown' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section aria-labelledby="cost-h">
      <h2 id="cost-h">Income and expense breakdown</h2>
      <table data-testid="multifamily-costs">
        <caption class="sr-only">Multifamily income and expense breakdown in US dollars</caption>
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
.table-wrap { max-width: 100%; overflow-x: auto; }
th, td { text-align: left; padding: var(--space-1) var(--space-3); border-bottom: var(--border); }
td { text-align: right; }
.disclaimer { margin-top: var(--space-5); padding: var(--space-3) var(--space-4); border: var(--border); border-radius: var(--radius); font-size: var(--text-sm); }
.engine { color: var(--color-text-muted); }
</style>
