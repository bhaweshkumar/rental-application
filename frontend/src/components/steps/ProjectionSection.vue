<script setup lang="ts">
import { computed } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import { formatCurrency, formatPercent } from '@/format'
import { PROJECTION_FIELDS } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

interface Row { year: number; gross_potential_rent: number | null; vacancy_loss: number | null; effective_gross_income: number | null; operating_expenses: number | null; noi: number | null; debt_service: number | null; cash_flow_before_tax: number | null; present_value: number | null }
interface Projection {
  status: 'available' | 'unavailable' | 'invalid'
  reasons: string[]
  assumptions: Record<string, { value: number; source: 'saved' | 'default' }>
  years: Row[]
  terminal_sale_value: number | null
  outstanding_loan_principal: number | null
  terminal_proceeds: number | null
  net_present_value: number | null
  irr_pct: number | null
  purchase_mode?: 'cash' | 'financed' | null
}

const store = useEvaluationStore()
// Older saved results have no projection block: the section then renders nothing.
const p = computed(() => (store.results as { projection?: Projection }).projection)
const updating = computed(() => store.status === 'dirty' || store.status === 'saving')
const money = (n: number | null | undefined) => formatCurrency(n) ?? 'Unavailable'
const pct = (n: number | null | undefined) => formatPercent(n) ?? 'Unavailable'
const unitOf = (key: string) => (key === 'holding_period_years' ? 'years' : '%')
const COLS: [keyof Row, string][] = [
  ['gross_potential_rent', 'Gross rent'], ['vacancy_loss', 'Vacancy loss'], ['effective_gross_income', 'Effective gross income'],
  ['operating_expenses', 'Operating expenses'], ['noi', 'NOI'], ['debt_service', 'Debt service'],
  ['cash_flow_before_tax', 'Cash flow before tax'], ['present_value', 'Present value'],
]
const cash = computed(() => p.value?.purchase_mode === 'cash')
const loanPayoff = computed(() => {
  if (cash.value) return 'No loan'
  const principal = p.value?.outstanding_loan_principal
  return principal === 0 && p.value?.purchase_mode === 'financed' ? 'Paid off' : money(principal)
})
const cell = (r: Row, k: keyof Row) => (k === 'debt_service' && cash.value && r[k] === 0 ? 'None' : money(r[k]))
</script>

<template>
  <section v-if="p" aria-labelledby="proj-h" data-testid="projection">
    <h2 id="proj-h">Projection (proforma and DCF)</h2>
    <p>
      Estimates only, not guaranteed returns. No selling costs are included. Assumptions you have not saved use the
      default suggestions and are labeled "default assumptions".
    </p>

    <fieldset class="inputs">
      <legend>Projection assumptions</legend>
      <div v-for="f in PROJECTION_FIELDS" :key="f.key" class="assumption">
        <FieldInput :field="f" />
        <p v-if="p.assumptions[f.key]" :data-testid="`proj-source-${f.key}`" class="muted">
          Using {{ p.assumptions[f.key]!.value }}{{ unitOf(f.key) === '%' ? '%' : ' years' }}:
          {{ p.assumptions[f.key]!.source === 'saved' ? 'your saved value' : 'default assumption' }}
        </p>
      </div>
    </fieldset>

    <p v-if="updating" role="status">Updating…</p>
    <template v-if="p.status === 'available' || p.status === 'unavailable'">
      <p v-if="p.status === 'unavailable'" role="status" data-testid="proj-status">
        <strong>Projection unavailable.</strong> Some figures cannot be calculated yet.
      </p>
      <ul v-if="p.reasons.length" data-testid="proj-reasons">
        <li v-for="r in p.reasons" :key="r">{{ r }}</li>
      </ul>
    </template>
    <template v-else>
      <p role="alert" data-testid="proj-status"><strong>Projection invalid.</strong> Check the assumptions above.</p>
      <ul data-testid="proj-reasons">
        <li v-for="r in p.reasons" :key="r">{{ r }}</li>
      </ul>
    </template>

    <div v-if="p.years.length" class="scroll" tabindex="0" role="region" aria-label="Annual projection table">
      <table data-testid="proj-table">
        <caption>Annual projection (US dollars)</caption>
        <thead>
          <tr><th scope="col">Year</th><th v-for="[k, l] in COLS" :key="k" scope="col">{{ l }}</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in p.years" :key="r.year">
            <th scope="row">{{ r.year }}</th>
            <td v-for="[k] in COLS" :key="k">{{ cell(r, k) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <dl v-if="p.status !== 'invalid'" class="figures">
      <div><dt>Net present value (NPV)</dt><dd data-testid="proj-npv">{{ money(p.net_present_value) }}</dd></div>
      <div><dt>Internal rate of return (IRR)</dt><dd data-testid="proj-irr">{{ pct(p.irr_pct) }}</dd></div>
      <div><dt>Terminal sale value</dt><dd data-testid="proj-terminal">{{ money(p.terminal_sale_value) }}</dd></div>
      <div><dt>Loan payoff</dt><dd data-testid="proj-payoff">{{ p.outstanding_loan_principal === null ? 'Unavailable' : loanPayoff }}</dd></div>
      <div><dt>Terminal proceeds</dt><dd data-testid="proj-proceeds">{{ money(p.terminal_proceeds) }}</dd></div>
    </dl>
  </section>
</template>

<style scoped>
.muted { color: var(--color-text-muted); margin: 0 0 var(--space-4); }
.inputs { border: 0; padding: 0; margin: 0 0 var(--space-4); }
legend { font-weight: 600; }
.scroll { overflow-x: auto; }
.scroll:focus-visible { outline: var(--focus-width) solid var(--focus-color); outline-offset: var(--focus-width); }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid var(--p-surface-300); padding: var(--space-2) var(--space-3); text-align: right; white-space: nowrap; }
caption { text-align: left; font-weight: 600; padding-bottom: var(--space-1); }
.figures { display: grid; gap: var(--space-3); grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr)); margin: var(--space-4) 0; }
dt { font-weight: 600; }
dd { margin: 0; }
</style>
