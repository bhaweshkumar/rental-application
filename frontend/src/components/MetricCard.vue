<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'

import { ESTIMATE_NOTE, METRIC_FORMULAS } from '@/metricFormulas'

const props = defineProps<{
  id: string
  label: string
  unit: string // period or unit text, e.g. "per year"
  value: string | null // formatted; null = unavailable
  unavailableText?: string
  explanation: string
  inputs: string
  missing?: { label: string; to: { name: string; params: Record<string, string> } }[]
  updating?: boolean
  note?: string // extra text meaning, e.g. negative cash flow
}>()
// The minus sign stays in the text, so color is never the only signal.
const formula = computed(() => METRIC_FORMULAS[props.id])
const open = ref(false)
const button = ref<HTMLButtonElement | null>(null)
async function close() {
  open.value = false
  await nextTick()
  button.value?.focus()
}
const negative = computed(() => props.value?.startsWith('-') === true && !props.updating)
</script>

<template>
  <article :aria-labelledby="`m-${id}-h`" :aria-busy="updating" class="metric-card" :data-testid="`metric-${id}`">
    <h3 :id="`m-${id}-h`">{{ label }} <small>({{ unit }})</small></h3>
    <button
      v-if="formula"
      ref="button"
      type="button"
      class="math-button"
      :aria-label="`Show the math for ${label}`"
      :aria-expanded="open"
      :aria-controls="`m-${id}-math`"
      :data-testid="`math-button-${id}`"
      @click="open = !open"
      @keydown.esc="close"
    ></button>
    <div v-if="formula && open" :id="`m-${id}-math`" class="math" :data-testid="`math-${id}`" @keydown.esc="close">
      <p><strong>Formula:</strong> {{ formula }}</p>
      <p><strong>Driven by:</strong> {{ inputs }}</p>
      <p>{{ explanation }}</p>
      <p v-if="value === null && !updating && missing?.length">
        <strong>Missing inputs:</strong>
        <template v-for="(m, i) in missing" :key="m.label">
          <RouterLink :to="m.to">{{ m.label }}</RouterLink><template v-if="i < missing.length - 1">, </template>
        </template>
      </p>
      <p class="estimate">{{ ESTIMATE_NOTE }}</p>
    </div>
    <p class="value" :class="{ negative }" :data-testid="`value-${id}`">
      <template v-if="updating">Updating…</template>
      <template v-else-if="value !== null">{{ value }}</template>
      <template v-else>{{ unavailableText ?? 'Not available yet' }}</template>
    </p>
    <p v-if="note && !updating" class="note">{{ note }}</p>
    <p v-if="value === null && !updating && missing?.length" class="missing">
      Needs:
      <template v-for="(m, i) in missing" :key="m.label">
        <RouterLink :to="m.to">{{ m.label }}</RouterLink><template v-if="i < missing.length - 1">, </template>
      </template>
    </p>
    <p>{{ explanation }}</p>
    <p class="inputs"><strong>Driven by:</strong> {{ inputs }}</p>
  </article>
</template>

<style scoped>
.metric-card { position: relative; border: 1px solid #94a3b8; border-radius: 8px; padding: 0.75rem 1rem; background: #fff; }
.metric-card h3 { margin: 0 0 0.25rem; font-size: 1rem; }
.metric-card small { font-weight: 400; color: #475569; }
.value { font-size: 1.5rem; font-weight: 700; margin: 0.25rem 0; }
.math-button { position: absolute; top: 0.25rem; right: 0.25rem; min-width: 44px; min-height: 44px; border: 0; border-radius: 50%; background: transparent; color: #0f4c81; font: inherit; font-weight: 700; cursor: pointer; }
.math-button::before { content: 'i'; display: inline-block; width: 1.5rem; height: 1.5rem; line-height: 1.3rem; border: 2px solid currentColor; border-radius: 50%; }
.math-button:focus-visible { outline: 3px solid var(--p-primary-color, #0f766e); outline-offset: 2px; }
.math { margin: 0.5rem 0; padding: 0.5rem 0.75rem; border: 1px solid #94a3b8; border-radius: 6px; background: #f8fafc; color: #1e293b; }
.math p { margin: 0.25rem 0; }
.estimate { color: #334155; font-size: 0.875rem; }
.value.negative { color: #b91c1c; } /* 6.5:1 on white */
.note, .inputs, .missing { color: #334155; margin: 0.25rem 0; }
</style>
