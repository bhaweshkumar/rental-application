<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'

import KpiTile from '@/components/ui/KpiTile.vue'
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
  <KpiTile
    class="metric-card"
    :label="label"
    :unit="unit"
    :label-id="`m-${id}-h`"
    :value="updating ? 'Updating…' : value"
    :unknown-text="unavailableText ?? 'Not available yet'"
    :value-testid="`value-${id}`"
    :negative="negative"
    :aria-labelledby="`m-${id}-h`"
    :aria-busy="updating"
    :data-testid="`metric-${id}`"
  >
    <template v-if="formula" #formula>
      <button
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
      <div v-if="open" :id="`m-${id}-math`" class="math" :data-testid="`math-${id}`" @keydown.esc="close">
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
    </template>
    <p v-if="note && !updating" class="note">{{ note }}</p>
    <p v-if="value === null && !updating && missing?.length" class="missing">
      Needs:
      <template v-for="(m, i) in missing" :key="m.label">
        <RouterLink :to="m.to">{{ m.label }}</RouterLink><template v-if="i < missing.length - 1">, </template>
      </template>
    </p>
    <p>{{ explanation }}</p>
    <p class="inputs"><strong>Driven by:</strong> {{ inputs }}</p>
  </KpiTile>
</template>

<style scoped>
.math-button { position: absolute; top: var(--space-1); right: var(--space-1); min-width: 44px; min-height: 44px; border: 0; border-radius: 50%; background: transparent; color: var(--status-info-text); font: inherit; font-weight: 700; cursor: pointer; }
.math-button::before { content: 'i'; display: inline-block; width: 1.5rem; height: 1.5rem; line-height: 1.3rem; border: 2px solid currentColor; border-radius: 50%; }
.math { margin: var(--space-2) 0; padding: var(--space-2) var(--space-3); border: var(--border); border-radius: var(--radius); background: var(--p-surface-50); color: var(--color-text); }
.math p { margin: var(--space-1) 0; }
.estimate { color: var(--color-text-muted); font-size: var(--text-xs); }
.note, .inputs, .missing { color: var(--color-text-muted); margin: var(--space-1) 0; }
</style>
