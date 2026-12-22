<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import EvaluationTabs from '@/components/EvaluationTabs.vue'
import { ApiError, getAnalysis, getDecision, type AnalysisDetail, type DecisionSummary, type WarningItem } from '@/api/client'
import { assessmentLabel, DECISION_LABELS, formatCurrency, formatPercent, formatRatio, formatTimestamp, WARNING_LABELS } from '@/format'

const route = useRoute()
const id = String(route.params.id)
const kind = String(route.params.kind)
const recordId = String(route.params.recordId)
const loading = ref(true)
const error = ref('')
const analysis = ref<AnalysisDetail | null>(null)
const decision = ref<(DecisionSummary & { payload: Record<string, unknown> | null }) | null>(null)

onMounted(async () => {
  try {
    if (kind === 'decision') decision.value = await getDecision(id, recordId)
    else analysis.value = await getAnalysis(id, recordId)
  } catch (e) {
    error.value = e instanceof ApiError && e.status === 404 ? 'This record is unavailable.' : 'Could not load this record.'
  } finally {
    loading.value = false
  }
})

interface EvalPayload {
  status: string
  reasons: string[]
  missing_fields: string[]
  metrics: Record<string, { state: string; value: number | null }>
}
interface RecordPayload {
  results: { evaluation: EvalPayload }
  warnings: WarningItem[]
}
const payload = computed(() => (analysis.value?.payload ?? decision.value?.payload ?? null) as RecordPayload | null)
const evaluation = computed(() => payload.value?.results.evaluation ?? null)
const metrics = computed(() => evaluation.value?.metrics ?? {})
const formatFor: Record<string, (n: number | null) => string | null> = {
  noi: formatCurrency, effective_gross_income: formatCurrency, monthly_cash_flow: formatCurrency,
  cap_rate: formatPercent, cash_on_cash: formatPercent, dscr: formatRatio, total_cash_required: formatCurrency,
}
const METRIC_LABELS: Record<string, string> = {
  noi: 'Net operating income', effective_gross_income: 'Effective gross income', monthly_cash_flow: 'Monthly cash flow',
  cap_rate: 'Cap rate', cash_on_cash: 'Cash-on-cash return', dscr: 'DSCR', total_cash_required: 'Total cash required',
}
const title = computed(() => (kind === 'decision' ? `Decision: ${DECISION_LABELS[decision.value?.decision_type ?? ''] ?? ''}` : 'Saved analysis'))
</script>

<template>
  <h1 tabindex="-1">{{ title }}</h1>
  <EvaluationTabs current="history" :id="id" />
  <p v-if="loading" role="status">Loading…</p>
  <p v-else-if="error" role="alert">{{ error }}</p>
  <template v-else-if="payload">
    <p>
      Recorded {{ formatTimestamp(analysis?.created_at ?? decision?.created_at) }} · {{ assessmentLabel(evaluation?.status) }}
      <span v-if="analysis?.outdated || decision?.outdated" class="outdated"> · Outdated: inputs changed since this record was made</span>
    </p>
    <ul class="metrics">
      <li v-for="(m, key) in metrics" :key="key">
        {{ METRIC_LABELS[key] ?? key }}:
        {{ m.state === 'available' ? (formatFor[key]?.(m.value) ?? m.value) : m.state === 'not_applicable' ? 'No debt' : 'Unavailable' }}
      </li>
    </ul>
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
.metrics { list-style: none; padding: 0; display: grid; gap: 0.25rem; }
.outdated { color: #92400e; }
</style>
