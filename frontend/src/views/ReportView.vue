<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import { RouterLink, useRoute } from 'vue-router'

import { ApiError, getAnalysis, getEvaluation, listHistory, type AnalysisDetail, type EvaluationDetail } from '@/api/client'
import { assessmentLabel, formatTimestamp, WARNING_LABELS } from '@/format'
import { formatKpi, kpiRows, NOT_PROVIDED, readPath } from '@/reportKpis'
import { STRATEGY_LABELS } from '@/steps'

// D8: one disclaimer, on screen and in print.
const DISCLAIMER = 'Outputs are estimates for decision support. They are not guaranteed returns and are not legal, tax, or investment advice.'

const route = useRoute()
const dealId = computed(() => String(route.params.dealId))
const snapshotId = computed(() => (typeof route.query.analysis === 'string' && route.query.analysis ? route.query.analysis : ''))
const loading = ref(true)
const error = ref('')
const notFound = ref(false)
const deal = ref<EvaluationDetail | null>(null)
const analysis = ref<AnalysisDetail | null>(null)

// D10: the deal, then the history (latest case only), then the one analysis.
async function load() {
  loading.value = true
  error.value = ''
  notFound.value = false
  deal.value = null
  analysis.value = null
  try {
    const id = dealId.value
    deal.value = await getEvaluation(id)
    let pick = snapshotId.value
    for (let offset: number | null = 0; !pick && offset !== null; ) {
      const page = await listHistory(id, offset)
      pick = page.items.find((i) => i.kind === 'analysis')?.id ?? ''
      offset = page.next_offset
    }
    if (pick) analysis.value = await getAnalysis(id, pick)
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound.value = true
    else error.value = 'Could not load this report.'
  } finally {
    loading.value = false
  }
}
watch(() => [dealId.value, snapshotId.value], load, { immediate: true })

const payload = computed(() => (analysis.value?.payload ?? null) as Record<string, unknown> | null)
const results = computed(() => payload.value?.results ?? null)
const strategy = computed(() => String(payload.value?.strategy ?? 'ltr'))
const evaluation = computed(() => (readPath(results.value, 'evaluation') ?? {}) as { status?: string; reasons?: string[]; criteria_results?: { reason?: string }[] })
const property = computed(() => readPath(payload.value, 'inputs.evaluation.property') as Record<string, unknown> | null)
const SUMMARY: [string, string, Parameters<typeof formatKpi>[1]][] = [
  ['Address', 'address', 'text'], ['Property type', 'asset_type', 'text'], ['State', 'state', 'text'],
  ['Square feet', 'sq_ft', 'count'], ['Year built', 'year_built', 'text'],
]
const summary = computed(() => [
  ...SUMMARY.map(([label, key, f]) => ({ label, value: formatKpi(property.value?.[key], f) })),
  { label: 'Purchase price', value: formatKpi(readPath(payload.value, 'inputs.evaluation.purchase_price'), 'money') },
])
const kpis = computed(() => kpiRows(strategy.value, results.value))
// Criteria that hold dollars; the other targets keep their plain value (Phase 22 D2).
const MONEY_TARGETS = new Set(['monthly_cash_flow_target', 'min_net_profit'])
const TARGET_LABELS: Record<string, string> = { dscr_target: 'DSCR target' }
const humanize = (k: string) => k.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())
const assumptions = computed(() => {
  const a = (payload.value?.assumptions ?? {}) as Record<string, unknown>
  const flat = Object.entries(a).filter(([k, v]) => k !== 'criteria' && typeof v !== 'object' || v === null)
  const criteria = Object.entries((a.criteria ?? {}) as Record<string, unknown>)
  return [
    ...flat.map(([k, v]) => ({ label: humanize(k), value: typeof v === 'boolean' ? (v ? 'Yes' : 'No') : v === null ? NOT_PROVIDED : String(v) })),
    ...criteria.map(([k, v]) => ({ label: `Target: ${TARGET_LABELS[k] ?? humanize(k)}`, value: MONEY_TARGETS.has(k) ? formatKpi(v, 'money') : k === 'dscr_target' ? formatKpi(v, 'ratio') : v === null || v === undefined ? NOT_PROVIDED : String(v) })),
  ]
})
const missing = computed(() => ((payload.value?.missing_fields ?? []) as string[]))
const warnings = computed(() => ((payload.value?.warnings ?? []) as { code: string; message: string }[]))
// The backend sends the same sentences in reasons and in criteria_results; print each distinct text once (Phase 22 D1).
const reasons = computed(() => {
  const fromCriteria = Array.isArray(evaluation.value.criteria_results) ? evaluation.value.criteria_results.map((c) => c.reason) : []
  return [...new Set([...(evaluation.value.reasons ?? []), ...fromCriteria].filter((r): r is string => !!r))]
})
const asOf = computed(() => formatTimestamp(analysis.value?.created_at))
const kindLabel = computed(() => (snapshotId.value ? 'Saved snapshot' : 'Latest analysis'))
const print = () => window.print()
</script>

