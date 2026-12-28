<script setup lang="ts">
import { computed } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import { formatCurrency } from '@/format'
import { PROFIT_FIRST_FIELDS } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

type Bucket = 'profit' | 'owners_pay' | 'tax' | 'opex'
interface ProfitFirst {
  status: 'available' | 'unavailable' | 'invalid'
  reasons: string[]
  taps: Record<string, { value: number; source: 'saved' | 'default' }>
  tap_sum: number
  annual_gross_revenue: number | null
  true_opex: number | null
  opex_limit: number | null
  opex_status: 'within_limit' | 'operationally_bloated' | 'unavailable'
  allocations: Record<Bucket, number> | null
  monthly_sweep: Record<Bucket, number> | null
  sweep_schedule: { days: number[]; amounts: Record<Bucket, { monthly_cents: number; tenth_cents: number; twenty_fifth_cents: number }> } | null
}

const store = useEvaluationStore()
// Older saved results have no profit_first block: the section then renders nothing.
const p = computed(() => (store.results as { profit_first?: ProfitFirst }).profit_first)
const updating = computed(() => store.status === 'dirty' || store.status === 'saving')
const money = (n: number | null | undefined) => formatCurrency(n) ?? 'Unavailable'
const cents = (n: number | null | undefined) => (n == null ? 'Unavailable' : formatCurrency(n / 100) ?? 'Unavailable')
// Live sum from the typed (draft) values, falling back to the defaults, so the message updates before the save returns.
const liveSum = computed(() => {
  const saved = ((store.draft as Record<string, unknown>).profit_first ?? {}) as Record<string, number | null>
  return PROFIT_FIRST_FIELDS.reduce((t, f) => t + (saved[f.key] ?? f.suggested ?? 0), 0)
})
const BUCKETS: [Bucket, string][] = [['profit', 'Profit'], ['owners_pay', "Owner's pay"], ['tax', 'Tax'], ['opex', 'Operating expenses']]
const OPEX_TEXT = { within_limit: 'Within the modeled limit', operationally_bloated: 'Operationally Bloated', unavailable: 'Unavailable' }
</script>

<template>
  <section v-if="p" aria-labelledby="pf-h" data-testid="profit-first">
    <h2 id="pf-h">Profit First</h2>
    <p>
      Planning estimates, not investment, tax or banking advice. Gross revenue is rent plus other income for a year,
      before vacancy. The four percentages must total 100%.
    </p>

    <fieldset class="inputs">
      <legend>Profit First percentages (TAPs)</legend>
      <div v-for="f in PROFIT_FIRST_FIELDS" :key="f.key" class="assumption">
        <FieldInput :field="f" :hint="p.taps[f.key] ? `Using ${p.taps[f.key]!.value}%: ${p.taps[f.key]!.source === 'saved' ? 'your saved value' : 'default'}.` : undefined" />
      </div>
      <p v-if="liveSum !== 100" role="status" data-testid="pf-sum">Total must equal 100%, currently {{ liveSum }}%</p>
      <p v-else data-testid="pf-sum" class="muted">Total: 100%</p>
    </fieldset>

    <p v-if="updating" role="status">Updating…</p>
    <p v-if="p.status === 'invalid'" role="alert" data-testid="pf-status"><strong>Profit First invalid.</strong> No allocations are shown until the total is 100%.</p>
    <p v-else-if="p.status === 'unavailable'" role="status" data-testid="pf-status"><strong>Profit First unavailable.</strong> Some figures cannot be calculated yet.</p>
    <ul v-if="p.reasons.length" data-testid="pf-reasons">
      <li v-for="x in p.reasons" :key="x">{{ x }}</li>
    </ul>

    <dl v-if="p.status === 'available'" class="figures">
      <div><dt>Annual gross revenue</dt><dd data-testid="pf-gross">{{ money(p.annual_gross_revenue) }}</dd></div>
      <div><dt>True operating expenses (annual)</dt><dd data-testid="pf-opex">{{ money(p.true_opex) }}</dd></div>
      <div><dt>Operating expense limit</dt><dd data-testid="pf-limit">{{ money(p.opex_limit) }}</dd></div>
      <div><dt>Expense check</dt><dd data-testid="pf-opex-status">{{ OPEX_TEXT[p.opex_status] }}</dd></div>
    </dl>

    <div v-if="p.status === 'available' && p.allocations && p.sweep_schedule" class="scroll" tabindex="0" role="region" aria-label="Allocations and sweep schedule table">
    <table data-testid="pf-table">
      <caption>Allocations and sweep schedule (10th and 25th of each month)</caption>
      <thead><tr><th scope="col">Bucket</th><th scope="col">Annual</th><th scope="col">Monthly</th><th scope="col">10th</th><th scope="col">25th</th></tr></thead>
      <tbody>
        <tr v-for="[b, l] in BUCKETS" :key="b">
          <th scope="row">{{ l }}</th>
          <td :data-testid="`pf-annual-${b}`">{{ money(p.allocations[b]) }}</td>
          <td :data-testid="`pf-monthly-${b}`">{{ cents(p.sweep_schedule.amounts[b].monthly_cents) }}</td>
          <td :data-testid="`pf-tenth-${b}`">{{ cents(p.sweep_schedule.amounts[b].tenth_cents) }}</td>
          <td :data-testid="`pf-25th-${b}`">{{ cents(p.sweep_schedule.amounts[b].twenty_fifth_cents) }}</td>
        </tr>
      </tbody>
    </table>
    </div>
    <p v-if="p.status === 'available'" class="muted" data-testid="pf-schedule">Sweeps run on the 10th and 25th; any extra cent goes to the 25th.</p>
  </section>
</template>

<style scoped>
.muted { color: var(--color-text-muted); }
.inputs { border: 0; padding: 0; margin: 0 0 var(--space-4); }
legend { font-weight: 600; }
.figures { display: grid; gap: var(--space-3); grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr)); margin: var(--space-4) 0; }
dt { font-weight: 600; }
dd { margin: 0; }
table { border-collapse: collapse; }
.scroll { overflow-x: auto; }
.scroll:focus-visible { outline: var(--focus-width) solid var(--focus-color); outline-offset: var(--focus-width); }
th, td { padding: var(--space-1) var(--space-3); text-align: right; border-bottom: 1px solid var(--p-surface-200); }
th[scope='row'], thead th:first-child { text-align: left; }
</style>
