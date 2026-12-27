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
      {{ s.label }}<span v-if="!s.enabled"> (Coming soon)</span>
    </button>
  </div>
</template>
