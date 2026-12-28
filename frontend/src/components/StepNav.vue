<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'

import { isOptionalStep, stepLabel, stepsFor, type Step } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'

const props = defineProps<{ step: Step }>()
const store = useEvaluationStore()
const route = useRoute()
const router = useRouter()

const steps = computed(() => stepsFor(store.strategy))
const label = (s: Step) => stepLabel(store.strategy, s)
const index = computed(() => steps.value.indexOf(props.step))
const prev = computed(() => steps.value[index.value - 1])
const next = computed(() => steps.value[index.value + 1])

// Save first (setStep flushes). A failed save keeps the user here, where the error and Retry are shown.
async function go(step: Step) {
  await store.setStep(step)
  if (store.status === 'failed' || store.status === 'conflict') return
  await router.push({ name: 'deal-step', params: { id: route.params.id, step } })
}
</script>

<template>
  <nav aria-label="Evaluation steps" class="step-nav">
    <ol class="progress">
      <li v-for="(s, i) in steps" :key="s">
        <button type="button" :aria-current="s === step ? 'step' : undefined" :class="{ current: s === step, done: i < index }" @click="go(s)">
          <span class="num">{{ i + 1 }}</span> {{ label(s) }}<span v-if="isOptionalStep(store.strategy, s)" class="optional"> (Optional)</span><span v-if="i < index" class="sr-only"> (completed)</span>
        </button>
      </li>
    </ol>
    <p class="count">Step {{ index + 1 }} of {{ steps.length }}</p>
    <div class="actions">
      <Button v-if="prev" type="button" label="Back" severity="secondary" @click="go(prev)" />
      <Button v-if="next" type="button" :label="`Next: ${label(next)}`" @click="go(next)" />
    </div>
  </nav>
</template>

<style scoped>
.progress { display: flex; flex-wrap: wrap; gap: var(--space-2); list-style: none; padding: 0; margin: 0 0 var(--space-2); }
.progress button { font: inherit; font-size: var(--text-sm); min-height: var(--control-height); padding: 0 var(--space-3); border: var(--border-width) solid var(--p-surface-300); background: var(--color-surface); color: var(--color-text); border-radius: var(--radius); cursor: pointer; }
.progress button:hover { background: var(--color-hover); }
.progress button.done { border-color: var(--p-primary-300); }
.progress button.current { border-color: var(--p-primary-color); background: var(--p-primary-50); color: var(--p-primary-color); font-weight: 600; box-shadow: inset 0 0 0 var(--border-width) var(--p-primary-color); }
.optional { font-weight: 400; color: var(--color-text-muted); }
.num { font-weight: 700; }
.count { margin: 0 0 var(--space-4); color: var(--color-text-muted); font-size: var(--text-sm); }
.actions { display: flex; gap: var(--space-2); margin: var(--space-5) 0; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
