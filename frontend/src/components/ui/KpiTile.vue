<script setup lang="ts">
// value null renders the Unknown state. The formula slot holds a popover trigger and panel; the
// default slot holds supporting text below the value. Extra attributes land on the article.
withDefaults(
  defineProps<{ label: string; value: string | null; unit?: string; unknownText?: string; labelId?: string; valueTestid?: string; negative?: boolean }>(),
  { unknownText: 'Unknown' },
)
</script>

<template>
  <article class="kpi-tile" :class="{ 'has-action': $slots.formula }">
    <h3 :id="labelId" class="kpi-label">{{ label }}<small v-if="unit"> ({{ unit }})</small></h3>
    <slot name="formula" />
    <p class="kpi-value num" :class="{ unknown: value === null, negative }" :data-testid="valueTestid">{{ value ?? unknownText }}</p>
    <slot />
  </article>
</template>

<style scoped>
.kpi-tile {
  position: relative;
  min-width: 0;
  padding: var(--space-3) var(--space-4);
  border: var(--border);
  border-radius: var(--radius);
  background: var(--color-surface);
  font-size: var(--text-sm);
}
.kpi-label {
  margin: 0;
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--color-text-muted);
}
/* Room for the 44px math button so it never overlaps the label at the narrowest tile. */
.has-action .kpi-label {
  padding-right: calc(var(--space-6) + var(--space-3));
}
.kpi-label small {
  font-weight: 400;
  font-size: var(--text-xs);
}
.kpi-value {
  margin: var(--space-1) 0;
  font-size: var(--text-xl);
  font-weight: 700;
  white-space: nowrap;
  overflow-x: auto;
}
.kpi-value.unknown {
  white-space: normal;
  overflow-wrap: anywhere;
  color: var(--color-text-muted);
  font-weight: 400;
  font-size: var(--text-md);
}
.kpi-value.negative {
  color: var(--status-danger-text);
}
</style>
