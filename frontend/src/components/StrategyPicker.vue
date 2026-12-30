<script setup lang="ts">
import type { StrategyInfo } from '@/api/client'

defineProps<{ strategies: StrategyInfo[]; modelValue: string }>()
const emit = defineEmits<{ 'update:modelValue': [name: string] }>()

// Disabled cards use aria-disabled (not `disabled`) so they stay keyboard reachable and announce "Coming soon".
function choose(s: StrategyInfo) {
  if (s.enabled) emit('update:modelValue', s.name)
}
</script>

<template>
  <div role="radiogroup" aria-labelledby="strategy-legend" class="strategy-picker">
    <p id="strategy-legend"><strong>Strategy</strong></p>
    <button
      v-for="s in strategies"
      :key="s.name"
      type="button"
      role="radio"
      :aria-checked="s.name === modelValue"
      :aria-disabled="s.enabled ? undefined : 'true'"
      :data-strategy="s.name"
      @click="choose(s)"
      @keydown.enter.prevent="choose(s)"
      @keydown.space.prevent="choose(s)"
    >
      <span v-if="s.name === modelValue" class="check" aria-hidden="true">✓</span>{{ s.label }}<span v-if="!s.enabled"> (Coming soon)</span>
    </button>
  </div>
</template>

<style scoped>
.strategy-picker {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  align-items: center;
}
.strategy-picker p {
  flex-basis: 100%;
  margin: 0;
  font-size: var(--text-sm);
}
.strategy-picker button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-1);
  min-height: var(--control-height);
  min-width: var(--target-min);
  padding: 0 var(--space-4);
  border: var(--border);
  border-radius: var(--radius);
  background: var(--color-surface);
  color: inherit;
  font: inherit;
  cursor: pointer;
}
.strategy-picker button:not([aria-disabled='true']):hover {
  box-shadow: var(--shadow-card-hover);
}
.strategy-picker button[aria-checked='true'] {
  border-color: var(--p-primary-color);
  background: var(--p-primary-50);
  color: var(--p-primary-color);
  box-shadow: inset 0 0 0 var(--border-width) var(--p-primary-color);
  font-weight: 600;
}
.strategy-picker button[aria-checked='true']:hover {
  box-shadow: inset 0 0 0 var(--border-width) var(--p-primary-color), var(--shadow-card-hover);
}
.strategy-picker button[aria-disabled='true'] {
  color: var(--color-text-muted);
  cursor: not-allowed;
}
</style>
