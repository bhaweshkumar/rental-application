<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'

import { OPTIONAL_STEPS, STEPS, STEP_LABELS, type Step } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'

const props = defineProps<{ step: Step }>()
const store = useEvaluationStore()
const route = useRoute()
const router = useRouter()

const index = computed(() => STEPS.indexOf(props.step))
const prev = computed(() => STEPS[index.value - 1])
const next = computed(() => STEPS[index.value + 1])

// Save first (setStep flushes). A failed save keeps the user here, where the error and Retry are shown.
async function go(step: Step) {
  await store.setStep(step)
  if (store.status === 'failed' || store.status === 'conflict') return
  await router.push({ name: 'evaluation', params: { id: route.params.id, step } })
}
</script>

<template>
  <nav aria-label="Evaluation steps" class="step-nav">
    <ol class="progress">
      <li v-for="(s, i) in STEPS" :key="s">
        <button type="button" :aria-current="s === step ? 'step' : undefined" :class="{ current: s === step, done: i < index }" @click="go(s)">
          <span class="num">{{ i + 1 }}</span> {{ STEP_LABELS[s] }}<span v-if="OPTIONAL_STEPS.includes(s)" class="optional"> (Optional)</span><span v-if="i < index" class="sr-only"> (completed)</span>
        </button>
      </li>
    </ol>
    <p class="count">Step {{ index + 1 }} of {{ STEPS.length }}</p>
    <div class="actions">
      <Button v-if="prev" type="button" label="Back" severity="secondary" @click="go(prev)" />
      <Button v-if="next" type="button" :label="`Next: ${STEP_LABELS[next]}`" @click="go(next)" />
    </div>
  </nav>
</template>

<style scoped>
.progress { display: flex; flex-wrap: wrap; gap: 0.5rem; list-style: none; padding: 0; margin: 0 0 0.5rem; }
.progress button { font: inherit; padding: 0.4rem 0.75rem; border: 1px solid #94a3b8; background: #fff; border-radius: 6px; cursor: pointer; }
.progress button.current { border-width: 2px; border-color: var(--p-primary-color, #0f766e); font-weight: 700; }
.progress button:focus-visible { outline: 3px solid var(--p-primary-color, #0f766e); outline-offset: 2px; }
.optional { font-weight: 400; color: #475569; }
.num { font-weight: 700; }
.count { margin: 0 0 1rem; color: #475569; }
.actions { display: flex; gap: 0.5rem; margin: 1.5rem 0; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
