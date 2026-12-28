<script setup lang="ts">
import Button from 'primevue/button'
import { computed, onMounted } from 'vue'

import CriteriaPanel from '@/components/CriteriaPanel.vue'
import RiskLabel from '@/components/RiskLabel.vue'
import DepreciationSection from '@/components/steps/DepreciationSection.vue'
import ProfitFirstSection from '@/components/steps/ProfitFirstSection.vue'
import ProjectionSection from '@/components/steps/ProjectionSection.vue'
import RefinanceSection from '@/components/steps/RefinanceSection.vue'
import MetricCard from '@/components/MetricCard.vue'
import KpiGrid from '@/components/ui/KpiGrid.vue'
import { assessmentLabel, verdictTone, formatCurrency, formatPercent, formatRatio } from '@/format'
import { FIELDS, missingLabel } from '@/stepFields'
import { stepLabel, type Step } from '@/steps'
import { useAnalysisStore } from '@/stores/analysis'
import { useEvaluationStore } from '@/stores/evaluation'

type Group = 'outputs' | 'financing'
interface Def {
  key: string
  group: Group
  label: string
  unit: string
  fmt: (n: number | null | undefined) => string | null
  explanation: string
  inputs: string
  needs: Step[] // steps whose missing fields explain an unavailable value
}
const ALL: Step[] = ['property', 'income', 'expenses', 'financing']

const KEY_METRICS: Def[] = [
  { key: 'noi', group: 'outputs', label: 'Net operating income (NOI)', unit: 'per year', fmt: formatCurrency, explanation: 'Income left after operating expenses, before loan payments.', inputs: 'effective gross income minus operating expenses', needs: ['income', 'expenses'] },
  { key: 'cap_rate', group: 'outputs', label: 'Cap rate', unit: 'percent per year', fmt: formatPercent, explanation: 'Yearly NOI as a share of the purchase price, ignoring financing.', inputs: 'NOI and purchase price', needs: ['property', 'income', 'expenses'] },
  { key: 'cash_on_cash_return', group: 'outputs', label: 'Cash-on-cash return', unit: 'percent per year', fmt: formatPercent, explanation: 'Yearly cash flow after loan payments as a share of the cash you put in.', inputs: 'annual cash flow after debt service and total cash required', needs: ALL },
  { key: 'dscr', group: 'outputs', label: 'Debt service coverage ratio (DSCR)', unit: 'ratio', fmt: formatRatio, explanation: 'How many times NOI covers the yearly loan payments; lenders often look for 1.20x or more.', inputs: 'NOI and annual debt service', needs: ALL },
  { key: 'monthly_cash_flow', group: 'outputs', label: 'Monthly cash flow', unit: 'per month', fmt: formatCurrency, explanation: 'Money left each month after operating expenses and the loan payment.', inputs: 'NOI and monthly payment', needs: ALL },
  { key: 'total_cash_required', group: 'outputs', label: 'Total cash required', unit: 'one time', fmt: formatCurrency, explanation: 'Cash needed up front to buy and get the property rent-ready.', inputs: 'down payment, closing costs, and rent-ready repairs', needs: ['property', 'financing'] },
]
const DETAIL_METRICS: Def[] = [
  { key: 'effective_gross_income', group: 'outputs', label: 'Effective gross income', unit: 'per year', fmt: formatCurrency, explanation: 'Rent and other income per year after allowing for vacancy.', inputs: 'monthly rent, other income, and vacancy', needs: ['income'] },
  { key: 'annual_operating_expenses', group: 'outputs', label: 'Operating expenses', unit: 'per year', fmt: formatCurrency, explanation: 'Yearly cost of running the property, excluding the loan payment.', inputs: 'taxes, insurance, HOA, management, maintenance, utilities, and other expenses', needs: ['expenses'] },
  { key: 'monthly_payment', group: 'financing', label: 'Monthly loan payment', unit: 'per month', fmt: formatCurrency, explanation: 'Principal and interest paid to the lender each month.', inputs: 'loan amount, interest rate, and term', needs: ['property', 'financing'] },
  { key: 'annual_debt_service', group: 'financing', label: 'Annual debt service', unit: 'per year', fmt: formatCurrency, explanation: 'Total loan payments over one year.', inputs: 'monthly loan payment', needs: ['property', 'financing'] },
  { key: 'loan_amount', group: 'financing', label: 'Loan amount', unit: 'one time', fmt: formatCurrency, explanation: 'The amount borrowed.', inputs: 'purchase price and loan-to-value or down payment', needs: ['property', 'financing'] },
  { key: 'down_payment', group: 'financing', label: 'Down payment', unit: 'one time', fmt: formatCurrency, explanation: 'Cash paid toward the purchase price at closing.', inputs: 'purchase price and loan-to-value or down payment', needs: ['property', 'financing'] },
  { key: 'closing_costs', group: 'financing', label: 'Closing costs', unit: 'one time', fmt: formatCurrency, explanation: 'Fees paid at closing, estimated as a share of the purchase price.', inputs: 'purchase price and closing cost percentage', needs: ['property', 'financing'] },
]

