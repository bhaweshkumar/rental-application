<script setup lang="ts">
import { computed, nextTick, onMounted, ref, useTemplateRef, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'

import { RouterLink } from 'vue-router'

import { ApiError, getEvaluation } from '@/api/client'
import { useLeadNotificationsStore } from '@/stores/leadNotifications'
import SaveStatus from '@/components/SaveStatus.vue'
import StepNav from '@/components/StepNav.vue'
import AnalysisStep from '@/components/steps/AnalysisStep.vue'
import FlipAnalysisStep from '@/components/steps/FlipAnalysisStep.vue'
import FlipPlanStep from '@/components/steps/FlipPlanStep.vue'
import WholesaleAnalysisStep from '@/components/steps/WholesaleAnalysisStep.vue'
import WholesalePlanStep from '@/components/steps/WholesalePlanStep.vue'
import StrAnalysisStep from '@/components/steps/StrAnalysisStep.vue'
import StrPlanStep from '@/components/steps/StrPlanStep.vue'
import UnitMixStep from '@/components/steps/UnitMixStep.vue'
import MultifamilyAnalysisStep from '@/components/steps/MultifamilyAnalysisStep.vue'
import DecisionStep from '@/components/steps/DecisionStep.vue'
import TasksPanel from '@/components/TasksPanel.vue'
import EvaluationTabs from '@/components/EvaluationTabs.vue'
import ExpensesStep from '@/components/steps/ExpensesStep.vue'
import FinancingStep from '@/components/steps/FinancingStep.vue'
import IncomeStep from '@/components/steps/IncomeStep.vue'
import ValueAddStep from '@/components/steps/ValueAddStep.vue'
import PropertyStep from '@/components/steps/PropertyStep.vue'
import { isStep, stepLabel, stepsFor, STRATEGY_LABELS } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'

const route = useRoute()
const router = useRouter()
const store = useEvaluationStore()
const loading = ref(true)
const loadError = ref('')
const leadNotifications = useLeadNotificationsStore()
const heading = useTemplateRef<HTMLElement>('heading')

const step = computed(() => (isStep(route.params.step) ? route.params.step : 'property'))
const id = computed(() => String(route.params.id))
const label = computed(() => stepLabel(store.strategy, step.value))
// REQ-907: a step the strategy lacks (income on a Flip deal, flip on an LTR deal) replaces itself with the first step.
const allowed = computed(() => store.id !== id.value || stepsFor(store.strategy).includes(step.value))
watch(
  [loading, allowed, () => store.strategy],
  () => {
    if (loading.value || allowed.value) return
    void router.replace({ name: 'deal-step', params: { id: id.value, step: stepsFor(store.strategy)[0]! } })
  },
  { immediate: true },
)
watch([label, () => store.name], () => {
  document.title = store.name ? `${label.value} · ${store.name}` : label.value
}, { immediate: true })
let token = 0

// Always reload from the server on entry so leaving and returning shows saved values.
async function load() {
  const mine = ++token
  const wanted = id.value
  loading.value = true
  loadError.value = ''
  if (store.id !== null && store.id !== wanted && store.status === 'dirty') await store.flush()
  try {
    const d = await getEvaluation(wanted)
    if (mine === token) {
      store.load(d)
      void leadNotifications.markOpened(d) // REQ-546: never blocks or fails the page
    }
  } catch (e) {
    if (mine === token) {
      loadError.value =
        e instanceof ApiError && e.status === 404 ? 'Evaluation not found.' : e instanceof ApiError ? e.message : 'Could not load the evaluation.'
    }
  } finally {
    if (mine === token) loading.value = false
  }
}

onMounted(load)
watch(id, load)
// Browser back/forward changes the step without StepNav; keep the stored step in sync.
watch(step, async (s) => {
  if (store.id === id.value && store.currentStep !== s) await store.setStep(s)
  await nextTick()
  heading.value?.focus()
})
onBeforeRouteLeave(async () => {
  if (store.status === 'dirty') await store.flush()
})
</script>

<template>
  <h1 id="step-title" ref="heading" tabindex="-1">
    {{ label }}<template v-if="store.name"> · {{ store.name }}</template>
  </h1>
  <p v-if="store.name" data-testid="strategy-label">Strategy: {{ STRATEGY_LABELS[store.strategy] ?? store.strategy }}</p>
  <p v-if="loading" role="status">Loading evaluation…</p>
  <div v-else-if="loadError" role="alert">
    <p>{{ loadError }}</p>
    <Button type="button" label="Try again" severity="secondary" @click="load" />
  </div>
  <template v-else-if="allowed">
    <SaveStatus />
    <EvaluationTabs current="steps" :id="id" :strategy="store.strategy" />
    <StepNav :step="step" />
    <p v-if="store.archived" role="status" data-testid="archived-banner" class="archived-banner">
      <strong>This evaluation is archived and read-only.</strong>
      Unarchive it from <RouterLink to="/app/deals">Deals</RouterLink> to edit.
    </p>
    <fieldset :disabled="store.archived" class="steps">
    <PropertyStep v-if="step === 'property'" />
    <IncomeStep v-else-if="step === 'income'" />
    <ExpensesStep v-else-if="step === 'expenses'" />
    <FinancingStep v-else-if="step === 'financing'" />
    <ValueAddStep v-else-if="step === 'value_add'" />
    <FlipPlanStep v-else-if="step === 'flip'" />
    <WholesalePlanStep v-else-if="step === 'wholesale'" />
    <StrPlanStep v-else-if="step === 'str'" />
    <UnitMixStep v-else-if="step === 'multifamily'" />
    <FlipAnalysisStep v-else-if="step === 'analysis' && store.strategy === 'flip'" />
    <WholesaleAnalysisStep v-else-if="step === 'analysis' && store.strategy === 'wholesale'" />
    <StrAnalysisStep v-else-if="step === 'analysis' && store.strategy === 'str'" />
    <MultifamilyAnalysisStep v-else-if="step === 'analysis' && store.strategy === 'multifamily'" />
    <AnalysisStep v-else-if="step === 'analysis'" />
    <DecisionStep v-else />
    </fieldset>
    <TasksPanel :deal-id="id" />
  </template>
</template>

<style scoped>
.steps { border: 0; padding: 0; margin: 0; min-width: 0; }
.archived-banner { padding: var(--space-3) var(--space-4); border: 2px solid var(--p-surface-400); border-radius: var(--radius); }
</style>
