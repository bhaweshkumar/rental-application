<script setup lang="ts">
// value null renders the Unknown state; the formula slot holds a popover trigger or panel.
withDefaults(defineProps<{ label: string; value: string | null; unit?: string; unknownText?: string }>(), { unknownText: 'Unknown' })
</script>

<template>
  <article class="kpi-tile">
    <h3 class="kpi-label">{{ label }}<small v-if="unit"> ({{ unit }})</small></h3>
    <p class="kpi-value num" :class="{ unknown: value === null }">{{ value ?? unknownText }}</p>
    <div v-if="$slots.formula" class="kpi-formula"><slot name="formula" /></div>
  </article>
</template>

<style scoped>
.kpi-tile {
  min-width: 0;
  padding: var(--space-3) var(--space-4);
  border: var(--border);
  border-radius: var(--radius);
  background: var(--color-surface);
}
.kpi-label {
  margin: 0;
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--color-text-muted);
}
.kpi-label small {
  font-weight: 400;
  font-size: var(--text-xs);
}
.kpi-value {
  margin: var(--space-1) 0 0;
  font-size: var(--text-xl);
  font-weight: 700;
  overflow-wrap: anywhere;
}
.kpi-value.unknown {
  color: var(--color-text-muted);
  font-weight: 400;
  font-size: var(--text-md);
}
.kpi-formula {
  margin-top: var(--space-2);
  font-size: var(--text-sm);
}
</style>
