<script setup lang="ts">
// Label and control on a steady grid; hint and error sit in fixed slots wired by aria-describedby.
const props = defineProps<{ id: string; label: string; hint?: string; error?: string }>()
const describedBy = () => [props.hint && `${props.id}-help`, props.error && `${props.id}-err`].filter(Boolean).join(' ') || undefined
</script>

<template>
  <div class="field-row">
    <label :for="id" class="field-row-label">{{ label }}</label>
    <div class="field-row-body">
      <slot :described-by="describedBy()" />
      <small v-if="hint" :id="`${id}-help`" class="field-help">{{ hint }}</small>
      <slot name="aside" />
      <div class="field-row-error"><small v-if="error" :id="`${id}-err`" class="field-error">{{ error }}</small></div>
    </div>
  </div>
</template>

<style scoped>
.field-row {
  display: grid;
  grid-template-columns: minmax(8rem, 12rem) minmax(0, 1fr);
  gap: var(--space-1) var(--space-4);
  align-items: start;
  margin-bottom: var(--space-1);
}
.field-row-label {
  font-weight: 600;
  font-size: var(--text-sm);
  padding-top: var(--space-2);
}
.field-row-body {
  display: grid;
  gap: var(--space-1);
  min-width: 0;
  max-width: 32rem;
}
/* Fixed slot: an error appearing does not shift the layout. */
.field-row-error {
  min-height: var(--space-5);
}
.field-help {
  color: var(--color-text-muted);
  font-size: var(--text-xs);
}
/* The "Error:" prefix keeps status from being color-only. */
.field-error {
  color: var(--status-danger-text);
  font-size: var(--text-sm);
  font-weight: 600;
}
.field-error::before {
  content: 'Error: ';
}

@media (max-width: 600px) {
  .field-row {
    grid-template-columns: minmax(0, 1fr);
  }
  .field-row-label {
    padding-top: 0;
  }
}
</style>