const store = useEvaluationStore()
const analysis = useAnalysisStore()
type Obj = Record<string, unknown>
const r = computed(() => store.results as Obj)
const section = (g: string) => ((r.value[g] ?? {}) as Obj)
const missingByStep = computed(() => (r.value.missing_fields_by_step ?? {}) as Record<string, string[]>)
const states = computed(() => (r.value.output_states ?? {}) as Record<string, string>)
const incomplete = computed(() => ((r.value.missing_fields as string[] | undefined) ?? []).length > 0)
const verdict = computed(() => r.value.verdict as { status?: string; reasons?: string[] } | undefined)
const verdictText = computed(() => assessmentLabel(verdict.value?.status))
const market = computed(() => r.value.market as { market_phase?: string | null; state?: string | null; risk_label?: string; risk_as_of?: string; risk_source?: string; vacancy_pct?: number | null; vacancy_is_override?: boolean } | undefined)
const EXTRAS: { key: string; label: string; unit: string; fmt: (n: number | null | undefined) => string | null }[] = [
  { key: 'pmi_monthly', label: 'Mortgage insurance (PMI)', unit: 'per month', fmt: formatCurrency },
  { key: 'points_cost', label: 'Loan points', unit: 'one time', fmt: formatCurrency },
  { key: 'heloc_monthly_interest', label: 'HELOC interest', unit: 'per month', fmt: formatCurrency },
  { key: 'capex_reserve_monthly', label: 'CapEx reserve', unit: 'per month', fmt: formatCurrency },
  { key: 'combined_ltv_pct', label: 'Combined LTV', unit: 'percent', fmt: formatPercent },
  { key: 'annual_debt_service_incl_extras', label: 'Debt service with extras', unit: 'per year', fmt: formatCurrency },
]
// Shown only for extras the owner set; unknown ones say so, nothing is shown as 0 unless 0 was entered.
const extraStates = computed(() => (r.value.extras_state ?? {}) as Record<string, string>)
const extras = computed(() =>
  EXTRAS.filter((e) => ['set', 'unknown'].includes(extraStates.value[e.key] ?? '')).map((e) => {
    const raw = section('outputs')[e.key] as number | null | undefined
    return { ...e, text: raw == null ? 'Unknown' : (e.fmt(raw) ?? 'Unknown') }
  }),
)
const engine = computed(() => r.value.engine_version as string | undefined)

const FIELD_LABEL = new Map(Object.values(FIELDS).flat().map((f) => [f.key, f.label]))
const humanize = (k: string) => missingLabel(store.strategy, k, FIELD_LABEL.get(k))

const updating = computed(() => store.status === 'dirty' || store.status === 'saving')
const unsaved = computed(() => store.status === 'failed' || store.status === 'conflict')

const missingFor = (d: Def) =>
  d.needs.flatMap((s) =>
    (missingByStep.value[s] ?? []).map((f) => ({
      label: `${humanize(f)} (${stepLabel(store.strategy, s)})`,
      to: { name: 'deal-step', params: { id: String(store.id), step: s } },
    })),
  )

function view(d: Def) {
  // Unavailable metrics arrive as null (never 0); output_states says why.
  const raw = section(d.group)[d.key] as number | null | undefined
  const noDebt = d.key === 'dscr' && states.value.dscr === 'not_applicable'
  return {
    ...d,
    value: noDebt ? 'No debt' : d.fmt(raw ?? null),
    missing: missingFor(d),
    note: d.key === 'monthly_cash_flow' && typeof raw === 'number' && raw < 0 ? 'Negative cash flow: expenses and loan payments exceed income.' : undefined,
  }
}
const key = computed(() => KEY_METRICS.map(view))
const detail = computed(() => DETAIL_METRICS.map(view))

