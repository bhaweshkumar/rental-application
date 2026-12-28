<script setup lang="ts">
import { computed, onMounted } from 'vue'

import { assessmentLabel, DECISION_LABELS, formatTimestamp, WARNING_LABELS } from '@/format'
import { FIELDS, missingLabel } from '@/stepFields'
import { stepLabel, type Step } from '@/steps'
import { useDecisionStore, NOTES_MAX, type DecisionType } from '@/stores/decision'
import { useEvaluationStore } from '@/stores/evaluation'

const evaluation = useEvaluationStore()
const decision = useDecisionStore()
const TYPES: DecisionType[] = ['pursue', 'pass', 'investigate_further']
const FIELD_LABEL = new Map(Object.values(FIELDS).flat().map((f) => [f.key, f.label]))
const humanize = (k: string) => missingLabel(evaluation.strategy, k, FIELD_LABEL.get(k))

const readiness = computed(() => decision.readiness)
const missingSteps = computed(() =>
  Object.entries(readiness.value?.missing_fields_by_step ?? {}).filter(([, fields]) => fields.length) as [Step, string[]][],
)
const busy = computed(() => decision.phase === 'saving' || evaluation.status === 'saving' || evaluation.status === 'dirty')

onMounted(() => {
  if (evaluation.id) void decision.load(evaluation.id)
})

function reasonFor(type: DecisionType) {
  return decision.blockedReason(type)
}
function choose(type: DecisionType) {
  if (!evaluation.id || reasonFor(type) || busy.value) return
  void decision.submit(evaluation.id, type)
}
</script>

<template>
  <section aria-labelledby="decision-h" class="decision">
    <h2 id="decision-h">Investment decision</h2>
    <p v-if="decision.loadError" role="alert">{{ decision.loadError }}</p>

    <template v-if="readiness">
      <p data-testid="decision-status"><strong>Assessment:</strong> {{ assessmentLabel(readiness.status) }}</p>
      <ul v-if="readiness.reasons.length">
        <li v-for="reason in readiness.reasons" :key="reason">{{ reason }}</li>
      </ul>

      <section v-if="missingSteps.length" aria-labelledby="missing-h">
        <h3 id="missing-h">Missing fields</h3>
        <ul>
          <li v-for="[step, fields] in missingSteps" :key="step">
            <router-link :to="{ name: 'deal-step', params: { id: String(evaluation.id), step } }">{{ stepLabel(evaluation.strategy, step) }}</router-link>:
            {{ fields.map(humanize).join(', ') }}
          </li>
        </ul>
      </section>

      <section v-if="readiness.warnings.length" aria-labelledby="warn-h">
        <h3 id="warn-h">Warnings to acknowledge</h3>
        <fieldset>
          <legend class="sr-only">Acknowledge warnings before pursue or pass</legend>
          <label v-for="w in readiness.warnings" :key="w.code" class="check">
            <input
              type="checkbox"
              :name="w.code"
              :checked="decision.acknowledged.includes(w.code)"
              @change="decision.toggleAcknowledged(w.code, ($event.target as HTMLInputElement).checked)"
            />
            {{ WARNING_LABELS[w.code] ?? w.message }}
          </label>
        </fieldset>
      </section>

      <div class="notes">
        <label for="decision-notes">Notes (optional)</label>
        <textarea id="decision-notes" v-model="decision.notes" :maxlength="NOTES_MAX" rows="3" />
        <p id="notes-count" aria-live="off">{{ decision.notes.length }} / {{ NOTES_MAX }}</p>
      </div>

      <div class="actions" role="group" aria-label="Record a decision">
        <template v-for="type in TYPES" :key="type">
          <button
            type="button"
            :data-testid="`decide-${type}`"
            :aria-disabled="reasonFor(type) || busy ? 'true' : undefined"
            :aria-describedby="reasonFor(type) ? `why-${type}` : undefined"
            @click="choose(type)"
          >
            {{ DECISION_LABELS[type] }}
          </button>
          <p v-if="reasonFor(type)" :id="`why-${type}`" class="why">{{ reasonFor(type) }}</p>
        </template>
      </div>

      <p role="status" aria-live="polite" data-testid="decision-message">{{ decision.message }}</p>

      <section v-if="readiness.latest_decision" aria-labelledby="latest-h">
        <h3 id="latest-h">Latest decision</h3>
        <p>
          {{ DECISION_LABELS[readiness.latest_decision.decision_type] }} on {{ formatTimestamp(readiness.latest_decision.created_at) }}
          <span v-if="readiness.latest_decision.outdated" class="outdated">Outdated: inputs changed since this decision.</span>
        </p>
      </section>
    </template>
    <p v-else-if="!decision.loadError">Loading decision readiness…</p>

    <p class="disclaimer">Decisions are recorded for your own review. They are not investment, tax, or legal advice.</p>
  </section>
</template>

<style scoped>
.actions { display: flex; flex-wrap: wrap; gap: var(--space-2); margin: var(--space-4) 0; }
.actions button[aria-disabled='true'] { opacity: 0.6; cursor: not-allowed; }
.why, .outdated { color: var(--status-warning-text); }
.check { display: block; margin: var(--space-1) 0; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