<template>
  <div class="report">
    <p v-if="loading" role="status">Loading…</p>
    <template v-else-if="notFound">
      <h1 tabindex="-1">Report not found</h1>
      <p role="alert">This deal or analysis is unavailable.</p>
      <RouterLink to="/app/reports" class="no-print">Back to Reports</RouterLink>
    </template>
    <template v-else-if="error">
      <p role="alert">{{ error }}</p>
      <Button type="button" class="no-print" label="Retry" @click="load" />
    </template>
    <template v-else-if="deal">
      <header>
        <h1 tabindex="-1">Deal report: {{ deal.name }}</h1>
        <Button type="button" class="print-btn no-print" label="Print / Save as PDF" data-testid="print-btn" :disabled="!analysis" @click="print" />
      </header>
      <template v-if="!analysis">
        <p data-testid="report-empty">This deal has no saved analysis yet, so there is nothing to report.</p>
        <RouterLink class="no-print" :to="`/app/deals/${encodeURIComponent(deal.id)}/${deal.current_step || 'property'}`">Go to the analysis</RouterLink>
      </template>
      <template v-else>
        <p data-testid="report-asof">{{ kindLabel }} · As of {{ asOf }}</p>
        <p v-if="analysis.outdated" data-testid="report-stale">Inputs changed after this analysis.</p>

        <section aria-labelledby="r-summary">
          <h2 id="r-summary">Deal and property</h2>
          <dl data-testid="report-summary">
            <div v-for="row in summary" :key="row.label"><dt>{{ row.label }}</dt><dd>{{ row.value }}</dd></div>
          </dl>
        </section>

        <section aria-labelledby="r-decision">
          <h2 id="r-decision">Strategy and verdict</h2>
          <p data-testid="report-strategy">Strategy: {{ STRATEGY_LABELS[strategy] ?? strategy }}</p>
          <p data-testid="report-verdict">Verdict: {{ assessmentLabel(evaluation.status) }}</p>
          <ul v-if="reasons.length" data-testid="report-reasons">
            <li v-for="r in reasons" :key="r">{{ r }}</li>
          </ul>
        </section>

        <section aria-labelledby="r-kpi" class="kpi-block">
          <h2 id="r-kpi">Key figures</h2>
          <p v-if="!kpis.length" data-testid="report-no-kpis">No KPIs available for this strategy.</p>
          <div v-else class="table-wrap">
            <table data-testid="report-kpis">
              <caption class="sr-only">Key figures in US dollars unless a unit is shown</caption>
              <thead><tr><th scope="col">Measure</th><th scope="col">Value</th></tr></thead>
              <tbody>
                <tr v-for="k in kpis" :key="k.label"><th scope="row">{{ k.label }}</th><td>{{ k.value }}</td></tr>
              </tbody>
            </table>
          </div>
        </section>

        <section aria-labelledby="r-assume">
          <h2 id="r-assume">Assumptions and inputs used</h2>
          <dl data-testid="report-assumptions">
            <div v-for="a in assumptions" :key="a.label"><dt>{{ a.label }}</dt><dd>{{ a.value }}</dd></div>
          </dl>
        </section>

        <section aria-labelledby="r-missing">
          <h2 id="r-missing">Missing inputs</h2>
          <p v-if="!missing.length" data-testid="report-missing">None.</p>
          <p v-else data-testid="report-missing">{{ missing.join(', ') }}</p>
          <ul v-if="warnings.length" data-testid="report-warnings">
            <li v-for="w in warnings" :key="w.code">{{ WARNING_LABELS[w.code] ?? w.message }}</li>
          </ul>
        </section>
      </template>
      <p class="disclaimer" data-testid="report-disclaimer">{{ DISCLAIMER }}</p>
    </template>
  </div>
</template>

<style scoped>
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
/* Wide tables scroll inside their wrapper, so the page never scrolls sideways (Phase 13 pattern). */
.table-wrap { overflow-x: auto; }
header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--space-3); }
.print-btn { min-height: var(--target-min); min-width: var(--target-min); }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: var(--space-2) var(--space-3); border-bottom: var(--border); }
dl div { display: flex; flex-wrap: wrap; gap: var(--space-2); }
dt { font-weight: 600; }
dd { margin: 0; }
.disclaimer { color: var(--color-text-muted); }
</style>

<!-- Print rules are global (the shell is outside this component) and scoped by :has(.report) so other pages print as before. -->
<style>
@page { margin: 32px; }
@media print {
  .shell:has(.report) { display: block; min-height: 0; }
  .shell:has(.report) > *:not(.content), .shell:has(.report) .crumbs, .shell:has(.report) .no-print { display: none; }
  .shell:has(.report) .content { padding: 0; max-width: none; }
  .report { color: black; background: white; width: 100%; }
  .report .table-wrap { overflow: visible; }
  .report tr, .report .kpi-block { break-inside: avoid; }
  .report h1, .report h2 { break-after: avoid; }
}
</style>