// Pending edits go to the server on entry; results arrive with that save (ADR-6).
onMounted(() => {
  if (store.status === 'dirty') void store.flush()
})
</script>

<template>
  <section aria-labelledby="step-title" class="analysis">
    <p v-if="updating" data-testid="updating">Updating results…</p>
    <p v-else-if="unsaved" data-testid="unsaved">
      Results below are from the last successful save and may be out of date.
      <template v-if="store.error">{{ store.error.message }}</template>
    </p>

    <section aria-labelledby="verdict-h">
      <h2 id="verdict-h">Verdict</h2>
      <p v-if="updating">Updating…</p>
      <template v-else-if="verdict?.status">
        <p data-testid="verdict-status"><strong>Status:</strong> <span class="chip" :class="`chip-${verdictTone(verdict.status)}`">{{ verdictText }}</span></p>
        <ul v-if="verdict.reasons?.length">
          <li v-for="reason in verdict.reasons" :key="reason">{{ reason }}</li>
        </ul>
      </template>
      <p v-else>Not available yet</p>
    </section>

    <CriteriaPanel />

    <p v-if="incomplete" data-testid="incomplete" role="status"><strong>Incomplete:</strong> fill in the missing fields before you record a decision.</p>

    <section aria-labelledby="save-h">
      <h2 id="save-h">Save analysis</h2>
      <p>Saves an unchangeable copy of these results for the History tab. It does not change the evaluation.</p>
      <Button type="button" data-testid="save-analysis" :disabled="analysis.status === 'saving' || updating" @click="analysis.save()" label="Save analysis"/>
      <p role="status" aria-live="polite" data-testid="save-analysis-status">{{ analysis.message }}</p>
      <p v-if="analysis.snapshotId"><router-link :to="{ name: 'deal-snapshot', params: { id: String(store.id), kind: 'analysis', recordId: analysis.snapshotId } }">View saved analysis</router-link></p>
    </section>

    <section aria-labelledby="key-h">
      <h2 id="key-h">Key metrics</h2>
      <KpiGrid as="ul">
        <li v-for="m in key" :key="m.key">
          <MetricCard :id="m.key" :label="m.label" :unit="m.unit" :value="m.value" :explanation="m.explanation" :inputs="m.inputs" :missing="m.missing" :updating="updating" :note="m.note" />
        </li>
      </KpiGrid>
    </section>

    <section aria-labelledby="detail-h">
      <h2 id="detail-h">Income, expenses, and financing details</h2>
      <KpiGrid as="ul">
        <li v-for="m in detail" :key="m.key">
          <MetricCard :id="m.key" :label="m.label" :unit="m.unit" :value="m.value" :explanation="m.explanation" :inputs="m.inputs" :missing="m.missing" :updating="updating" />
        </li>
      </KpiGrid>
    </section>

    <section v-if="extras.length" aria-labelledby="extras-h" data-testid="extras-block">
      <h2 id="extras-h">Financing extras</h2>
      <ul>
        <li v-for="e in extras" :key="e.key" :data-testid="`extra-${e.key}`">{{ e.label }}: {{ e.text }} ({{ e.unit }})</li>
      </ul>
    </section>

    <section v-if="market" aria-labelledby="market-h" data-testid="market-block">
      <h2 id="market-h">Market assumptions</h2>
      <p>Market phase: {{ market.market_phase ?? 'Not set' }}. State: {{ market.state ?? 'Not set' }}.</p>
      <RiskLabel :market="market" />
      <p v-if="market.vacancy_pct != null" data-testid="market-vacancy">
        Vacancy: {{ formatPercent(market.vacancy_pct) }}
        ({{ market.vacancy_is_override ? 'Your override' : `Default for ${market.market_phase ?? 'the selected phase'}` }}).
      </p>
    </section>

    <ProjectionSection />
    <RefinanceSection />
    <DepreciationSection />
    <ProfitFirstSection />

    <p class="disclaimer" data-testid="disclaimer">
      Outputs are estimates for decision support. They are not guaranteed returns and are not legal, tax, or investment advice.
    </p>
    <p v-if="engine" class="engine"><small>Calculation engine version {{ engine }}</small></p>
  </section>
</template>

<style scoped>
.disclaimer { margin-top: var(--space-5); padding: var(--space-3) var(--space-4); border: var(--border); border-radius: var(--radius); font-size: var(--text-sm); }
.engine { color: var(--color-text-muted); }
</style>
