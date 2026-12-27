<script setup lang="ts">
import { computed } from 'vue'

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
const negative = computed(() => props.value?.startsWith('-') === true && !props.updating)
</script>

<template>
  <article :aria-labelledby="`m-${id}-h`" :aria-busy="updating" class="metric-card" :data-testid="`metric-${id}`">
    <h3 :id="`m-${id}-h`">{{ label }} <small>({{ unit }})</small></h3>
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
.metric-card { border: 1px solid #94a3b8; border-radius: 8px; padding: 0.75rem 1rem; background: #fff; }
.metric-card h3 { margin: 0 0 0.25rem; font-size: 1rem; }
.metric-card small { font-weight: 400; color: #475569; }
.value { font-size: 1.5rem; font-weight: 700; margin: 0.25rem 0; }
.value.negative { color: #b91c1c; } /* 6.5:1 on white */
.note, .inputs, .missing { color: #334155; margin: 0.25rem 0; }
</style>
